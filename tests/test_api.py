"""The read-only API, tested against the LOCAL Docker test database (wiped for every test) and the committed
2026 test files. The database tests need TEST_DATABASE_URL (docker compose up -d db)."""
import json
import logging
import os
import secrets
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from kalkihawa.api import reasons
from kalkihawa.api.app import IST, WARNING_TEXT, create_app
from kalkihawa.api.data import TEST_ROWS_FILE, TEST_SUMMARY_FILE, DatabaseUnavailable, LiveDatabase
from kalkihawa.api.settings import Settings
from kalkihawa.config import ROOT, load_cities
from kalkihawa.live_db import PostgresStore, apply_schema, connect, setup_api_role

TEST_URL = os.getenv("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set (docker compose up -d db)")
API_ROLE = "kalkihawa_api_test"
DOWN_URL = "postgresql://kalkihawa_api:not-the-real-password@127.0.0.1:1/kalkihawa"  # nothing listens on port 1
CITIES = [c["name"] for c in load_cities()]
FEATURES = list(reasons.GROUP_OF_FEATURE)


def at(clock: str) -> datetime:
    return datetime.fromisoformat(clock).replace(tzinfo=IST)


def client(url: str, clock: str = "2026-12-23 19:30", **settings) -> TestClient:
    options = {"cors_origins": ("http://localhost:5173",), "cache_seconds": 0, "rate_limit_per_minute": 0} | settings
    app = create_app(Settings(database_url=url, **options), clock=lambda: at(clock))
    return TestClient(app, raise_server_exceptions=False)


# ---------------- test database helpers ----------------
@pytest.fixture()
def db():
    """Fresh tables in the _test database. Returns (owner connection, URL of the SELECT-only API user)."""
    assert TEST_URL.rsplit("/", 1)[-1].split("?")[0].endswith("_test"), "refusing to wipe a non-test database"
    owner = connect(TEST_URL)
    owner.execute("DROP SCHEMA public CASCADE")
    owner.execute("CREATE SCHEMA public")
    apply_schema(owner)
    password = secrets.token_urlsafe(16)
    setup_api_role(owner, password, role=API_ROLE)
    yield owner, make_conninfo(TEST_URL, user=API_ROLE, password=password)
    owner.close()


def set_clock(owner, clock: str):
    owner.execute("CREATE OR REPLACE FUNCTION public.kalkihawa_now() RETURNS timestamptz LANGUAGE sql STABLE "
                  f"AS $$ SELECT timestamptz '{clock}+05:30' $$")


def shap_for(today_push=-10.0, wind=5.0, humidity=-2.0, city=0.5, season=1.5):
    values = {f: 0.0 for f in FEATURES}
    values.update(aqi_today=today_push, wind_speed_mean=wind, humidity_mean=humidity, city=city, doy_sin=season)
    return values


def add_prediction(owner, city: str, bulletin: str, today: int, saved_at: str = "18:30", level: str = None, **shap):
    """Insert a prediction the way the job does (the database checks the date and sets is_live)."""
    set_clock(owner, f"{bulletin} {saved_at}")
    values, base = shap_for(**shap), 1.0
    change = base + sum(values.values())
    predicted = today + change
    level = level or ("Alert" if predicted > 190 else "Caution" if predicted > 100 else "none")
    day = date.fromisoformat(bulletin)
    row = {"run_id": "00000000-0000-0000-0000-000000000001", "city": city, "bulletin_date": day,
           "target_date": day + timedelta(days=1), "model_version": "phase3b", "predicted_aqi": predicted,
           "predicted_change": change, "aqi_today": today, "persistence_aqi": today, "warning_level": level,
           "shap_base": base, "shap_values": values, "features": {}, "weather_hours_not_day1": 3, "sources": {}}
    assert PostgresStore(owner).insert_prediction(row)["inserted"]
    return predicted


def add_actual(owner, city: str, day: str, aqi: int):
    owner.execute("INSERT INTO actuals (city, date, aqi, category, source, pdf_sha256, run_id) "
                  "VALUES (%s, %s, %s, 'x', 'test', 'x', gen_random_uuid())", [city, day, aqi])


def add_job_run(owner, bulletin: str, finished: str, status: str):
    owner.execute("INSERT INTO job_runs (run_id, bulletin_date, started_at, finished_at, final_run, status, "
                  "cities_predicted, cities_already, cities_skipped) "
                  "VALUES (gen_random_uuid(), %s, %s, %s, false, %s, 10, 0, 0)",
                  [bulletin, at(finished), at(finished), status])


