"""Monitoring of the live record (read-only). Most tests use plain rows, no database. The last ones use the
local Docker test database (TEST_DATABASE_URL), through the API and through scripts/monitor.py."""
import json
import subprocess
import sys
from datetime import date, datetime, timedelta

import pytest

from kalkihawa.config import ROOT
from kalkihawa.monitoring import IST, TOO_FEW, monitoring_report, read_rows
from test_api import add_actual, add_job_run, add_prediction, client, db, needs_db  # noqa: F401  (db is a fixture)

TODAY = date(2026, 12, 24)
CITIES = ["Jaipur", "Delhi"]


def pred(city, target, predicted, today_aqi, live=True, hours=2):
    target = date.fromisoformat(target) if isinstance(target, str) else target
    return {"city": city, "bulletin_date": target - timedelta(days=1), "target_date": target,
            "predicted_aqi": predicted, "persistence_aqi": today_aqi, "weather_hours_not_day1": hours, "is_live": live}


def run(bulletin, finished="18:40", status="ok"):
    day = date.fromisoformat(bulletin) if isinstance(bulletin, str) else bulletin
    hour, minute = map(int, finished.split(":"))
    return {"bulletin_date": day, "finished_at": datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST),
            "status": status}


def report(predictions=(), actuals=(), skipped=(), job_runs=(), cities=CITIES, today=TODAY):
    return monitoring_report(list(predictions), list(actuals), list(skipped), list(job_runs), cities, today)


def days_back(n):
    """n target dates ending today (today's bulletin, published in the afternoon, gives today's actual)."""
    return [TODAY - timedelta(days=i) for i in range(n - 1, -1, -1)]


# ---------------- plain rows, no database ----------------
def test_nothing_saved_yet_is_too_few_to_judge_and_gives_no_warning():
    r = report()
    assert r["live_all_time"] == {"city_days": 0, "cities": 0, "model_mae": None, "persistence_mae": None,
                                  "verdict": TOO_FEW}
    assert all(c["verdict"] == TOO_FEW and c["city_days"] == 0 for c in r["per_city"])
    assert r["warnings"] == [] and r["missed"]["total"] == 0 and r["weather_lead"]["share_of_hours_not_day1"] is None


def test_29_city_days_is_too_few_and_30_is_judged():
    preds = [pred("Jaipur", d, 110, 100) for d in days_back(30)]   # model off by 10, persistence off by 0
    acts = [{"city": "Jaipur", "date": d, "aqi": 100} for d in days_back(30)]
    r29 = report(preds[:29], acts)
    assert r29["live_all_time"]["city_days"] == 29 and r29["live_all_time"]["verdict"] == TOO_FEW
    assert not any("worse" in w for w in r29["warnings"])          # no accuracy warning on too few days
    r30 = report(preds, acts)
    assert r30["live_all_time"]["verdict"] == "model worse"
    assert r30["live_all_time"]["model_mae"] == 10.0 and r30["live_all_time"]["persistence_mae"] == 0.0
    assert any(w.startswith("Last 30 days: model MAE 10.0 is worse") for w in r30["warnings"])
    assert any(w.startswith("Jaipur: model MAE 10.0") for w in r30["warnings"])


def test_average_is_over_cities_not_over_all_rows():
    # Jaipur: 1 day, error 30. Delhi: 3 days, error 10. Average of cities = 20 (pooled rows would give 15).
    preds = [pred("Jaipur", "2026-12-20", 130, 100)] + [pred("Delhi", d, 110, 100) for d in days_back(3)]
    acts = [{"city": "Jaipur", "date": date(2026, 12, 20), "aqi": 100}] + \
           [{"city": "Delhi", "date": d, "aqi": 100} for d in days_back(3)]
    assert report(preds, acts)["live_all_time"]["model_mae"] == 20.0


