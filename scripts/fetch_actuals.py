"""Store actual AQI values from CPCB bulletins for a range of past days (fills gaps in the actuals table).

  .\\.venv\\Scripts\\python.exe scripts\\fetch_actuals.py --since 2026-12-17 [--until 2026-12-23] [--dry-run]

The daily job already stores today's bulletin (and any missing day of the last week) every run.
This is for catching up, for example after days the job did not run. Existing actuals are never changed;
a different value in a later bulletin is recorded in actual_conflicts.
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa.config import load_cities  # noqa: E402
from kalkihawa.live_db import DryRunStore, PostgresStore, connect  # noqa: E402
from kalkihawa.live_job import LiveSources, fetch_actuals, now_in_ist  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--since", required=True, help="first bulletin date YYYY-MM-DD")
parser.add_argument("--until", help="last bulletin date (default: today in IST)")
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args()

until = pd.Timestamp(args.until).date() if args.until else now_in_ist().date()
days = [d.date() for d in pd.date_range(args.since, until, freq="D")]
if args.dry_run:
    store, conn = DryRunStore(), None
else:
    conn = connect(os.environ["DATABASE_URL"])
    store = PostgresStore(conn)
read = fetch_actuals(days, LiveSources(), store, load_cities())
if conn is not None:
    conn.close()
print(f"Bulletins read for {sum(n > 0 for n in read.values())} of {len(days)} days; city values: {sum(read.values())}")
