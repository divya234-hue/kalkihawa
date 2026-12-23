"""The daily live job (Phase 4A).

  Dry run (prints what would be saved, writes nothing, needs no database):
      .\\.venv\\Scripts\\python.exe scripts\\daily_job.py --dry-run
      .\\.venv\\Scripts\\python.exe scripts\\daily_job.py --dry-run --date 2026-12-22   (a past day, dry run only)
  Real run (saves to the database in DATABASE_URL):
      .\\.venv\\Scripts\\python.exe scripts\\daily_job.py [--final-run]

--final-run marks the last scheduled run of the day: then a city still without a prediction makes the job fail,
so GitHub sends a failure email. --date is refused without --dry-run: predictions are never backfilled.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa.config import TIMEZONE, load_cities  # noqa: E402
from kalkihawa.final_model import load_model_version  # noqa: E402
from kalkihawa.frozen import load_frozen  # noqa: E402
from kalkihawa.live_db import DryRunStore, PostgresStore, connect  # noqa: E402
from kalkihawa.live_job import LiveSources, now_in_ist, run_job  # noqa: E402

MODEL_VERSION = "phase3b"

parser = argparse.ArgumentParser()
parser.add_argument("--dry-run", action="store_true", help="print what would be saved; write nothing")
parser.add_argument("--final-run", action="store_true", help="last run of the day: missing cities fail the job")
parser.add_argument("--date", help="bulletin date YYYY-MM-DD, only with --dry-run")
args = parser.parse_args()

if args.date and not args.dry_run:
    sys.exit("Refusing: --date is only allowed with --dry-run. Live predictions are made for today only.")

now = now_in_ist()
if args.date:  # dry run of a past day: pretend it is 18:30 IST on that day
    now = pd.Timestamp(f"{args.date} 18:30", tz=TIMEZONE).to_pydatetime()

frozen = load_frozen()
models = load_model_version(MODEL_VERSION)  # refuses if any model file differs from its stored hash
cutoff = frozen["warnings"]["alert_cutoff_model"]

if args.dry_run:
    store, conn = DryRunStore(), None
else:
    url = os.getenv("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set (.env locally, GitHub Secrets in Actions).")
    conn = connect(url)
    store = PostgresStore(conn)

try:
    summary = run_job(now, LiveSources(), store, load_cities(), models, cutoff,
                      final_run=args.final_run, github_run_id=os.getenv("GITHUB_RUN_ID"))
finally:
    if conn is not None:
        conn.close()
if args.dry_run:
    print("Dry run: nothing was written.")
sys.exit(summary["exit_code"])
