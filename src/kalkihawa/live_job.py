"""The daily live job: predict tomorrow's AQI for every city, save it before the actual is known.

D = today in IST (the bulletin date), T = D + 1 (the target date).
1. Read the bulletins for D-6 .. D. Each one is also stored as the ACTUAL for its own date.
2. For each city, separately (one failing city never stops the others):
   checks -> forecast -> features (the SAME functions as training) -> frozen model -> SHAP -> insert.
3. Record the run. Status 'error' if anything unexpected happened, 'incomplete' if a city is still
   without a prediction, else 'ok'.
A city with missing or doubtful data gets NO prediction and a logged reason. Nothing is ever guessed.

Reliability:
- Only one run at a time: a run first takes a PostgreSQL advisory lock. If another run holds it, this run
  does nothing. The lock disappears when a run's connection closes, even if that run crashed or was killed.
- One total time budget per run (MAX_RUN_SECONDS). Each download gets the smaller of its own limit and the
  time left. When time runs out, the remaining work is skipped with a reason; the next run does it.
- Every insert is its own transaction, so a run that stops half-way leaves only complete rows behind.
"""
import hashlib
import json
import time
import uuid
from datetime import date, datetime, time as clock_time, timedelta

import pandas as pd

from kalkihawa.config import CPCB_BULLETIN_URL, OPEN_METEO_URL, TIMEZONE, WARNING_LEVELS
from kalkihawa.cpcb_pdf import PDF_TOTAL_SECONDS, bulletin_url, fetch_pdf_bytes, pdf_text, read_bulletin_text
from kalkihawa.features import MIN_DAYS_FOR_7DAY, city_features
from kalkihawa.final_model import group_city_columns
from kalkihawa.weather_data import (
    HOURS_PER_WINDOW, WEATHER_TOTAL_SECONDS, fetch_live_forecasts, summarise_window, window_for_target,
)

HISTORY_DAYS = 7          # bulletins D-6 .. D: what the AQI features need
LIVE_UNTIL_HOUR = 21      # created at or after 21:00 IST on D = late, not counted as live
# GitHub can start a scheduled run hours late (a 20:30 IST run once started at 01:49 IST the next day).
# So the job decides from the actual IST time, never from which schedule fired:
RUN_WINDOW_OPENS = clock_time(17, 30)  # a real run before 17:30 IST does nothing: today's bulletin is not out
FINAL_RUN_FROM = clock_time(20, 15)    # a run at or after 20:15 IST is the day's final run
MAX_RUN_SECONDS = 15 * 60  # one run's total time budget (the GitHub job limit is longer: 25 minutes)
MIN_SECONDS_TO_START_DOWNLOAD = 10


class LiveSources:
    """The real websites."""

    def bulletin(self, day: date, total_seconds: float = PDF_TOTAL_SECONDS) -> dict:
        content = fetch_pdf_bytes(day, total_seconds=total_seconds)
        return {"text": pdf_text(content), "sha256": hashlib.sha256(content).hexdigest(),
                "url": bulletin_url(day, CPCB_BULLETIN_URL)}

    def forecasts(self, cities: list, target: date, total_seconds: float = WEATHER_TOTAL_SECONDS) -> dict:
        """One request for all cities: {city name: hourly DataFrame or the Exception for that city}."""
        return fetch_live_forecasts(cities, target, total_seconds=total_seconds)


def warning_level(predicted_aqi: float, alert_cutoff: float) -> str:
    """Frozen rules: Alert if predicted > the frozen Alert cutoff (190), Caution if > 100."""
    if predicted_aqi > alert_cutoff:
        return "Alert"
    if predicted_aqi > WARNING_LEVELS["Caution"]:
        return "Caution"
    return "none"


class JsonLog:
    """Structured logs: one JSON object per line."""

    def __init__(self, run_id, printer=print):
        self.run_id, self.printer, self.lines = run_id, printer, []

    def __call__(self, event: str, **fields):
        line = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "run_id": str(self.run_id),
                "event": event, **fields}
        self.lines.append(line)
        self.printer(json.dumps(line, default=str, ensure_ascii=False))


