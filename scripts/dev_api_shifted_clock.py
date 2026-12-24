"""DEV ONLY: run the real API, on the real local database, with its clock moved forward.

Used for one thing: a screenshot of the website's "no forecast for tomorrow" (stale) state without inventing
data. Moving the clock forward makes the API's "tomorrow" a day that has no saved forecast yet, exactly as it
will look on a real day before the 18:00 IST job has run. Nothing is written: the API user can only read.

    .venv\\Scripts\\python.exe scripts\\dev_api_shifted_clock.py --hours 11 --port 8001
"""
import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kalkihawa.api.app import create_app  # noqa: E402
from kalkihawa.api.settings import Settings  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hours", type=float, required=True, help="how far to move the API's clock forward")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    shift = timedelta(hours=args.hours)
    print(f"DEV ONLY: API clock moved forward by {args.hours} h; real database, read-only user.", flush=True)
    app = create_app(Settings.from_env(), clock=lambda: datetime.now(timezone.utc) + shift)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, log_level="warning")


if __name__ == "__main__":
    main()
