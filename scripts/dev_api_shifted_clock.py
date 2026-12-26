"""DEV ONLY: run the real API, on the real local database, with its clock moved forward.

Used for one thing: a screenshot of the website's "no forecast for tomorrow" (stale) state without inventing
data. Moving the clock forward makes the API's "tomorrow" a day that has no saved forecast yet, exactly as it
will look on a real day before the 18:00 IST job has run. Nothing is written: the API user can only read.

    .venv\\Scripts\\python.exe scripts\\dev_api_shifted_clock.py --hours 11 --port 8001

It can also set the clock to a fixed IST time, for the daytime state ("today's forecast, made yesterday evening")
on a day the local database has forecasts for. The clock then runs on from that time:

    .venv\\Scripts\\python.exe scripts\\dev_api_shifted_clock.py --at 2026-12-24T13:00 --port 8001
"""
import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kalkihawa.api.app import create_app  # noqa: E402
from kalkihawa.api.settings import Settings  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    when = parser.add_mutually_exclusive_group(required=True)
    when.add_argument("--hours", type=float, help="how far to move the API's clock forward")
    when.add_argument("--at", help="start the API's clock at this IST time, for example 2026-12-24T13:00")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.at:
        start = datetime.fromisoformat(args.at).replace(tzinfo=IST)
        shift = start - datetime.now(timezone.utc)
        print(f"DEV ONLY: API clock starts at {start:%Y-%m-%d %H:%M} IST; real database, read-only user.", flush=True)
    else:
        shift = timedelta(hours=args.hours)
        print(f"DEV ONLY: API clock moved forward by {args.hours} h; real database, read-only user.", flush=True)
    app = create_app(Settings.from_env(), clock=lambda: datetime.now(timezone.utc) + shift)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