def run_job(now_ist: datetime, sources, store, cities: list, models, alert_cutoff: float,
            final_run: bool = False, github_run_id: str = None, printer=print,
            max_seconds: float = MAX_RUN_SECONDS, clock=time.monotonic) -> dict:
    """Run once for bulletin date D = now_ist's date. Returns a summary (status, counts, log lines)."""
    run_id = uuid.uuid4()
    log = JsonLog(run_id, printer)
    if not store.try_lock():
        log("run_skipped_overlap", note="another run is still working; this run does nothing")
        return {"status": "overlap", "exit_code": 0, "counts": {"predicted": 0, "already": 0, "skipped": 0, "errors": 0},
                "run_id": run_id, "log": log.lines, "bulletin_date": now_ist.date()}
    deadline = clock() + max_seconds
    try:
        return _run_locked(now_ist, sources, store, cities, models, alert_cutoff, final_run, github_run_id,
                           run_id, log, lambda: deadline - clock())
    finally:
        store.unlock()


def _run_locked(now_ist, sources, store, cities, models, alert_cutoff, final_run, github_run_id,
                run_id, log, time_left) -> dict:
    started = pd.Timestamp.now(tz=TIMEZONE).to_pydatetime()
    D = now_ist.date()
    T = D + timedelta(days=1)
    late = now_ist.hour >= LIVE_UNTIL_HOUR
    log("run_started", bulletin_date=D, target_date=T, model_version=models.version, final_run=final_run,
        late=late, now_ist=now_ist.isoformat(timespec="minutes"))
    if late:
        log("late_run", note=f"after {LIVE_UNTIL_HOUR}:00 IST: predictions are saved but not counted as live")

    # ---------------- 1. bulletins D-6 .. D (and their actuals) ----------------
    # Older days already in the actuals table (same parser, same PDFs) are not downloaded again.
    # Today's bulletin is always downloaded.
    stored = store.recent_actuals(D - timedelta(days=HISTORY_DAYS - 1), D - timedelta(days=1))
    names = {c["name"] for c in cities}
    bulletins = {}  # day -> {"rows": {city: row}, "sha256", "url"} or {"error": reason}
    for offset in range(HISTORY_DAYS):  # today first: without it there is nothing to predict
        day = D - timedelta(days=offset)
        known = {city: aqi for (city, d), aqi in stored.items() if d == day}
        if day < D and names <= set(known):
            bulletins[day] = {"rows": {city: {"aqi": aqi} for city, aqi in known.items()}, "from": "actuals table"}
            log("bulletin_from_actuals", day=day, cities=len(known))
            continue
        if time_left() < MIN_SECONDS_TO_START_DOWNLOAD:
            bulletins[day] = {"error": "run time limit reached before this download"}
            log("bulletin_failed", day=day, reason=bulletins[day]["error"])
            continue
        bulletins[day] = read_and_store_bulletin(day, sources, store, cities, run_id, log,
                                                 total_seconds=min(PDF_TOTAL_SECONDS, time_left()))

    bulletins = dict(sorted(bulletins.items()))

    # ---------------- 2. one city at a time ----------------
    already = store.existing_cities(T, models.version)
    counts = {"predicted": 0, "already": 0, "skipped": 0, "errors": 0}

    def skip(city_name, reason, error=False):
        counts["skipped"] += 1
        counts["errors"] += int(error)
        log("city_skipped", city=city_name, target_date=T, reason=reason, error=error)
        try:
            store.insert_skipped(run_id, city_name, T, reason)
        except Exception as store_error:  # noqa: BLE001
            counts["errors"] += 1
            log("skip_not_saved", city=city_name, reason=f"{type(store_error).__name__}: {store_error}")

    # one forecast request for every city that still needs a prediction
    need = [c for c in cities if c["name"] not in already]
    forecasts, forecast_error = {}, None
    if need and time_left() < MIN_SECONDS_TO_START_DOWNLOAD:
        forecast_error = "run time limit reached before the forecast download"
    elif need:
        try:
            forecasts = sources.forecasts(need, T, total_seconds=min(WEATHER_TOTAL_SECONDS, time_left()))
            log("forecast_read", cities=len(need))
        except Exception as error:  # noqa: BLE001 - outside service down: no forecast this run, next run retries
            forecast_error = f"{type(error).__name__}: {error}"
            log("forecast_failed", reason=forecast_error)

    for city in cities:
        name = city["name"]
        if name in already:
            counts["already"] += 1
            log("city_already_predicted", city=name, target_date=T)
            continue
        try:
            reason = check_today(bulletins[D], name, D)
            if reason:
                skip(name, reason)
                continue
            history = [{"date": pd.Timestamp(day), "aqi": float(b["rows"][name]["aqi"])}
                       for day, b in bulletins.items()
                       if "rows" in b and name in b["rows"] and 0 <= b["rows"][name]["aqi"] <= 500]
            if len(history) < MIN_DAYS_FOR_7DAY:
                skip(name, f"only {len(history)} of {HISTORY_DAYS} recent bulletins have {name} "
                           f"(need {MIN_DAYS_FOR_7DAY}, as in training)")
                continue
            if forecast_error:
                skip(name, f"forecast download failed: {forecast_error}")
                continue
            hourly = forecasts[name]
            if isinstance(hourly, Exception):  # the answer for this one city was not usable
                raise hourly
            hours_t, hours_d = summarise_window(hourly, T)["weather_hours"], summarise_window(hourly, D)["weather_hours"]
            if hours_t != HOURS_PER_WINDOW or hours_d != HOURS_PER_WINDOW:
                skip(name, f"forecast incomplete: {hours_t} of {HOURS_PER_WINDOW} hours for {T}, "
                           f"{hours_d} of {HOURS_PER_WINDOW} for {D}")
                continue
            start, end = window_for_target(T)
            window = hourly[(hourly["time"] >= start) & (hourly["time"] <= end)]
            not_day1 = int(window["same_as_latest"].sum())

            row = city_features(name, pd.DataFrame(history), hourly.drop(columns="same_as_latest"), [T])
            predicted = float(models.predict(row)[0])
            change = float(models.predicted_change_per_model(row).mean(axis=0)[0])
            base, values = models.shap_values(row)
            if abs(base + values.sum() - change) > 1e-3:
                raise RuntimeError("SHAP values do not add up to the predicted change")
            shap = group_city_columns(values, models.meta["feature_order"]).iloc[0].to_dict()
            today = int(bulletins[D]["rows"][name]["aqi"])
            prediction = {
                "run_id": run_id, "city": name, "bulletin_date": D, "target_date": T,
                "model_version": models.version, "predicted_aqi": round(predicted, 3),
                "predicted_change": round(change, 3), "aqi_today": today, "persistence_aqi": today,
                "warning_level": warning_level(predicted, alert_cutoff), "shap_base": round(base, 4),
                "shap_values": {k: round(float(v), 4) for k, v in shap.items()},
                "features": {c: (None if pd.isna(row.iloc[0][c]) else float(row.iloc[0][c])) for c in models.numeric},
                "weather_hours_not_day1": not_day1,
                "sources": {
                    "bulletins": {str(day): {"url": b.get("url"), "sha256": b.get("sha256"), "error": b.get("error"),
                                             "from": b.get("from", "pdf")}
                                  for day, b in bulletins.items()},
                    "weather": {"api": OPEN_METEO_URL, "window": [str(start), str(end)],
                                "hours_not_day1_for_T": not_day1,
                                "hours_not_day1_for_D": int(hourly[(hourly["time"] >= window_for_target(D)[0])
                                                                   & (hourly["time"] <= window_for_target(D)[1])]
                                                            ["same_as_latest"].sum())},
                },
            }
            result = store.insert_prediction(prediction)
            if result.get("inserted") or result.get("dry_run"):
                counts["predicted"] += 1
            else:
                counts["already"] += 1  # another run saved it a moment earlier
            log("city_predicted", city=name, target_date=T, predicted_aqi=prediction["predicted_aqi"],
                aqi_today=today, warning_level=prediction["warning_level"], weather_hours_not_day1=not_day1,
                **{k: v for k, v in result.items() if k != "inserted"}, inserted=result.get("inserted"))
        except Exception as error:  # noqa: BLE001 - one failing city must not stop the others
            skip(name, f"error: {type(error).__name__}: {error}", error=True)

    # ---------------- 3. the run itself ----------------
    missing = len(cities) - counts["predicted"] - counts["already"]
    status = "error" if counts["errors"] else ("incomplete" if missing else "ok")
    run = {"run_id": run_id, "github_run_id": github_run_id, "bulletin_date": D, "started_at": started,
           "finished_at": pd.Timestamp.now(tz=TIMEZONE).to_pydatetime(), "final_run": final_run, "status": status,
           "cities_predicted": counts["predicted"], "cities_already": counts["already"],
           "cities_skipped": counts["skipped"]}
    try:
        store.insert_job_run(run)
    except Exception as error:  # noqa: BLE001
        status = "error"
        log("run_not_saved", reason=f"{type(error).__name__}: {error}")
    exit_code = 1 if status == "error" or (final_run and status != "ok") else 0
    log("run_finished", status=status, exit_code=exit_code, **counts)
    return {"status": status, "exit_code": exit_code, "counts": counts, "run_id": run_id, "log": log.lines,
            "bulletin_date": D, "target_date": T}


