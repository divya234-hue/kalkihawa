"""The daily live job (Phase 4A).

  Dry run (prints what would be saved, writes nothing, needs no database), at any time of day:
      .\\.venv\\Scripts\\python.exe scripts\\daily_job.py --dry-run
      .\\.venv\\Scripts\\python.exe scripts\\daily_job.py --dry-run --date 2026-12-22   (a past day, dry run only)
  Real run (saves to the database in DATABASE_URL):
      .\\.venv\\Scripts\\python.exe scripts\\daily_job.py

The job decides from the actual IST time, never from which schedule started it (GitHub can start a run
hours late):
- before 17:30 IST a real run logs "outside_run_window", writes nothing, and exits 0 (not a failure);
- from 20:15 IST a run is the day's final run: a city still without a prediction then fails the job,
  so GitHub sends a failure email.
--date is refused without --dry-run: predictions are never backfilled.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa.config import TIMEZONE, load_cities  # noqa: E402
from kalkihawa.live_db import DryRunStore, PostgresStore, connect  # noqa: E402
from kalkihawa.live_job import RUN_WINDOW_OPENS, LiveSources, now_in_ist, run_job, run_window  # noqa: E402

MODEL_VERSION = "phase3b"


def report_status(status: str) -> None:
    """In GitHub Actions, pass the run's status to later steps (the "all 10 saved" ping uses it)."""
    output = os.getenv("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as f:
            f.write(f"status={status}\n")


def main(argv=None, now=None, sources=None, connect_db=connect, printer=print) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="print what would be saved; write nothing")
    parser.add_argument("--date", help="bulletin date YYYY-MM-DD, only with --dry-run")
    args = parser.parse_args(argv)

    if args.date and not args.dry_run:
        sys.exit("Refusing: --date is only allowed with --dry-run. Live predictions are made for today only.")

    now = now or now_in_ist()
    if args.date:  # dry run of a past day: pretend it is 18:30 IST on that day
        now = pd.Timestamp(f"{args.date} 18:30", tz=TIMEZONE).to_pydatetime()

    window = run_window(now)
    if window == "outside" and not args.dry_run:
        # e.g. a GitHub schedule that started hours late, after midnight: today's bulletin is not out yet.
        printer(json.dumps({"event": "outside_run_window", "now_ist": now.isoformat(timespec="minutes"),
                            "note": f"a real run before {RUN_WINDOW_OPENS:%H:%M} IST does nothing; "
                                    "nothing was written and this is not a failure"}))
        report_status("outside_run_window")
        return 0

    # loaded only for a run that will predict (they are large)
    from kalkihawa.final_model import load_model_version
    from kalkihawa.frozen import load_frozen
    frozen = load_frozen()
    models = load_model_version(MODEL_VERSION)  # refuses if any model file differs from its stored hash
    cutoff = frozen["warnings"]["alert_cutoff_model"]

    if args.dry_run:
        store, conn = DryRunStore(), None
    else:
        url = os.getenv("DATABASE_URL")
        if not url:
            sys.exit("DATABASE_URL is not set (.env locally, GitHub Secrets in Actions).")
        conn = connect_db(url)
        store = PostgresStore(conn)

    try:
        summary = run_job(now, sources or LiveSources(), store, load_cities(), models, cutoff,
                          final_run=(window == "final"), github_run_id=os.getenv("GITHUB_RUN_ID"), printer=printer)
    finally:
        if conn is not None:
            conn.close()
    if args.dry_run:
        printer("Dry run: nothing was written.")
    else:
        report_status(summary["status"])
    return summary["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
