"""Print the monitoring report of the live record. READ-ONLY: it never writes, retrains or changes anything.

  .\\.venv\\Scripts\\python.exe scripts\\monitor.py            readable report
  .\\.venv\\Scripts\\python.exe scripts\\monitor.py --json     the same numbers as JSON (as /api/v1/monitoring)

It connects as the SELECT-only API user (API_DATABASE_URL in .env) and also opens the session read-only,
so even a wrong URL with a stronger user could not write. Exit code 0 even with warnings: a warning is for
a person to look at, not a reason to stop or change anything. Exit code 2 if the database cannot be reached.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kalkihawa.api.settings import MODEL_VERSION  # noqa: E402
from kalkihawa.config import load_cities  # noqa: E402
from kalkihawa.monitoring import monitoring_report, now_ist, read_rows  # noqa: E402


def build(url: str, today=None) -> dict:
    with psycopg.connect(url, connect_timeout=5, autocommit=True, row_factory=dict_row,
                         options="-c default_transaction_read_only=on", application_name="kalkihawa-monitor") as conn:
        rows = read_rows(conn, MODEL_VERSION)
    return monitoring_report(**rows, cities=[c["name"] for c in load_cities()], today=today or now_ist().date())


def show(value) -> str:
    return "-" if value is None else str(value)


def print_report(r: dict) -> None:
    print(f"KalKiHawa monitoring, model {MODEL_VERSION}, today {r['today']} (IST). Read-only.")
    for title, key in (("Live, all time", "live_all_time"), ("Live, last 30 days", "live_last_30_days")):
        a = r[key]
        print(f"{title}: {a['city_days']} city-days in {a['cities']} cities. Model MAE {show(a['model_mae'])}, "
              f"'tomorrow = today' MAE {show(a['persistence_mae'])}: {a['verdict']}")
    print("Per city (live, all time):")
    for c in r["per_city"]:
        print(f"  {c['city']:<10} {c['city_days']:>4} city-days  model {show(c['model_mae']):>6}  "
              f"persistence {show(c['persistence_mae']):>6}  {c['verdict']}")
    m = r["missed"]
    print(f"Missed city-days (no live prediction): {m['total']} in total, {m['last_30_days']} in the last 30 days")
    for x in m["recent"]:
        print(f"  {x['target_date']} {x['city']}: {x['reason']}")
    print(f"Late: {r['late']['job_runs_after_21']} job runs finished after 21:00 IST, "
          f"{r['late']['late_predictions']} late predictions (never counted as live)")
    w = r["weather_lead"]
    share = "-" if w["share_of_hours_not_day1"] is None else f"{w['share_of_hours_not_day1']:.1%}"
    print(f"Weather hours that were not 1-day-lead values: {share} of all window hours "
          f"(average {show(w['average_hours_not_day1'])} of 21 per prediction; normal is {w['normal_hours_not_day1']}); "
          f"{w['predictions_above_normal']} predictions above normal")
    print("Warnings:" if r["warnings"] else "Warnings: none")
    for text in r["warnings"]:
        print(f"  WARNING: {text}")
    print(r["note"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = parser.parse_args()
    load_dotenv()
    url = os.getenv("API_DATABASE_URL")
    if not url:
        print("API_DATABASE_URL is not set (see .env.example)", file=sys.stderr)
        return 2
    try:
        report = build(url)
    except psycopg.OperationalError as error:
        print(f"Database not reachable ({type(error).__name__}).", file=sys.stderr)  # never print the URL
        return 2
    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