def read_and_store_bulletin(day: date, sources, store, cities: list, run_id, log,
                            total_seconds: float = PDF_TOTAL_SECONDS) -> dict:
    """Download and read one bulletin; store every valid city value as the ACTUAL for that day.
    Returns {"rows": {city: row}, "sha256", "url", "problems"} or {"error": reason}."""
    try:
        b = sources.bulletin(day, total_seconds=total_seconds)
        rows, problems = read_bulletin_text(b["text"], cities, day, f"bulletin {day}")
    except Exception as error:  # noqa: BLE001 - a missing bulletin only removes that day
        reason = f"{type(error).__name__}: {error}"
        log("bulletin_failed", day=day, reason=reason)
        return {"error": reason}
    log("bulletin_read", day=day, cities=len(rows), problems=problems)
    for r in rows:
        if not 0 <= r["aqi"] <= 500:
            log("actual_refused", city=r["city"], day=day, aqi=r["aqi"], reason="AQI outside 0-500")
            continue
        try:
            result = store.insert_actual({**r, "pdf_sha256": b["sha256"], "run_id": run_id})
            if result == "conflict":
                log("actual_conflict", city=r["city"], day=day, new_aqi=r["aqi"])
        except Exception as error:  # noqa: BLE001
            log("actual_failed", city=r["city"], day=day, reason=f"{type(error).__name__}: {error}")
    return {"rows": {r["city"]: r for r in rows}, "sha256": b["sha256"], "url": b["url"], "problems": problems}


