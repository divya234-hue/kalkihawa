"""The daily live job, tested with saved sample files (tests/data/) and the LOCAL Docker database.

Database tests need TEST_DATABASE_URL (a database whose name ends in _test; it is wiped).
Start it with:  docker compose up -d
"""
import json
import os
import secrets
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import psycopg
import pytest

from kalkihawa import live_db
from kalkihawa.config import ROOT, city_slug, load_cities
from kalkihawa.cpcb_pdf import pdf_text
from kalkihawa.final_model import load_model_version
from kalkihawa.live_db import DryRunStore, PostgresStore, apply_schema, connect, setup_job_role
from kalkihawa.live_job import run_job
from kalkihawa.weather_data import parse_live_forecast, window_for_target

DATA = Path(__file__).parent / "data"
IST = "Asia/Kolkata"
D, T = date(2026, 12, 23), date(2026, 12, 24)
CUTOFF = 190
CITIES = load_cities()


def at(clock: str) -> datetime:
    return pd.Timestamp(clock, tz=IST).to_pydatetime()


class FakeSources:
    """Saved files instead of the websites. `texts` / `forecasts` can change or break one day or city;
    `bulletin_error` / `forecast_error` make a whole download fail."""

    def __init__(self, texts=None, forecasts=None, bulletin_error=None, forecast_error=None):
        self.texts, self.forecast_changes = texts or {}, forecasts or {}
        self.bulletin_error, self.forecast_error = bulletin_error or {}, forecast_error
        self.bulletin_calls, self.forecast_calls = [], []

    def bulletin(self, day, total_seconds=None):
        self.bulletin_calls.append((day, total_seconds))
        if day in self.bulletin_error:
            raise self.bulletin_error[day]
        text = (DATA / f"bulletin_{day:%Y%m%d}.txt").read_text(encoding="utf-8")
        text = self.texts.get(day, lambda t: t)(text)
        return {"text": text, "sha256": f"sample-{day:%Y%m%d}", "url": f"tests/data/bulletin_{day:%Y%m%d}.txt"}

    def forecasts(self, cities, target, total_seconds=None):
        self.forecast_calls.append(([c["name"] for c in cities], total_seconds))
        if self.forecast_error:
            raise self.forecast_error
        result = {}
        for city in cities:
            path = DATA / f"forecast_{city_slug(city['name'])}_{target:%Y%m%d}.json"
            hourly = parse_live_forecast(json.loads(path.read_text(encoding="utf-8")))
            change = self.forecast_changes.get(city["name"], lambda h: h)
            result[city["name"]] = change if isinstance(change, Exception) else change(hourly)
        return result


@pytest.fixture(scope="module")
def models():
    return load_model_version("phase3b")


def job(store, models, clock="2026-12-23 18:20", sources=None, final_run=False):
    return run_job(at(clock), sources or FakeSources(), store, CITIES, models, CUTOFF, final_run=final_run,
                   printer=lambda line: None)


# ---------------- no database needed ----------------
def test_saved_pdf_gives_the_saved_text():
    assert pdf_text((DATA / "bulletin_20261223.pdf").read_bytes()) == (DATA / "bulletin_20261223.txt").read_text(encoding="utf-8")


def test_dry_run_prints_everything_and_never_connects(models, monkeypatch):
    def no_database(*args, **kwargs):
        raise AssertionError("dry run tried to connect to a database")
    monkeypatch.setattr(live_db.psycopg, "connect", no_database)
    printed = []
    store = DryRunStore(printer=printed.append)
    summary = run_job(at("2026-12-23 18:20"), FakeSources(), store, CITIES, models, CUTOFF, printer=lambda _: None)
    assert summary["status"] == "ok" and summary["counts"]["predicted"] == 10
    assert sum(line.startswith("[dry run] would insert into predictions") for line in printed) == 10
    assert sum(line.startswith("[dry run] would insert into actuals") for line in printed) == 70
    assert len(store.saved["job_runs"]) == 1


def test_prediction_content(models):
    store = DryRunStore(printer=lambda _: None)
    job(store, models)
    rows = {r["city"]: r for r in store.saved["predictions"]}
    jaipur = rows["Jaipur"]
    assert jaipur["aqi_today"] == jaipur["persistence_aqi"] == 207  # from the 2026-12-23 bulletin
    assert jaipur["target_date"] == T and jaipur["model_version"] == "phase3b"
    assert jaipur["predicted_aqi"] == pytest.approx(jaipur["aqi_today"] + jaipur["predicted_change"], abs=0.01)
    assert jaipur["shap_base"] + sum(jaipur["shap_values"].values()) == pytest.approx(jaipur["predicted_change"], abs=0.01)
    for r in rows.values():
        expected = "Alert" if r["predicted_aqi"] > CUTOFF else ("Caution" if r["predicted_aqi"] > 100 else "none")
        assert r["warning_level"] == expected
    # the count of non-1-day-lead hours is taken from the saved forecast itself
    start, end = window_for_target(T)
    hourly = FakeSources().forecasts(CITIES[:1], T)["Jaipur"]
    window = hourly[(hourly["time"] >= start) & (hourly["time"] <= end)]
    assert jaipur["weather_hours_not_day1"] == int(window["same_as_latest"].sum()) > 0