def test_late_predictions_never_count_as_live_and_show_as_missed():
    preds = [pred("Jaipur", "2026-12-23", 300, 100, live=False), pred("Delhi", "2026-12-23", 100, 100)]
    acts = [{"city": "Jaipur", "date": date(2026, 12, 23), "aqi": 100},
            {"city": "Delhi", "date": date(2026, 12, 23), "aqi": 100}]
    r = report(preds, acts, job_runs=[run("2026-12-22", "18:40"), run("2026-12-22", "21:10")])
    assert r["live_all_time"]["city_days"] == 1 and r["live_all_time"]["model_mae"] == 0.0  # the 300 is not counted
    assert r["late"] == {"job_runs_after_21": 1, "late_predictions": 1}
    assert r["missed"]["recent"] == [{"city": "Jaipur", "bulletin_date": date(2026, 12, 22),
                                      "target_date": date(2026, 12, 23),
                                      "reason": "only a late prediction (after 21:00 IST)"}]
    assert any("finished after 21:00 IST" in w for w in r["warnings"])


def test_missed_days_use_the_logged_reason_and_leave_out_today():
    skipped = [{"city": "Delhi", "target_date": date(2026, 12, 22), "reason": "weather download failed"}]
    preds = [pred("Jaipur", "2026-12-22", 100, 100)]
    runs = [run("2026-12-21"), run("2026-12-24", "18:20", "incomplete")]   # today's run may still be going
    r = report(preds, skipped=skipped, job_runs=runs)
    assert [(m["city"], m["reason"]) for m in r["missed"]["recent"]] == [("Delhi", "weather download failed")]
    assert r["missed"]["total"] == 1
    # a day the job never ran is not "missed": there is no job run to compare with
    assert all(m["bulletin_date"] == date(2026, 12, 21) for m in r["missed"]["recent"])


def test_a_city_with_no_reason_logged_says_so():
    r = report(job_runs=[run("2026-12-23")], cities=["Patna"])
    assert r["missed"]["recent"][0]["reason"] == "no prediction and no logged reason"


def test_last_30_days_leaves_out_older_target_dates():
    old = TODAY - timedelta(days=40)
    preds = [pred("Jaipur", old, 150, 100), pred("Jaipur", "2026-12-23", 100, 100)]
    acts = [{"city": "Jaipur", "date": old, "aqi": 100}, {"city": "Jaipur", "date": date(2026, 12, 23), "aqi": 100}]
    r = report(preds, acts)
    assert r["live_all_time"]["city_days"] == 2 and r["live_last_30_days"]["city_days"] == 1
    assert r["live_last_30_days"]["model_mae"] == 0.0


def test_weather_lead_share_and_warning_above_the_measured_normal():
    preds = [pred("Jaipur", "2026-12-22", 100, 100, hours=2), pred("Delhi", "2026-12-22", 100, 100, hours=5)]
    w = report(preds)["weather_lead"]
    assert w["share_of_hours_not_day1"] == round(7 / 42, 3) and w["average_hours_not_day1"] == 3.5
    assert w["normal_hours_not_day1"] == 2 and w["predictions_above_normal"] == 1
    assert any("more than 2 of 21 weather hours" in w for w in report(preds)["warnings"])
    assert report(preds[:1])["warnings"] == []                    # exactly the normal 2 hours: no warning


def test_the_report_does_not_change_its_input_rows():
    preds = [pred("Jaipur", "2026-12-23", 100, 100)]
    acts = [{"city": "Jaipur", "date": date(2026, 12, 23), "aqi": 90}]
    before = json.dumps([preds, acts], default=str)
    report(preds, acts, job_runs=[run("2026-12-22")])
    assert json.dumps([preds, acts], default=str) == before


def test_read_rows_only_selects():
    class Recorder:
        def __init__(self):
            self.queries = []

        def execute(self, query, params=()):
            self.queries.append(query)
            return self

        def fetchall(self):
            return []

    conn = Recorder()
    rows = read_rows(conn, "phase3b")
    assert set(rows) == {"predictions", "actuals", "skipped", "job_runs"}
    assert len(conn.queries) == 4 and all(q.lstrip().upper().startswith("SELECT") for q in conn.queries)


def test_monitoring_never_imports_the_model_or_the_downloaders():
    code = ("import sys; import kalkihawa.monitoring; "
            "bad = [m for m in ('xgboost', 'shap', 'pandas', 'requests', 'kalkihawa.live_job') if m in sys.modules]; "
            "print(bad)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT,
                         env={"PYTHONPATH": str(ROOT / "src"), "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")})
    assert out.returncode == 0 and out.stdout.strip() == "[]", out.stderr