def fetch_actuals(days: list, sources, store, cities: list, printer=print) -> dict:
    """Store actuals from the bulletins of the given days (filling gaps is fine: actuals are facts, not
    predictions). Returns {day: number of cities read}."""
    run_id = uuid.uuid4()
    log = JsonLog(run_id, printer)
    return {day: len(read_and_store_bulletin(day, sources, store, cities, run_id, log).get("rows", {})) for day in days}


def check_today(bulletin: dict, city_name: str, day: date):
    """Reason not to predict from today's bulletin, or None if it is fine."""
    if "error" in bulletin:
        return f"bulletin for {day} not usable: {bulletin['error']}"
    if city_name not in bulletin["rows"]:
        found = [p for p in bulletin.get("problems", []) if city_name in p]
        return f"{city_name} missing from bulletin for {day}" + (f" ({found[0]})" if found else "")
    aqi = bulletin["rows"][city_name]["aqi"]
    if not 0 <= aqi <= 500:
        return f"AQI {aqi} for {city_name} on {day} is outside 0-500"
    return None


def run_window(now_ist: datetime) -> str:
    """'outside' before 17:30 IST, 'final' from 20:15 IST, else 'normal'. Only the IST clock time counts."""
    if now_ist.time() < RUN_WINDOW_OPENS:
        return "outside"
    return "final" if now_ist.time() >= FINAL_RUN_FROM else "normal"


def now_in_ist() -> datetime:
    return pd.Timestamp.now(tz=TIMEZONE).to_pydatetime()