def test_date_without_dry_run_is_refused():
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "daily_job.py"), "--date", "2026-12-22"],
                            capture_output=True, text=True)
    assert result.returncode != 0 and "only allowed with --dry-run" in result.stderr


# ---------------- local Docker database ----------------
TEST_URL = os.getenv("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL not set (docker compose up -d)")
TEST_ROLE = "kalkihawa_job_test"


@pytest.fixture()
def db():
    """Fresh tables in the _test database. Returns (owner connection, job-user connection)."""
    assert TEST_URL.rsplit("/", 1)[-1].split("?")[0].endswith("_test"), "refusing to wipe a non-test database"
    owner = connect(TEST_URL)
    owner.execute("DROP SCHEMA public CASCADE")
    owner.execute("CREATE SCHEMA public")
    apply_schema(owner)
    password = secrets.token_urlsafe(16)
    setup_job_role(owner, password, role=TEST_ROLE)
    info = owner.info
    job_conn = psycopg.connect(host=info.host, port=info.port, dbname=info.dbname, user=TEST_ROLE,
                               password=password, autocommit=True)
    set_clock(owner, "2026-12-23 18:20")
    yield owner, job_conn
    job_conn.close()
    owner.close()


def set_clock(owner, clock: str):
    """Replace the database clock (only the owner can)."""
    owner.execute(f"CREATE OR REPLACE FUNCTION public.kalkihawa_now() RETURNS timestamptz LANGUAGE sql STABLE "
                  f"AS $$ SELECT timestamptz '{clock}+05:30' $$")


def count(conn, table, where="TRUE"):
    return conn.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchone()[0]


@needs_db
def test_running_twice_creates_no_duplicates(db, models):
    owner, job_conn = db
    first = job(PostgresStore(job_conn), models)
    assert first["status"] == "ok" and first["counts"]["predicted"] == 10
    assert count(owner, "predictions") == 10 and count(owner, "actuals") == 70
    sources = FakeSources()
    second = job(PostgresStore(job_conn), models, clock="2026-12-23 19:20", sources=sources)
    assert second["status"] == "ok" and second["counts"] == {"predicted": 0, "already": 10, "skipped": 0, "errors": 0}
    assert count(owner, "predictions") == 10 and count(owner, "actuals") == 70
    assert [day for day, _ in sources.bulletin_calls] == [D]  # the 6 older days came from the actuals table
    assert count(owner, "job_runs") == 2


@needs_db
def test_missing_city_gets_no_prediction(db, models):
    owner, job_conn = db
    no_lucknow = {D: lambda text: "\n".join(line for line in text.splitlines() if "Lucknow" not in line)}
    summary = job(PostgresStore(job_conn), models, sources=FakeSources(texts=no_lucknow))
    assert summary["status"] == "incomplete" and summary["exit_code"] == 0
    assert count(owner, "predictions") == 9 and count(owner, "predictions", "city = 'Lucknow'") == 0
    reason = owner.execute("SELECT reason FROM skipped WHERE city = 'Lucknow'").fetchone()[0]
    assert "Lucknow missing from bulletin for 2026-12-23" in reason


@needs_db
def test_missing_city_on_the_final_run_fails_the_job(db, models):
    _, job_conn = db
    no_lucknow = {D: lambda text: "\n".join(line for line in text.splitlines() if "Lucknow" not in line)}
    summary = job(PostgresStore(job_conn), models, sources=FakeSources(texts=no_lucknow), final_run=True)
    assert summary["exit_code"] == 1


@needs_db
def test_wrong_bulletin_date_means_no_predictions(db, models):
    owner, job_conn = db
    wrong = {D: lambda text: text.replace("Dec 23, 2026", "Dec 22, 2026")}
    summary = job(PostgresStore(job_conn), models, sources=FakeSources(texts=wrong))
    assert summary["counts"]["predicted"] == 0 and summary["counts"]["skipped"] == 10
    assert count(owner, "predictions") == 0
    assert count(owner, "actuals", "date = '2026-12-23'") == 0  # a wrong-date bulletin is not stored either
    reasons = [r[0] for r in owner.execute("SELECT reason FROM skipped").fetchall()]
    assert len(reasons) == 10 and all("the PDF says 2026-12-22" in r for r in reasons)


@needs_db
def test_missing_weather_hour_means_no_prediction(db, models):
    owner, job_conn = db

    def drop_one_hour(hourly):
        hourly = hourly.copy()
        hourly.loc[hourly["time"] == pd.Timestamp("2026-12-24 03:00"), "temperature_2m"] = float("nan")
        return hourly

    summary = job(PostgresStore(job_conn), models, sources=FakeSources(forecasts={"Delhi": drop_one_hour}))
    assert summary["counts"]["predicted"] == 9
    reason = owner.execute("SELECT reason FROM skipped WHERE city = 'Delhi'").fetchone()[0]
    assert reason.startswith("forecast incomplete: 20 of 21 hours for 2026-12-24")


