"""KalKiHawa read-only API, under /api/v1.

It only READS saved predictions (database) and the locked 2026 test (committed files).
It never runs the model and never calls CPCB or Open-Meteo.

Run locally:  .\\.venv\\Scripts\\uvicorn.exe kalkihawa.api.app:create_app --factory --port 8000 --app-dir src --no-access-log
(--no-access-log: uvicorn's own log line would show the client's IP address; ours does not)
"""
import json
import logging
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from kalkihawa.api.assistant_api import add_assistant_routes
from kalkihawa.api.data import DatabaseUnavailable, LiveDatabase, LockedTestResults
from kalkihawa.api.reasons import explain
from kalkihawa.api.schemas import (
    CitiesResponse, Forecast, HealthResponse, HistoryResponse, HistoryRow, LiveAccuracy, OverviewItem,
    MonitoringResponse, OverviewResponse, PerformanceResponse,
)
from kalkihawa.api.settings import MODEL_VERSION, Settings
from kalkihawa.categories import aqi_category
from kalkihawa.config import load_cities
from kalkihawa.monitoring import monitoring_report

PREFIX = "/api/v1"
IST = timezone(timedelta(hours=5, minutes=30))  # India has no daylight saving, so a fixed offset is exact
LATE_HOUR = 21                                   # a forecast saved after 21:00 IST is late (not live)
NEXT_FORECAST_AT = "18:20 IST"                    # when the Cloudflare scheduler first starts the daily job
MAX_HISTORY_DAYS = 365
MIN_LIVE_DAYS_TO_JUDGE = 30

WARNING_RULE = ("Caution when the predicted AQI is above 100. Alert when it is above 190: the Alert line is set "
                "below 200 because the model tends to under-predict high days.")
# {day} is "tomorrow" or "today": the day the shown forecast is for.
WARNING_TEXT = {
    "Alert": "Alert: {day}'s AQI is predicted above 190, so it may reach Poor (above 200) or worse.",
    "Caution": "Caution: {day}'s AQI is predicted above 100 (Moderate or worse).",
    # Never call the air "safe": "no warning" only means the forecast is at or below 100, and forecasts can be wrong.
    "none": "No warning: {day}'s AQI is predicted at 100 or below. This is a forecast and it can be wrong.",
}
REASONS_NOTE = ("The model's reasons, not proven causes. The model predicts the change from {start}, so each reason "
                "pushes {day}'s AQI up or down compared with {base}.")

log = logging.getLogger("kalkihawa.api")


def log_json(**fields) -> None:
    """One JSON object per line. Never the client's IP address, the database URL or error messages."""
    log.info(json.dumps({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields}))


def visitor_address(request: Request, trusted_proxy_hops: int) -> str:
    """The visitor's address, for counting requests only (never logged or stored).

    Without a proxy (trusted_proxy_hops=0) it is the address that connected. Behind proxies, each trusted proxy
    adds the address it saw to the END of X-Forwarded-For, so the visitor's address is the entry that many places
    from the end. Entries further left were sent by the visitor and can be faked, so they are ignored."""
    connected = request.client.host if request.client else "unknown"
    if trusted_proxy_hops <= 0:
        return connected
    parts = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    return parts[-trusted_proxy_hops] if len(parts) >= trusted_proxy_hops else connected


