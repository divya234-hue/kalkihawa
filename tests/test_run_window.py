"""The job decides from the actual IST time, not from which schedule fired (GitHub once started the 20:30 IST
run at 01:49 IST the next day). Runs are tested through scripts/daily_job.py's main() with a chosen time,
the saved sample files (FakeSources) and the LOCAL Docker test database. Nothing calls the real websites."""
import importlib.util
import json

import pytest

from kalkihawa.config import ROOT
from kalkihawa.live_db import PostgresStore, RUN_LOCK_KEY, connect
from kalkihawa.live_job import run_window
from test_live_job import TEST_URL, FakeSources, at, count, db, needs_db, set_clock  # noqa: F401 (db is a fixture)

spec = importlib.util.spec_from_file_location("daily_job", ROOT / "scripts" / "daily_job.py")
daily_job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daily_job)


class KeepOpen:
    """The job connection, but main() closing it does not close it (so one test can run main() twice)."""

    def __init__(self, conn):
        self.conn = conn

    def __getattr__(self, name):
        return getattr(self.conn, name)

    def close(self):
        pass


def never_connect(url):
    raise AssertionError("a run outside the window must not even connect to the database")


def run_main(clock, *argv, conn=None, sources=None, monkeypatch=None, tmp_path=None):
    """main() at a chosen IST time. Returns (exit code, log lines, statuses written for GitHub)."""
    lines = []
    output = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("DATABASE_URL", "postgresql://not-used-here")  # connect_db below decides the connection
    code = daily_job.main(list(argv), now=at(clock), sources=sources or FakeSources(),
                          connect_db=(lambda url: KeepOpen(conn)) if conn is not None else never_connect,
                          printer=lines.append)
    statuses = [line.removeprefix("status=") for line in output.read_text(encoding="utf-8").split()] if output.exists() else []
    return code, lines, statuses


@pytest.mark.parametrize("clock, window", [
    ("2026-12-24 01:49", "outside"),   # the late GitHub run that started this fix
    ("2026-12-23 17:29", "outside"),
    ("2026-12-23 17:30", "normal"),
    ("2026-12-23 18:20", "normal"),    # first Cloudflare trigger
    ("2026-12-23 20:14", "normal"),
    ("2026-12-23 20:15", "final"),
    ("2026-12-23 20:20", "final"),     # last Cloudflare trigger
    ("2026-12-23 20:45", "final"),
    ("2026-12-23 23:30", "final"),
])
def test_run_window_uses_only_the_ist_clock_time(clock, window):
    assert run_window(at(clock)) == window


@pytest.mark.parametrize("clock", ["2026-12-24 01:49", "2026-12-23 17:29"])
def test_a_real_run_outside_the_window_writes_nothing_and_does_not_fail(clock, monkeypatch, tmp_path):
    sources = FakeSources()
    code, lines, statuses = run_main(clock, sources=sources, monkeypatch=monkeypatch, tmp_path=tmp_path)
    assert code == 0                                     # not a failure: no email
    event = json.loads(lines[0])
    assert event["event"] == "outside_run_window" and event["now_ist"] == at(clock).isoformat(timespec="minutes")
    assert "nothing was written" in event["note"]
    assert len(lines) == 1
    assert sources.bulletin_calls == [] and sources.forecast_calls == []   # nothing downloaded
    assert statuses == ["outside_run_window"]            # so the "all 10 saved" ping is not sent


def test_a_manual_dry_run_works_at_any_time(monkeypatch, tmp_path):
    code, lines, statuses = run_main("2026-12-23 01:49", "--dry-run", monkeypatch=monkeypatch, tmp_path=tmp_path)
    assert code == 0
    assert lines[-1] == "Dry run: nothing was written."
    assert sum('"event": "city_predicted"' in line for line in lines) == 10
    assert not any('"outside_run_window"' in line for line in lines)
    assert statuses == []                                # a dry run never reports "ok" (no ping)


def job_runs(owner):
    return owner.execute("SELECT final_run, status FROM job_runs ORDER BY started_at").fetchall()


@needs_db
def test_the_1820_run_saves_10_live_predictions_and_is_not_the_final_run(db, monkeypatch, tmp_path):
    owner, job_conn = db
    set_clock(owner, "2026-12-23 18:20")
    code, _, statuses = run_main("2026-12-23 18:20", conn=job_conn, monkeypatch=monkeypatch, tmp_path=tmp_path)
    assert code == 0 and statuses == ["ok"]
    assert count(owner, "predictions", "is_live") == 10
    assert job_runs(owner) == [(False, "ok")]


@needs_db
def test_the_2045_run_is_the_final_run_so_a_missing_city_fails_it(db, monkeypatch, tmp_path):
    owner, job_conn = db
    set_clock(owner, "2026-12-23 20:45")
    no_lucknow = FakeSources(texts={at("2026-12-23 00:00").date():
                                    lambda text: "\n".join(l for l in text.splitlines() if "Lucknow" not in l)})
    code, _, statuses = run_main("2026-12-23 20:45", conn=job_conn, sources=no_lucknow,
                                 monkeypatch=monkeypatch, tmp_path=tmp_path)
    assert code == 1                                     # failure: GitHub emails
    assert statuses == ["incomplete"]                    # no "all 10 saved" ping either
    assert job_runs(owner) == [(True, "incomplete")]
    assert count(owner, "predictions", "is_live") == 9


@needs_db
def test_a_complete_2045_run_is_final_and_ok(db, monkeypatch, tmp_path):
    owner, job_conn = db
    set_clock(owner, "2026-12-23 20:45")
    code, _, statuses = run_main("2026-12-23 20:45", conn=job_conn, monkeypatch=monkeypatch, tmp_path=tmp_path)
    assert code == 0 and statuses == ["ok"]
    assert job_runs(owner) == [(True, "ok")] and count(owner, "predictions", "is_live") == 10


@needs_db
def test_the_0149_run_never_touches_the_database(db, monkeypatch, tmp_path):
    owner, _ = db
    code, _, _ = run_main("2026-12-24 01:49", monkeypatch=monkeypatch, tmp_path=tmp_path)  # never_connect
    assert code == 0
    for table in ("predictions", "actuals", "skipped", "job_runs"):
        assert count(owner, table) == 0


@needs_db
def test_both_triggers_firing_together_save_each_city_once(db, monkeypatch, tmp_path):
    """The Cloudflare 20:20 trigger and a GitHub backup run start together. One holds the run lock; the other
    does nothing. Afterwards, running both again one after the other still leaves exactly 10 predictions."""
    owner, job_conn = db
    set_clock(owner, "2026-12-23 20:20")
    first_run = connect(TEST_URL)                     # the first run, working, holds the lock
    assert first_run.execute("SELECT pg_try_advisory_lock(%s)", [RUN_LOCK_KEY]).fetchone()[0]
    code, lines, statuses = run_main("2026-12-23 20:20", conn=job_conn, monkeypatch=monkeypatch, tmp_path=tmp_path)
    assert code == 0 and any('"run_skipped_overlap"' in line for line in lines)
    assert count(owner, "predictions") == 0
    first_run.close()                                  # the first run ends; its lock goes with its connection

    for clock in ("2026-12-23 20:20", "2026-12-23 20:21"):
        code, _, _ = run_main(clock, conn=job_conn, monkeypatch=monkeypatch, tmp_path=tmp_path)
        assert code == 0
    assert count(owner, "predictions") == 10           # insert-only, one per city and target date
    assert [status for _, status in job_runs(owner)] == ["ok", "ok"]