# ---------------- local Docker test database ----------------
@needs_db
def test_monitoring_endpoint_on_real_rows(db):
    owner, api_url = db
    jaipur = add_prediction(owner, "Jaipur", "2026-12-22", today=207)
    add_prediction(owner, "Delhi", "2026-12-22", today=340, saved_at="21:15")      # late: not live
    add_job_run(owner, "2026-12-22", "2026-12-22 18:40", "ok")
    add_job_run(owner, "2026-12-22", "2026-12-22 21:20", "ok")
    add_actual(owner, "Jaipur", "2026-12-23", 200)
    add_actual(owner, "Delhi", "2026-12-23", 300)
    r = client(api_url, clock="2026-12-23 19:30").get("/api/v1/monitoring")
    assert r.status_code == 200
    body = r.json()
    assert body["model_version"] == "phase3b" and body["today"] == "2026-12-23"
    live = body["live_all_time"]
    assert live["city_days"] == 1 and live["verdict"] == TOO_FEW
    assert live["model_mae"] == round(abs(jaipur - 200), 2) and live["persistence_mae"] == 7.0
    assert body["late"] == {"job_runs_after_21": 1, "late_predictions": 1}
    missed = {m["city"]: m["reason"] for m in body["missed"]["recent"]}
    assert missed["Delhi"] == "only a late prediction (after 21:00 IST)" and "Jaipur" not in missed
    assert len(missed) == 9                         # the other 8 cities had no prediction at all, plus Delhi (late)
    assert body["weather_lead"]["predictions_above_normal"] == 2   # the helper saves 3 hours that are not 1-day lead
    assert "nothing is retrained" in body["note"]
    # the same numbers as /performance, which reads the database's live_accuracy view
    perf = client(api_url, clock="2026-12-23 19:30").get("/api/v1/performance").json()["live"]
    assert perf["days"] == live["city_days"] and perf["avg_city_model_mae"] == live["model_mae"]


def test_monitoring_endpoint_gives_503_when_the_database_is_down():
    r = client("postgresql://kalkihawa_api:x@127.0.0.1:1/kalkihawa").get("/api/v1/monitoring")
    assert r.status_code == 503 and "127.0.0.1" not in r.text


@needs_db
def test_monitor_script_reads_with_the_api_user_and_changes_nothing(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-22", today=207)
    add_job_run(owner, "2026-12-22", "2026-12-22 18:40", "ok")
    before = owner.execute("SELECT (SELECT count(*) FROM predictions), (SELECT count(*) FROM job_runs), "
                           "(SELECT count(*) FROM actuals), (SELECT count(*) FROM skipped)").fetchone()
    env = {**__import__("os").environ, "API_DATABASE_URL": api_url, "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "monitor.py")], capture_output=True, text=True,
                         env=env, cwd=ROOT)
    assert out.returncode == 0, out.stderr
    assert "too few to judge" in out.stdout and "Read-only" in out.stdout
    assert "kalkihawa_api" not in out.stdout                     # the connection string is never printed
    as_json = subprocess.run([sys.executable, str(ROOT / "scripts" / "monitor.py"), "--json"], capture_output=True,
                             text=True, env=env, cwd=ROOT)
    assert json.loads(as_json.stdout)["live_all_time"]["verdict"] == TOO_FEW
    after = owner.execute("SELECT (SELECT count(*) FROM predictions), (SELECT count(*) FROM job_runs), "
                          "(SELECT count(*) FROM actuals), (SELECT count(*) FROM skipped)").fetchone()
    assert after == before


def test_monitor_script_with_the_database_down_stops_cleanly_without_showing_the_url():
    env = {**__import__("os").environ, "API_DATABASE_URL": "postgresql://kalkihawa_api:hidden-pw@127.0.0.1:1/kalkihawa",
           "PYTHONIOENCODING": "utf-8"}
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "monitor.py")], capture_output=True, text=True,
                         env=env, cwd=ROOT)
    assert out.returncode == 2 and "Database not reachable" in out.stderr
    assert "hidden-pw" not in out.stderr + out.stdout