class RateLimiter:
    """At most `per_minute` requests per client in each clock minute (0 = no limit). Kept in memory."""

    def __init__(self, per_minute: int, clock=time.monotonic):
        self.per_minute, self.clock = per_minute, clock
        self.minute, self.counts = None, {}

    def allow(self, client: str) -> tuple:
        """(allowed, seconds until the next minute starts)."""
        if self.per_minute <= 0:
            return True, 0
        now = self.clock()
        if int(now // 60) != self.minute:
            self.minute, self.counts = int(now // 60), {}
        self.counts[client] = self.counts.get(client, 0) + 1
        return self.counts[client] <= self.per_minute, 60 - int(now % 60)


class ShortCache:
    """Keeps a finished answer for a few seconds, so many visitors do not each hit the database."""

    def __init__(self, seconds: int, clock=time.monotonic):
        self.seconds, self.clock, self.items = seconds, clock, {}

    def get_or_build(self, key: str, build):
        if self.seconds <= 0:
            return build()
        hit = self.items.get(key)
        if hit and self.clock() - hit[0] < self.seconds:
            return hit[1]
        value = build()  # if this raises (e.g. database down), nothing is stored
        self.items = {k: v for k, v in self.items.items() if self.clock() - v[0] < self.seconds}
        self.items[key] = (self.clock(), value)
        return value


def _job_run(row):
    return None if row is None else {"bulletin_date": row["bulletin_date"], "finished_at": row["finished_at"].astimezone(IST),
                                     "status": row["status"]}


def build_forecast(city: str, tomorrows, todays, last_target, now_ist: datetime, day: str = None,
                   measured=None) -> Forecast:
    """Which saved forecast is current:
    - tomorrow's, as soon as it exists (status "ok", showing "tomorrow");
    - otherwise TODAY's, made yesterday evening, clearly labelled as today's (showing "today");
    - otherwise none (showing "none"). A forecast for any earlier date is never shown as current.
    `status` always describes tomorrow's forecast: ok, not_yet (before 21:00 IST) or missing (after).
    day: "today" or "tomorrow" asks for that day's forecast only (the assistant uses it); None is the website's rule.
    measured: today's row of the actuals table (today's CPCB bulletin), or None. It is returned as measured_today
    whatever forecast is shown, because in the evening today's measured AQI is newer than today's old forecast."""
    today = now_ist.date()
    tomorrow = today + timedelta(days=1)
    measured_today = (None if measured is None or measured["date"] != today else   # only TODAY's bulletin
                      {"date": today, "aqi": measured["aqi"], "category": aqi_category(measured["aqi"])})
    if tomorrows is not None and tomorrows["target_date"] != tomorrow:
        tomorrows = None   # defensive: only a forecast FOR tomorrow is tomorrow's
    if todays is not None and todays["target_date"] != today:
        todays = None      # and only a forecast FOR today is today's
    status = "ok" if tomorrows is not None else ("not_yet" if now_ist.hour < LATE_HOUR else "missing")
    about_tomorrow = {"ok": f"Tomorrow's forecast ({tomorrow}) is ready.",
                      "not_yet": f"Tomorrow's forecast ({tomorrow}) arrives after about {NEXT_FORECAST_AT}, once "
                                 "today's CPCB bulletin is out.",
                      "missing": f"No forecast was saved for tomorrow ({tomorrow})."}[status]
    if day == "today":
        tomorrows = None   # only today's is asked for; status above still describes tomorrow's
    elif day == "tomorrow":
        todays = None
    if day == "today" and todays is None and status == "ok":
        return Forecast(city=city, showing="none", available=False, stale=True, status=status,
                        message_en=f"There is no forecast for today ({today}). {about_tomorrow}", today=today,
                        tomorrow=tomorrow, last_available_target_date=last_target, measured_today=measured_today,
                        model_version=MODEL_VERSION)
    if tomorrows is None and todays is None:
        latest = (f"The latest saved forecast is for {last_target}; it is not shown, because it is older than today."
                  if last_target else "No forecast has been saved yet.")
        message = (f"There is no forecast for tomorrow ({tomorrow}) yet. " if status == "not_yet"
                   else f"No forecast was saved for tomorrow ({tomorrow}). ")
        if status == "not_yet":
            message += f"It is made after about {NEXT_FORECAST_AT}, once today's CPCB bulletin is out. "
        if day != "tomorrow":   # with day="tomorrow" today's was not looked at, so nothing is said about it
            message += f"There is no forecast for today ({today}) either. {latest}"
        return Forecast(city=city, showing="none", available=False, stale=True, status=status, message_en=message,
                        today=today, tomorrow=tomorrow, last_available_target_date=last_target,
                        measured_today=measured_today, model_version=MODEL_VERSION)
    showing = "tomorrow" if tomorrows is not None else "today"
    prediction = tomorrows if tomorrows is not None else todays
    bulletin = prediction["bulletin_date"]
    if showing == "tomorrow":
        message, day, start, base, base_day = "Forecast for tomorrow.", "tomorrow", "today", "today", None
    else:
        message = (f"Today's forecast ({today}), made yesterday evening from the CPCB bulletin of {bulletin}. "
                   + about_tomorrow)
        day, start, base, base_day = "today", f"the bulletin of {bulletin}", f"{bulletin}", str(bulletin)
    level = prediction["warning_level"]
    if not prediction["is_live"]:
        message += " It was saved after 21:00 IST (late), so it does not count in live accuracy."
    return Forecast(
        city=city, showing=showing, available=True, stale=False, status=status, message_en=message, today=today,
        tomorrow=tomorrow, last_available_target_date=last_target, target_date=prediction["target_date"],
        bulletin_date=prediction["bulletin_date"], predicted_aqi=round(prediction["predicted_aqi"], 1),
        category=aqi_category(prediction["predicted_aqi"]),
        warning={"level": level, "message_en": WARNING_TEXT[level].format(day=day), "rule": WARNING_RULE},
        aqi_today=prediction["aqi_today"],
        explanation={"note": REASONS_NOTE.format(day=day, start=start, base=base),
                     **explain(prediction["shap_values"], prediction["shap_base"], prediction["predicted_change"],
                               base_day=base_day)},
        created_at=prediction["created_at"].astimezone(IST), is_live=prediction["is_live"],
        weather_hours_not_day1=prediction["weather_hours_not_day1"], measured_today=measured_today,
        model_version=MODEL_VERSION,
    )


def create_app(settings: Settings = None, clock=None, database=None, test_results=None, assistant_provider=None) -> FastAPI:
    """Build the app. Tests pass their own clock, database and assistant provider; normally everything comes from .env."""
    settings = settings or Settings.from_env()
    clock = clock or (lambda: datetime.now(timezone.utc))
    db = database or LiveDatabase(settings.database_url)
    tests = test_results or LockedTestResults()
    cities = load_cities()
    city_by_key = {c["name"].lower(): c for c in cities}
    limiter = RateLimiter(settings.rate_limit_per_minute)
    cache = ShortCache(settings.cache_seconds)
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)

    app = FastAPI(title="KalKiHawa API", version="1.0", docs_url=f"{PREFIX}/docs",
                  openapi_url=f"{PREFIX}/openapi.json", redoc_url=None)

    def now_ist() -> datetime:
        return clock().astimezone(IST)

    def find_city(name: str) -> dict:
        city = city_by_key.get(name.strip().lower())
        if city is None:
            raise HTTPException(status_code=404, detail="unknown city; see /api/v1/cities for the supported cities")
        return city

    def cached(request: Request, build):
        # today's IST date is part of the key, so an answer from before midnight is never reused after it
        return cache.get_or_build(f"{now_ist().date()}|{request.url.path}?{request.url.query}", build)

    # ---------------- middleware: rate limit, cache headers, one log line per request ----------------
    @app.middleware("http")
    async def limit_and_log(request: Request, call_next):
        started = time.perf_counter()
        allowed, retry_after = limiter.allow(visitor_address(request, settings.trusted_proxy_hops))
        try:
            if not allowed:
                response = JSONResponse({"detail": "too many requests, please slow down"}, status_code=429,
                                        headers={"Retry-After": str(retry_after)})
            else:
                response = await call_next(request)
        except Exception as error:
            log_json(event="request", method=request.method, path=request.url.path, status=500,
                     ms=round((time.perf_counter() - started) * 1000, 1), error_type=type(error).__name__)
            raise
        # health and the assistant are never cached: health must be current, and an answer belongs to one question
        cacheable = response.status_code == 200 and not request.url.path.endswith(("/health", "/assistant"))
        response.headers["Cache-Control"] = f"public, max-age={settings.cache_seconds}" if cacheable else "no-store"
        log_json(event="request", method=request.method, path=request.url.path, status=response.status_code,
                 ms=round((time.perf_counter() - started) * 1000, 1))
        return response

    # added last, so it is the outermost layer: even a 429 or 503 carries the CORS headers.
    # POST (with a JSON body) is allowed only while the assistant is switched on; otherwise the API is GET only.
    assistant_on = settings.assistant_enabled
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                       allow_methods=["GET", "POST"] if assistant_on else ["GET"],
                       allow_headers=["Content-Type"] if assistant_on else [], allow_credentials=False)

    # ---------------- errors: short messages, never internals or secrets ----------------
    @app.exception_handler(DatabaseUnavailable)
    async def database_down(request: Request, error: DatabaseUnavailable):
        log_json(event="database_unavailable", path=request.url.path, error_type=str(error))
        return JSONResponse({"detail": "the database is unavailable, please try again later"}, status_code=503,
                            headers={"Retry-After": "30"})

    @app.exception_handler(RequestValidationError)
    async def bad_input(request: Request, error: RequestValidationError):
        errors = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"]} for e in error.errors()]
        return JSONResponse({"detail": "invalid request", "errors": errors}, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception):
        log_json(event="unexpected_error", path=request.url.path, error_type=type(error).__name__)
        return JSONResponse({"detail": "internal error"}, status_code=500)

    # ---------------- endpoints ----------------
    @app.get(f"{PREFIX}/health", response_model=HealthResponse)
    def health():
        try:
            db.ping()
            runs, database = db.last_job_runs(), "ok"
        except DatabaseUnavailable as error:
            log_json(event="database_unavailable", path="/health", error_type=str(error))
            runs, database = {"last": None, "last_ok": None}, "down"
        body = HealthResponse(status="ok" if database == "ok" else "degraded", api="ok", database=database,
                              model_version=MODEL_VERSION, last_successful_job=_job_run(runs["last_ok"]),
                              last_job=_job_run(runs["last"]), checked_at=now_ist())
        return JSONResponse(body.model_dump(mode="json"), status_code=200 if database == "ok" else 503)

    @app.get(f"{PREFIX}/cities", response_model=CitiesResponse)
    def list_cities():
        return {"count": len(cities), "cities": [
            {"name": c["name"], "state": c["state"], "latitude": c["latitude"], "longitude": c["longitude"]}
            for c in cities]}

    def current_forecast(name: str, day: str = None) -> Forecast:
        now = now_ist()
        today, tomorrow = now.date(), now.date() + timedelta(days=1)
        return build_forecast(name, db.predictions_for(tomorrow, MODEL_VERSION).get(name),
                              db.predictions_for(today, MODEL_VERSION).get(name),
                              db.last_target_dates(MODEL_VERSION).get(name), now, day,
                              measured=db.actuals_on(today).get(name))

    @app.get(f"{PREFIX}/forecast", response_model=Forecast)
    def forecast(request: Request, city: str = Query(..., min_length=1, max_length=40),
                 day: Optional[Literal["today", "tomorrow"]] = Query(
                     None, description="Only this day's forecast. Without it: tomorrow's if it exists, else today's.")):
        name = find_city(city)["name"]
        return cached(request, lambda: current_forecast(name, day))

    @app.get(f"{PREFIX}/overview", response_model=OverviewResponse)
    def overview(request: Request):
        def build():
            now = now_ist()
            today, tomorrow = now.date(), now.date() + timedelta(days=1)
            for_tomorrow, for_today = db.predictions_for(tomorrow, MODEL_VERSION), db.predictions_for(today, MODEL_VERSION)
            last = db.last_target_dates(MODEL_VERSION)
            items = []
            for c in cities:
                # the same rule as /forecast: tomorrow's if it exists, else today's, never an older one
                p = for_tomorrow.get(c["name"]) or for_today.get(c["name"])
                showing = "none" if p is None else ("tomorrow" if p["target_date"] == tomorrow else "today")
                items.append(OverviewItem(
                    city=c["name"], showing=showing, available=p is not None,
                    target_date=None if p is None else p["target_date"],
                    bulletin_date=None if p is None else p["bulletin_date"],
                    predicted_aqi=None if p is None else round(p["predicted_aqi"], 1),
                    category=None if p is None else aqi_category(p["predicted_aqi"]),
                    warning_level=None if p is None else p["warning_level"],
                    aqi_today=None if p is None else p["aqi_today"], last_available_target_date=last.get(c["name"])))
            # tomorrow's forecasts first, then today's, then cities with none; each group worst first.
            # Numbers for different days are never ranked against each other.
            group = {"tomorrow": 0, "today": 1, "none": 2}
            items.sort(key=lambda i: (group[i.showing], -(i.predicted_aqi or 0), i.city))
            counts = {s: sum(i.showing == s for i in items) for s in group}
            return OverviewResponse(
                today=today, tomorrow=tomorrow, showing_tomorrow=counts["tomorrow"], showing_today=counts["today"],
                showing_none=counts["none"],
                note=("Each city shows tomorrow's forecast if it exists, otherwise today's (made yesterday evening), "
                      "never an older one. " + WARNING_RULE), cities=items)
        return cached(request, build)

    @app.get(f"{PREFIX}/history", response_model=HistoryResponse)
    def history(request: Request, city: str = Query(..., min_length=1, max_length=40),
                days: int = Query(30, ge=1, le=MAX_HISTORY_DAYS)):
        name = find_city(city)["name"]

        def build():
            tomorrow = now_ist().date() + timedelta(days=1)
            live = [HistoryRow(source="live", target_date=r["target_date"], predicted_aqi=round(r["predicted_aqi"], 1),
                               actual_aqi=r["actual"], persistence_aqi=r["persistence_aqi"])
                    for r in db.live_history(name, tomorrow - timedelta(days=days - 1), tomorrow, MODEL_VERSION)]
            test_rows = [HistoryRow(**r) for r in tests.last_days(name, days)]
            return HistoryResponse(
                city=name, days=days, live=live, test_2026=test_rows,
                note=("Two separate records, never mixed. 'live': predictions saved before 21:00 IST on the day before "
                      f"the target, for the last {days} target dates up to tomorrow. 'test_2026': the locked 2026 test "
                      f"(last {days} target dates of 2026-01-01..2026-12-23), predicted afterwards from saved data, "
                      "so it is not a live record. persistence_aqi is 'tomorrow = today'."))
        return cached(request, build)

    @app.get(f"{PREFIX}/performance", response_model=PerformanceResponse)
    def performance(request: Request):
        def build():
            accuracy = db.live_accuracy(MODEL_VERSION)
            overall = accuracy["overall"]
            days = int(overall["days"]) if overall else 0
            note = (f"Live predictions only (saved before 21:00 IST), on {days} city-days whose actual AQI is known. "
                    "Late predictions are not counted.")
            if days < MIN_LIVE_DAYS_TO_JUDGE:
                note += f" Fewer than {MIN_LIVE_DAYS_TO_JUDGE} city-days so far: too few to judge."
            live = LiveAccuracy(
                days=days, cities=int(overall["cities"]) if overall else 0,
                avg_city_model_mae=None if not overall else round(float(overall["avg_city_model_mae"]), 2),
                avg_city_persistence_mae=None if not overall else round(float(overall["avg_city_persistence_mae"]), 2),
                per_city=[{"city": r["city"], "days": int(r["days"]), "model_mae": round(float(r["model_mae"]), 2),
                           "persistence_mae": round(float(r["persistence_mae"]), 2)} for r in accuracy["per_city"]],
                note=note)
            return PerformanceResponse(model_version=MODEL_VERSION, live=live, test_2026=tests.summary)
        return cached(request, build)

    @app.get(f"{PREFIX}/monitoring", response_model=MonitoringResponse)
    def monitoring(request: Request):
        """Read-only health of the live record: accuracy, missed days, late runs, weather lead. Warns only."""
        def build():
            rows = db.monitoring_rows(MODEL_VERSION)
            report = monitoring_report(**rows, cities=[c["name"] for c in cities], today=now_ist().date())
            return MonitoringResponse(model_version=MODEL_VERSION, **report)
        return cached(request, build)

    add_assistant_routes(app, PREFIX, settings, current_forecast, now_ist, log_json, provider=assistant_provider,
                         visitor=lambda request: visitor_address(request, settings.trusted_proxy_hops))
    return app