@needs_db
def test_one_failing_city_does_not_stop_the_others(db, models):
    owner, job_conn = db

    bad_answer = RuntimeError("answer is for 0,0, not near Patna")  # one city's part of the answer is unusable
    summary = job(PostgresStore(job_conn), models, sources=FakeSources(forecasts={"Patna": bad_answer}))
    assert summary["counts"]["predicted"] == 9 and summary["status"] == "error" and summary["exit_code"] == 1
    assert count(owner, "predictions", "city = 'Patna'") == 0
    reason = owner.execute("SELECT reason FROM skipped WHERE city = 'Patna'").fetchone()[0]
    assert reason == "error: RuntimeError: answer is for 0,0, not near Patna"
    assert owner.execute("SELECT status FROM job_runs").fetchone()[0] == "error"


@needs_db
def test_on_time_run_is_live_and_counts_in_live_accuracy(db, models):
    owner, job_conn = db
    job(PostgresStore(job_conn), models, clock="2026-12-23 18:20")
    assert count(owner, "predictions", "is_live") == 10
    owner.execute("INSERT INTO actuals (city, date, aqi, category, source, pdf_sha256, run_id) "
                  "VALUES ('Jaipur', '2026-12-24', 180, 'Moderate', 'test', 'x', gen_random_uuid())")
    days, cities = owner.execute("SELECT days, cities FROM live_accuracy").fetchone()
    assert (days, cities) == (1, 1)


@needs_db
def test_late_run_is_saved_but_not_live(db, models):
    owner, job_conn = db
    set_clock(owner, "2026-12-23 21:30")
    summary = job(PostgresStore(job_conn), models, clock="2026-12-23 21:30")
    assert summary["counts"]["predicted"] == 10
    assert count(owner, "predictions", "NOT is_live") == 10
    owner.execute("INSERT INTO actuals (city, date, aqi, category, source, pdf_sha256, run_id) "
                  "VALUES ('Jaipur', '2026-12-24', 180, 'Moderate', 'test', 'x', gen_random_uuid())")
    assert owner.execute("SELECT count(*) FROM live_accuracy").fetchone()[0] == 0


@needs_db
def test_database_refuses_a_backfilled_prediction(db, models):
    owner, job_conn = db
    set_clock(owner, "2026-12-24 18:20")  # the database clock says it is already the next day
    summary = job(PostgresStore(job_conn), models, clock="2026-12-23 18:20")
    assert summary["counts"]["predicted"] == 0 and summary["status"] == "error"
    reason = owner.execute("SELECT reason FROM skipped LIMIT 1").fetchone()[0]
    assert "predictions are never backfilled" in reason


@needs_db
def test_update_delete_and_truncate_are_blocked(db, models):
    owner, job_conn = db
    job(PostgresStore(job_conn), models)
    # the job user has no UPDATE/DELETE rights at all
    for statement in ["UPDATE predictions SET predicted_aqi = 1", "DELETE FROM predictions",
                      "UPDATE actuals SET aqi = 1", "DELETE FROM actuals", "TRUNCATE predictions"]:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            job_conn.execute(statement)
    # even the owner is stopped by the triggers, on every table
    for table in live_db.TABLES:
        for statement in [f"UPDATE {table} SET created_at = now()", f"DELETE FROM {table}", f"TRUNCATE {table}"]:
            with pytest.raises(psycopg.errors.RaiseException, match="insert-only"):
                owner.execute(statement)
    assert count(owner, "predictions") == 10 and count(owner, "actuals") == 70


@needs_db
def test_job_user_cannot_set_times_or_change_the_clock(db):
    owner, job_conn = db
    job_conn.execute("INSERT INTO skipped (run_id, city, target_date, reason, created_at) "
                     "VALUES (gen_random_uuid(), 'Jaipur', '2026-12-24', 'test', '2000-01-01')")
    stored = owner.execute("SELECT created_at FROM skipped").fetchone()[0]
    assert stored == pd.Timestamp("2026-12-23 18:20", tz=IST)  # the database clock, not the given time
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        job_conn.execute("CREATE OR REPLACE FUNCTION public.kalkihawa_now() RETURNS timestamptz "
                         "LANGUAGE sql AS $$ SELECT now() - interval '1 day' $$")


@needs_db
def test_a_different_later_value_never_changes_a_stored_actual(db):
    owner, job_conn = db
    store = PostgresStore(job_conn)
    row = {"city": "Jaipur", "date": D, "aqi": 207, "aqi_category": "Poor", "prominent_pollutant": "PM2.5",
           "stations_participated": 7, "stations_total": 7, "pdf_sha256": "a", "run_id": "00000000-0000-0000-0000-000000000001"}
    assert store.insert_actual(row) == "inserted"
    assert store.insert_actual(row) == "same"
    assert store.insert_actual({**row, "aqi": 250, "pdf_sha256": "b"}) == "conflict"
    assert owner.execute("SELECT aqi FROM actuals").fetchone()[0] == 207
    assert owner.execute("SELECT stored_aqi, new_aqi FROM actual_conflicts").fetchone() == (207, 250)