# ---------------- reasons (no database) ----------------
def test_reasons_are_grouped_and_add_up():
    values = shap_for(today_push=-23.6, wind=-15.0, humidity=-4.5, city=-0.3, season=2.5)
    values["wind_speed_change"] = -4.9
    values["aqi_lag1"] = -2.8
    base, change = 0.2, 0.2 + sum(values.values())
    result = reasons.explain(values, base, change)
    assert result["todays_level"] == {"group": "todays_level", "kind": "todays_level", "direction": "down",
                                      "size": 23.6, "wording_en": "Today's AQI level pushes AQI down by 23.6 compared with today"}
    top = result["top_reasons"]
    assert [r["group"] for r in top] == ["wind_speed", "humidity", "recent_aqi"]   # biggest first, today excluded
    assert top[0]["size"] == 19.9 and top[0]["direction"] == "down" and top[0]["kind"] == "weather"
    assert all("compared with today" in r["wording_en"] for r in top)
    signed = lambda r: r["size"] if r["direction"] == "up" else -r["size"]  # noqa: E731
    rebuilt = result["model_base"] + signed(result["todays_level"]) + sum(map(signed, top)) + result["other_reasons_total"]
    assert rebuilt == pytest.approx(result["predicted_change"], abs=0.2)  # only display rounding differs


def test_reasons_refuse_unknown_features_and_values_that_do_not_add_up():
    with pytest.raises(ValueError, match="unknown SHAP features"):
        reasons.explain(shap_for() | {"pm25_satellite": 3.0}, 1.0, 0.0)
    with pytest.raises(ValueError, match="do not add up"):
        reasons.explain(shap_for(), 1.0, predicted_change=50.0)


def test_every_model_feature_has_a_reason_group():
    meta = json.loads((ROOT / "models" / "phase3b" / "metadata.json").read_text(encoding="utf-8"))
    grouped = {"city" if f.startswith("city=") else f for f in meta["feature_order"]}
    assert grouped == set(reasons.GROUP_OF_FEATURE)


# ---------------- no database needed ----------------
def test_cities_works_even_when_the_database_is_down():
    r = client(DOWN_URL).get("/api/v1/cities")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 10 and [c["name"] for c in body["cities"]] == CITIES
    assert set(body["cities"][0]) == {"name", "state", "latitude", "longitude"}


@pytest.mark.parametrize("path", ["/api/v1/forecast?city=Jaipur", "/api/v1/overview",
                                  "/api/v1/history?city=Jaipur&days=7", "/api/v1/performance"])
def test_database_down_gives_503_without_internals(path):
    r = client(DOWN_URL).get(path)
    assert r.status_code == 503
    assert r.json() == {"detail": "the database is unavailable, please try again later"}
    assert r.headers["cache-control"] == "no-store" and r.headers["retry-after"] == "30"
    assert "not-the-real-password" not in r.text and "127.0.0.1" not in r.text


def test_health_reports_database_down_with_503():
    r = client(DOWN_URL).get("/api/v1/health")
    body = r.json()
    assert r.status_code == 503
    assert body["status"] == "degraded" and body["api"] == "ok" and body["database"] == "down"
    assert body["last_successful_job"] is None and "not-the-real-password" not in r.text


def test_unexpected_error_gives_a_plain_500():
    class Broken(LiveDatabase):
        def predictions_for(self, target, version):
            raise RuntimeError("secret internal detail at line 42")
    app = create_app(Settings(database_url=DOWN_URL, rate_limit_per_minute=0), clock=lambda: at("2026-12-23 19:30"),
                     database=Broken(DOWN_URL))
    r = TestClient(app, raise_server_exceptions=False).get("/api/v1/overview")
    assert r.status_code == 500 and r.json() == {"detail": "internal error"} and "secret" not in r.text


@pytest.mark.parametrize("path", ["/api/v1/forecast?city=Paris", "/api/v1/history?city=Paris&days=7",
                                  "/api/v1/forecast?city=" + "x" * 40])
def test_unknown_city_gives_404(path):
    r = client(DOWN_URL).get(path)  # the city is checked before the database is asked
    assert r.status_code == 404
    assert r.json() == {"detail": "unknown city; see /api/v1/cities for the supported cities"}


@pytest.mark.parametrize("query", ["city=Jaipur&days=0", "city=Jaipur&days=366", "city=Jaipur&days=abc",
                                   "city=Jaipur&days=-5", "days=7", "city=&days=7", "city=" + "x" * 41])
def test_bad_input_gives_422(query):
    r = client(DOWN_URL).get("/api/v1/history?" + query)
    assert r.status_code == 422
    body = r.json()
    assert body["detail"] == "invalid request" and body["errors"] and {"field", "message"} <= set(body["errors"][0])


def test_rate_limit_gives_429_with_retry_after():
    c = client(DOWN_URL, rate_limit_per_minute=3)
    codes = [c.get("/api/v1/cities").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    r = c.get("/api/v1/cities")
    assert r.json() == {"detail": "too many requests, please slow down"} and 0 < int(r.headers["retry-after"]) <= 60


def test_cors_allows_only_the_configured_origin():
    c = client(DOWN_URL)
    allowed = c.get("/api/v1/cities", headers={"Origin": "http://localhost:5173"})
    other = c.get("/api/v1/cities", headers={"Origin": "https://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers
    preflight = c.options("/api/v1/cities", headers={"Origin": "http://localhost:5173",
                                                    "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 400  # only GET is allowed


def test_only_get_is_allowed():
    c = client(DOWN_URL)
    assert c.post("/api/v1/cities").status_code == 405
    assert c.delete("/api/v1/forecast?city=Jaipur").status_code == 405


def test_logs_are_json_without_ip_or_secrets(caplog):
    with caplog.at_level(logging.INFO, logger="kalkihawa.api"):
        client(DOWN_URL).get("/api/v1/forecast?city=Jaipur")
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "kalkihawa.api"]
    request = [line for line in lines if line["event"] == "request"][0]
    assert request["path"] == "/api/v1/forecast" and request["status"] == 503 and request["ms"] >= 0
    assert set(request) == {"time", "event", "method", "path", "status", "ms"}
    text = caplog.text
    assert "testclient" not in text and "not-the-real-password" not in text  # no client address, no password


def test_the_api_never_loads_the_model_or_the_downloaders():
    code = ("import sys, kalkihawa.api.app; "
            "print(sorted(m for m in ('xgboost', 'shap', 'pandas', 'requests', 'kalkihawa.final_model', "
            "'kalkihawa.live_job', 'kalkihawa.cpcb_pdf', 'kalkihawa.weather_data') if m in sys.modules))")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                            env=os.environ | {"PYTHONPATH": str(ROOT / "src")})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_no_warning_text_never_calls_the_air_safe():
    assert all("safe" not in text.lower() for text in WARNING_TEXT.values())
    source = (ROOT / "src" / "kalkihawa" / "api" / "app.py").read_text(encoding="utf-8").lower()
    assert source.count("safe") == 1 and 'never call the air "safe"' in source  # only in the comment forbidding it


def test_committed_test_files_match_their_summary():
    import csv
    with open(TEST_ROWS_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    summary = json.loads(TEST_SUMMARY_FILE.read_text(encoding="utf-8"))
    assert len(rows) == summary["rows"] == 3550
    assert min(r["target_date"] for r in rows) == "2026-01-01" and max(r["target_date"] for r in rows) == "2026-12-23"
    by_city = {}
    for r in rows:
        by_city.setdefault(r["city"], []).append(abs(float(r["predicted"]) - int(r["actual"])))
    avg = sum(sum(v) / len(v) for v in by_city.values()) / len(by_city)
    # the CSV keeps predictions to 2 decimals; the summary keeps the full-precision MAE (rounded only when shown)
    assert round(avg, 2) == round(summary["mae"]["avg_city_model"], 2) == 13.16
    assert round(summary["mae"]["avg_city_persistence"], 2) == 15.72
    assert [round(x, 2) for x in summary["mae"]["improvement_95_interval"]] == [2.07, 3.07]
    assert summary["days_per_city"] == 355 and summary["cities"] == 10
    assert summary["new_alert_days"]["model"]["other_9_cities"] == {"new_days": 38, "caught": 5}


def test_every_test_number_the_website_shows_matches_the_committed_report():
    """The website rounds each summary number ONCE, to the report's own precision: per-city MAE to 1 decimal,
    the averages, improvement and interval to 2. Each of those strings must appear in the report as printed."""
    summary = json.loads(TEST_SUMMARY_FILE.read_text(encoding="utf-8"))
    report = (ROOT / "reports" / "phase3b_test_results.md").read_text(encoding="utf-8")
    mae = summary["mae"]
    for city, m in mae["per_city"].items():
        row = f"| {city} | {summary['days_per_city']} | {m['model']:.1f} / {m['persistence']:.1f} /"
        assert row in report, row
    assert f"**{mae['avg_city_model']:.2f} / {mae['avg_city_persistence']:.2f} /" in report
    low, high = mae["improvement_95_interval"]
    assert f"MAE improvement over persistence: {mae['improvement']:+.2f}, 95% block-bootstrap interval [{low:+.2f}, {high:+.2f}]" in report
    # the two numbers that used to be wrong on the page because of double rounding
    assert f"{mae['per_city']['Hyderabad']['model']:.1f}" == "5.4"
    assert f"{mae['per_city']['Bengaluru']['persistence']:.1f}" == "9.9"


# ---------------- local Docker test database ----------------
@needs_db
def test_api_user_cannot_write(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207)
    with psycopg.connect(api_url, autocommit=True) as conn:
        assert conn.execute("SELECT count(*) FROM predictions").fetchone()[0] == 1   # reading works
        conn.execute("SET default_transaction_read_only = off")  # even with read-only sessions switched off...
        for statement in [
            "INSERT INTO actuals (city, date, aqi, category, source, pdf_sha256, run_id) "
            "VALUES ('Jaipur', '2026-12-24', 1, 'x', 'x', 'x', gen_random_uuid())",
            "UPDATE predictions SET predicted_aqi = 1",
            "DELETE FROM predictions",
            "TRUNCATE predictions",
            "CREATE TABLE sneaky (x int)",
            "CREATE OR REPLACE FUNCTION public.kalkihawa_now() RETURNS timestamptz LANGUAGE sql AS $$ SELECT now() $$",
        ]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):  # ...the user simply has no right to write
                conn.execute(statement)
    with psycopg.connect(api_url, autocommit=True) as conn:  # and by default every session is read-only
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            conn.execute("INSERT INTO skipped (run_id, city, target_date, reason) "
                         "VALUES (gen_random_uuid(), 'x', '2026-12-24', 'x')")
    assert owner.execute("SELECT count(*), max(predicted_aqi) FROM predictions").fetchone()[0] == 1


@needs_db
def test_health_shows_the_last_successful_job(db):
    owner, api_url = db
    add_job_run(owner, "2026-12-22", "2026-12-22 18:40", "ok")
    add_job_run(owner, "2026-12-23", "2026-12-23 18:40", "incomplete")
    r = client(api_url).get("/api/v1/health")
    body = r.json()
    assert r.status_code == 200 and body["status"] == "ok" and body["database"] == "ok"
    assert body["last_successful_job"] == {"bulletin_date": "2026-12-22", "finished_at": "2026-12-22T18:40:00+05:30",
                                           "status": "ok"}
    assert body["last_job"]["status"] == "incomplete" and r.headers["cache-control"] == "no-store"


@needs_db
def test_forecast_for_tomorrow(db):
    owner, api_url = db
    predicted = add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    r = client(api_url, clock="2026-12-23 19:30").get("/api/v1/forecast?city=jaipur")  # any letter case
    body = r.json()
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=0"
    assert body["available"] is True and body["stale"] is False and body["status"] == "ok"
    assert body["city"] == "Jaipur" and body["target_date"] == body["tomorrow"] == "2026-12-24"
    assert body["bulletin_date"] == "2026-12-23" and body["aqi_today"] == 207
    assert body["predicted_aqi"] == round(predicted, 1) == 164.5  # 207 + base 1 - 23.6 - 19.9 - 2 + 0.5 + 1.5
    assert body["category"] == "Moderate" and body["warning"]["level"] == "Caution"
    assert body["created_at"] == "2026-12-23T18:30:00+05:30" and body["is_live"] is True
    assert body["weather_hours_not_day1"] == 3 and body["model_version"] == "phase3b"
    explanation = body["explanation"]
    assert explanation["todays_level"]["direction"] == "down" and explanation["todays_level"]["size"] == 23.6
    assert [r["group"] for r in explanation["top_reasons"]] == ["wind_speed", "humidity", "season"]
    assert "todays_level" not in [r["group"] for r in explanation["top_reasons"]]
    assert "not proven causes" in explanation["note"] and "compared with today" in explanation["note"]


@needs_db
def test_no_warning_forecast_does_not_say_safe(db):
    owner, api_url = db
    add_prediction(owner, "Hyderabad", "2026-12-23", today=84)
    r = client(api_url).get("/api/v1/forecast?city=Hyderabad")
    body = r.json()
    assert body["warning"]["level"] == "none" and body["predicted_aqi"] == 80.0  # 84 + base 1 - 10 + 5 - 2 + 0.5 + 1.5
    assert body["warning"]["message_en"].startswith("No warning") and "can be wrong" in body["warning"]["message_en"]
    assert "safe" not in r.text.lower()


@needs_db
def test_an_old_forecast_is_never_shown_as_current(db):
    owner, api_url = db
    add_prediction(owner, "Delhi", "2026-12-21", today=340)  # target 2026-12-22: older than today (2026-12-23)
    for clock, status in [("2026-12-23 10:00", "not_yet"), ("2026-12-23 19:00", "not_yet"),
                          ("2026-12-23 22:00", "missing")]:
        body = client(api_url, clock=clock).get("/api/v1/forecast?city=Delhi").json()
        assert body["showing"] == "none" and body["available"] is False and body["stale"] is True
        assert body["status"] == status and body["today"] == "2026-12-23" and body["tomorrow"] == "2026-12-24"
        assert body["last_available_target_date"] == "2026-12-22"
        assert body["predicted_aqi"] is None and body["warning"] is None and body["explanation"] is None
        assert body["target_date"] is None and body["aqi_today"] is None
        assert "2026-12-24" in body["message_en"] and "latest saved forecast is for 2026-12-22" in body["message_en"]
        assert "older than today" in body["message_en"]


@needs_db
def test_late_forecast_is_shown_but_marked_late(db):
    owner, api_url = db
    add_prediction(owner, "Patna", "2026-12-23", today=222, saved_at="21:30")
    body = client(api_url, clock="2026-12-23 22:00").get("/api/v1/forecast?city=Patna").json()
    assert body["available"] is True and body["is_live"] is False and "late" in body["message_en"]


@needs_db
def test_no_data_at_all(db):
    _, api_url = db
    c = client(api_url)
    forecast = c.get("/api/v1/forecast?city=Mumbai").json()
    assert forecast["available"] is False and forecast["last_available_target_date"] is None
    assert "No forecast has been saved yet" in forecast["message_en"]
    overview = c.get("/api/v1/overview").json()
    assert (overview["showing_tomorrow"], overview["showing_today"], overview["showing_none"]) == (0, 0, 10)
    assert all(i["showing"] == "none" and i["available"] is False and i["predicted_aqi"] is None
               for i in overview["cities"])
    history = c.get("/api/v1/history?city=Mumbai&days=7").json()
    assert history["live"] == [] and len(history["test_2026"]) == 7
    performance = c.get("/api/v1/performance").json()
    assert performance["live"]["days"] == 0 and performance["live"]["avg_city_model_mae"] is None
    assert "too few to judge" in performance["live"]["note"]
    health = c.get("/api/v1/health").json()
    assert health["database"] == "ok" and health["last_successful_job"] is None


@needs_db
def test_overview_is_worst_first_and_skips_old_forecasts(db):
    owner, api_url = db
    add_prediction(owner, "Delhi", "2026-12-23", today=340)
    add_prediction(owner, "Hyderabad", "2026-12-23", today=84)
    add_prediction(owner, "Patna", "2026-12-23", today=222)
    add_prediction(owner, "Lucknow", "2026-12-21", today=300)  # target 2026-12-22, older than today: never shown
    body = client(api_url).get("/api/v1/overview").json()
    order = [i["city"] for i in body["cities"]]
    assert order[:3] == ["Delhi", "Patna", "Hyderabad"]
    assert (body["showing_tomorrow"], body["showing_today"], body["showing_none"]) == (3, 0, 7)
    lucknow = next(i for i in body["cities"] if i["city"] == "Lucknow")
    assert lucknow["showing"] == "none" and lucknow["available"] is False and lucknow["predicted_aqi"] is None
    assert lucknow["last_available_target_date"] == "2026-12-22"
    assert all(not i["available"] for i in body["cities"][3:])


@needs_db
def test_live_and_test_rows_are_kept_apart(db):
    owner, api_url = db
    # a live prediction for 2026-12-21, a date that is also in the 2026 test file
    live_value = add_prediction(owner, "Jaipur", "2026-12-20", today=150)
    add_actual(owner, "Jaipur", "2026-12-21", 170)
    add_prediction(owner, "Jaipur", "2026-12-22", today=160, saved_at="21:10")  # late: not part of the live record
    body = client(api_url, clock="2026-12-23 19:30").get("/api/v1/history?city=Jaipur&days=5").json()
    assert body["live"] == [{"source": "live", "target_date": "2026-12-21", "predicted_aqi": round(live_value, 1),
                             "actual_aqi": 170, "persistence_aqi": 150}]
    test_rows = body["test_2026"]
    assert [r["target_date"] for r in test_rows] == [f"2026-12-{d}" for d in range(19, 24)]
    assert all(r["source"] == "test_2026" for r in test_rows)
    import csv
    with open(TEST_ROWS_FILE, newline="", encoding="utf-8") as f:
        file_row = next(r for r in csv.DictReader(f) if r["city"] == "Jaipur" and r["target_date"] == "2026-12-21")
    from_test = next(r for r in test_rows if r["target_date"] == "2026-12-21")
    assert from_test["actual_aqi"] == int(file_row["actual"]) and from_test["predicted_aqi"] == round(float(file_row["predicted"]), 1)
    assert from_test["predicted_aqi"] != body["live"][0]["predicted_aqi"]  # two different records for the same day
    # live accuracy uses only the live row; the test summary is the committed file, unchanged
    performance = client(api_url).get("/api/v1/performance").json()
    assert performance["live"]["days"] == 1 and performance["live"]["cities"] == 1
    assert performance["live"]["avg_city_model_mae"] == round(abs(live_value - 170), 2)
    assert performance["live"]["avg_city_persistence_mae"] == 20.0
    assert performance["live"]["per_city"] == [{"city": "Jaipur", "days": 1, "model_mae": round(abs(live_value - 170), 2),
                                                "persistence_mae": 20.0}]
    assert performance["test_2026"] == json.loads(TEST_SUMMARY_FILE.read_text(encoding="utf-8"))
    assert any("Hyderabad" in w for w in performance["test_2026"]["weaknesses"])


@needs_db
def test_responses_are_cached_briefly(db):
    owner, api_url = db
    c = client(api_url, cache_seconds=60)
    first = c.get("/api/v1/forecast?city=Kolkata")
    assert first.json()["available"] is False and first.headers["cache-control"] == "public, max-age=60"
    add_prediction(owner, "Kolkata", "2026-12-23", today=193)
    assert c.get("/api/v1/forecast?city=Kolkata").json()["available"] is False   # reused for up to 60 s
    assert client(api_url, cache_seconds=0).get("/api/v1/forecast?city=Kolkata").json()["available"] is True


@needs_db
def test_database_failure_is_not_cached(db):
    _, api_url = db

    class FlakyDatabase(LiveDatabase):
        calls = 0

        def predictions_for(self, target, version):
            FlakyDatabase.calls += 1
            if FlakyDatabase.calls == 1:
                raise DatabaseUnavailable("OperationalError")
            return super().predictions_for(target, version)
    app = create_app(Settings(database_url=api_url, cache_seconds=60, rate_limit_per_minute=0),
                     clock=lambda: at("2026-12-23 19:30"), database=FlakyDatabase(api_url))
    c = TestClient(app, raise_server_exceptions=False)
    assert c.get("/api/v1/overview").status_code == 503
    assert c.get("/api/v1/overview").status_code == 200


def test_saved_openapi_schema_for_the_website_is_up_to_date():
    sys.path.insert(0, str(ROOT / "scripts"))
    from export_openapi import OUT, current_schema
    assert OUT.exists(), "run scripts/export_openapi.py"
    assert json.loads(OUT.read_text(encoding="utf-8")) == current_schema(), "run scripts/export_openapi.py again"


# ---------------- daytime: today's forecast until tomorrow's exists ----------------
def day_of_forecasts(owner, bulletin: str, cities=CITIES, today=150):
    for i, city in enumerate(cities):
        add_prediction(owner, city, bulletin, today=today + 10 * i)


def get(api_url, clock, path):
    return client(api_url, clock=clock).get(path).json()


@needs_db
@pytest.mark.parametrize("clock", ["2026-12-24 00:05", "2026-12-24 13:00"])
def test_after_midnight_and_at_midday_todays_forecast_is_shown_and_labelled_as_today(db, clock):
    """At 00:05 and 13:00 on 24 December the forecast made on the 23rd evening is TODAY's, not tomorrow's."""
    owner, api_url = db
    predicted = add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    body = get(api_url, clock, "/api/v1/forecast?city=Jaipur")
    assert body["showing"] == "today" and body["available"] is True and body["stale"] is False
    assert body["status"] == "not_yet"                                   # tomorrow's is not made yet
    assert body["today"] == body["target_date"] == "2026-12-24" and body["tomorrow"] == "2026-12-25"
    assert body["bulletin_date"] == "2026-12-23" and body["aqi_today"] == 207   # the bulletin it was made from
    assert body["predicted_aqi"] == round(predicted, 1)
    assert body["message_en"].startswith("Today's forecast (2026-12-24), made yesterday evening from the CPCB "
                                         "bulletin of 2026-12-23.")
    assert "Tomorrow's forecast (2026-12-25) arrives after about 18:20 IST" in body["message_en"]
    assert "tomorrow's AQI" not in body["warning"]["message_en"] and "today's AQI" in body["warning"]["message_en"]
    e = body["explanation"]
    assert "pushes today's AQI up or down compared with 2026-12-23" in e["note"]
    assert e["todays_level"]["wording_en"] == "The AQI level on 2026-12-23 pushes AQI down by 23.6 compared with 2026-12-23"
    assert all("compared with 2026-12-23" in r["wording_en"] for r in e["top_reasons"])
    assert "compared with today" not in json.dumps(e)


@needs_db
def test_at_1825_tomorrows_forecast_replaces_todays(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207)              # today's (target 24th)
    tomorrows = add_prediction(owner, "Jaipur", "2026-12-24", today=190, saved_at="18:21")   # target 25th
    body = get(api_url, "2026-12-24 18:25", "/api/v1/forecast?city=Jaipur")
    assert body["showing"] == "tomorrow" and body["status"] == "ok" and body["target_date"] == "2026-12-25"
    assert body["bulletin_date"] == "2026-12-24" and body["aqi_today"] == 190
    assert body["predicted_aqi"] == round(tomorrows, 1) and body["message_en"] == "Forecast for tomorrow."
    assert "tomorrow's AQI" in body["warning"]["message_en"] and "compared with today" in body["explanation"]["note"]


@needs_db
def test_a_missed_day_shows_no_forecast_never_an_older_one(db):
    """The job of the 23rd did not run: on the 24th there is no forecast for today or tomorrow."""
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-22", today=180)              # target 23rd: yesterday's
    for clock, status in [("2026-12-24 00:05", "not_yet"), ("2026-12-24 13:00", "not_yet"),
                          ("2026-12-24 22:00", "missing")]:
        body = get(api_url, clock, "/api/v1/forecast?city=Jaipur")
        assert body["showing"] == "none" and body["available"] is False and body["status"] == status
        assert body["predicted_aqi"] is None and body["last_available_target_date"] == "2026-12-23"
        assert "There is no forecast for today (2026-12-24) either." in body["message_en"]
    overview = get(api_url, "2026-12-24 13:00", "/api/v1/overview")
    assert (overview["showing_tomorrow"], overview["showing_today"], overview["showing_none"]) == (0, 0, 10)


@needs_db
def test_after_21_a_missed_tomorrow_still_shows_todays_forecast(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207)
    body = get(api_url, "2026-12-24 22:00", "/api/v1/forecast?city=Jaipur")
    assert body["showing"] == "today" and body["status"] == "missing"
    assert "No forecast was saved for tomorrow (2026-12-25)." in body["message_en"]


@needs_db
def test_overview_in_the_daytime_lists_todays_forecasts_labelled_today(db):
    owner, api_url = db
    day_of_forecasts(owner, "2026-12-23")
    body = get(api_url, "2026-12-24 13:00", "/api/v1/overview")
    assert body["today"] == "2026-12-24" and body["tomorrow"] == "2026-12-25"
    assert (body["showing_tomorrow"], body["showing_today"], body["showing_none"]) == (0, 10, 0)
    assert all(i["showing"] == "today" and i["target_date"] == "2026-12-24" and i["bulletin_date"] == "2026-12-23"
               for i in body["cities"])
    aqis = [i["predicted_aqi"] for i in body["cities"]]
    assert aqis == sorted(aqis, reverse=True)                              # worst first


@needs_db
def test_one_city_missing_at_1825_keeps_its_todays_forecast_and_comes_after_the_others(db):
    """At 18:25 the job saved 9 cities; Lucknow was skipped. Lucknow shows TODAY's forecast, labelled today,
    after all of tomorrow's, and is never ranked against them."""
    owner, api_url = db
    day_of_forecasts(owner, "2026-12-23")                                  # today's, all 10
    nine = [c for c in CITIES if c != "Lucknow"]
    day_of_forecasts(owner, "2026-12-24", cities=nine, today=100)          # tomorrow's, 9 cities
    body = get(api_url, "2026-12-24 18:25", "/api/v1/overview")
    assert (body["showing_tomorrow"], body["showing_today"], body["showing_none"]) == (9, 1, 0)
    assert [i["showing"] for i in body["cities"]] == ["tomorrow"] * 9 + ["today"]
    lucknow = body["cities"][-1]
    assert lucknow["city"] == "Lucknow" and lucknow["target_date"] == "2026-12-24"
    assert lucknow["bulletin_date"] == "2026-12-23"
    assert all(i["target_date"] == "2026-12-25" and i["bulletin_date"] == "2026-12-24" for i in body["cities"][:9])
    forecast = get(api_url, "2026-12-24 18:25", "/api/v1/forecast?city=Lucknow")
    assert forecast["showing"] == "today" and forecast["status"] == "not_yet" and forecast["target_date"] == "2026-12-24"


# ---------------- ?day= for the assistant: today's and tomorrow's forecast, each only for its own day ----------------
@needs_db
def test_forecast_for_one_day_when_both_exist(db):
    owner, api_url = db
    add_prediction(owner, "Delhi", "2026-12-22", today=300)   # target 2026-12-23: today's forecast
    add_prediction(owner, "Delhi", "2026-12-23", today=340)   # target 2026-12-24: tomorrow's forecast
    api = client(api_url, clock="2026-12-23 19:30")
    current = api.get("/api/v1/forecast?city=Delhi").json()
    today = api.get("/api/v1/forecast?city=Delhi&day=today").json()
    tomorrow = api.get("/api/v1/forecast?city=Delhi&day=tomorrow").json()
    assert current["showing"] == "tomorrow" and current["target_date"] == "2026-12-24"   # the website's rule
    assert tomorrow == current
    assert today["showing"] == "today" and today["target_date"] == "2026-12-23" and today["bulletin_date"] == "2026-12-22"
    assert today["aqi_today"] == 300 and today["status"] == "ok"                     # status: tomorrow's is ready
    assert "made yesterday evening" in today["message_en"] and "Tomorrow's forecast (2026-12-24) is ready." in today["message_en"]
    assert "today's AQI is predicted" in today["warning"]["message_en"]
    assert api.get("/api/v1/forecast?city=Delhi&day=yesterday").status_code == 422


@needs_db
def test_one_day_only_never_shows_the_other_day(db):
    owner, api_url = db
    add_prediction(owner, "Delhi", "2026-12-22", today=300)   # only today's exists (target 2026-12-23)
    daytime = client(api_url, clock="2026-12-23 10:00")
    tomorrow = daytime.get("/api/v1/forecast?city=Delhi&day=tomorrow").json()
    assert tomorrow["showing"] == "none" and tomorrow["predicted_aqi"] is None and tomorrow["status"] == "not_yet"
    assert "It is made after about 18:20 IST" in tomorrow["message_en"]
    assert "There is no forecast for today" not in tomorrow["message_en"]            # today's was not looked at
    assert daytime.get("/api/v1/forecast?city=Delhi&day=today").json()["target_date"] == "2026-12-23"
    # evening, tomorrow's ready but no today's: day=today says so, and gives no number
    add_prediction(owner, "Mumbai", "2026-12-23", today=160)
    evening = client(api_url, clock="2026-12-23 19:30").get("/api/v1/forecast?city=Mumbai&day=today").json()
    assert evening["showing"] == "none" and evening["predicted_aqi"] is None and evening["status"] == "ok"
    assert evening["message_en"] == "There is no forecast for today (2026-12-23). Tomorrow's forecast (2026-12-24) is ready."


@needs_db
def test_the_assistant_tools_pick_the_day_asked_for_through_the_api(db):
    from kalkihawa.assistant.assistant import answer
    from kalkihawa.assistant.tools import Tools

    owner, api_url = db
    add_prediction(owner, "Delhi", "2026-12-22", today=300)   # today's forecast (2026-12-23)
    add_prediction(owner, "Delhi", "2026-12-23", today=340)   # tomorrow's forecast (2026-12-24)
    api = client(api_url, clock="2026-12-23 19:30")

    class ThroughApi:   # the tools read the real API (in a test client), as the assistant does inside the API
        def forecast(self, city, day=None):
            return api.get("/api/v1/forecast", params={"city": city, **({"day": day} if day else {})}).json()

    t = Tools(ThroughApi())
    today, tomorrow = t.get_forecast("Delhi", "today"), t.get_forecast("Delhi", "tomorrow")
    assert today["forecast_for"] == "today" and today["target_date"] == "2026-12-23" and today["measured_on"] == "2026-12-22"
    assert tomorrow["forecast_for"] == "tomorrow" and tomorrow["target_date"] == "2026-12-24"
    assert tomorrow["measured_aqi"] == 340 and tomorrow["measured_on"] == tomorrow["today"] == "2026-12-23"
    assert today["predicted_aqi"] != tomorrow["predicted_aqi"]
    asked_today = answer("What is the AQI in Delhi today?", t, None).text
    asked_tomorrow = answer("What is the AQI in Delhi tomorrow?", t, None).text
    assert f"Delhi, today (2026-12-23): predicted AQI {today['predicted_aqi']}" in asked_today
    assert f"Delhi, tomorrow (2026-12-24): predicted AQI {tomorrow['predicted_aqi']}" in asked_tomorrow
    assert str(tomorrow["predicted_aqi"]) not in asked_today and str(today["predicted_aqi"]) not in asked_tomorrow


@needs_db
def test_todays_measured_aqi_reaches_the_assistant_through_the_api(db):
    """Live bug of 2026-12-28: in the evening, a question about today must lead with today's MEASURED AQI."""
    from kalkihawa.assistant.assistant import answer
    from kalkihawa.assistant.tools import Tools

    owner, api_url = db
    add_prediction(owner, "Lucknow", "2026-12-22", today=162)   # today's old forecast (target 2026-12-23)
    add_prediction(owner, "Lucknow", "2026-12-23", today=227)   # tomorrow's forecast (target 2026-12-24)
    add_actual(owner, "Lucknow", "2026-12-22", 162)            # yesterday's bulletin
    morning = client(api_url, clock="2026-12-23 09:00").get("/api/v1/forecast?city=Lucknow").json()
    assert morning["measured_today"] is None                  # daytime: today's bulletin is not saved yet
    add_actual(owner, "Lucknow", "2026-12-23", 227)            # today's bulletin, saved by the evening job
    api = client(api_url, clock="2026-12-23 19:30")
    today = api.get("/api/v1/forecast?city=Lucknow&day=today").json()
    assert today["measured_today"] == {"date": "2026-12-23", "aqi": 227, "category": "Poor",
                                       "source": "CPCB daily AQI bulletin"}
    assert today["aqi_today"] == 162 and today["showing"] == "today"   # the forecast itself is unchanged

    class ThroughApi:
        def forecast(self, city, day=None):
            return api.get("/api/v1/forecast", params={"city": city, **({"day": day} if day else {})}).json()

    reply = answer("What is Lucknow's AQI today?", Tools(ThroughApi()), None).text
    assert reply.startswith("Lucknow, today (2026-12-23): measured AQI 227 (Poor), from today's CPCB bulletin.")
    assert "had been" in reply and "162" not in reply
