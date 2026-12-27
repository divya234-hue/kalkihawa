"""Save the real API answers the assistant's round-5 check uses: /forecast?day=today and ?day=tomorrow for all 10
cities, at three IST clock times, from the real local database (read-only API user). Nothing is invented: these
are exactly what the API returns at those times.

    .\\.venv\\Scripts\\python.exe scripts\\save_assistant_day_snapshots.py

The local database holds the forecasts for 2026-12-24 (made on the evening of 2026-12-23), so:
- 2026-12-24 09:00 and 00:30: daytime, today's forecast exists, tomorrow's (2026-12-25) is not ready yet;
- 2026-12-23 19:30: evening, tomorrow's forecast (2026-12-24) exists; the database has none for 2026-12-23.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fastapi.testclient import TestClient  # noqa: E402

from kalkihawa.api.app import create_app  # noqa: E402
from kalkihawa.api.settings import Settings  # noqa: E402
from kalkihawa.config import load_cities  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
CLOCKS = {"0900": "2026-12-24T09:00", "0030": "2026-12-24T00:30", "1930": "2026-12-23T19:30"}
OUT = ROOT / "tests" / "data" / "assistant_forecasts_round5.json"


def main() -> None:
    saved = {"about": "Real /api/v1/forecast answers (?day=today and ?day=tomorrow) from the local database at three "
                      "IST clock times; made by scripts/save_assistant_day_snapshots.py.", "clocks": CLOCKS}
    for key, at in CLOCKS.items():
        now = datetime.fromisoformat(at).replace(tzinfo=IST)
        client = TestClient(create_app(Settings.from_env(), clock=lambda now=now: now))
        saved[key] = {}
        for city in (c["name"] for c in load_cities()):
            days = {}
            for day in ("today", "tomorrow"):
                r = client.get("/api/v1/forecast", params={"city": city, "day": day})
                r.raise_for_status()
                days[day] = r.json()
            saved[key][city] = days
        sample = saved[key]["Delhi"]
        print(key, at, "| Delhi today:", sample["today"]["showing"], sample["today"].get("predicted_aqi"),
              "| tomorrow:", sample["tomorrow"]["showing"], sample["tomorrow"].get("predicted_aqi"),
              "| status:", sample["today"]["status"])
    OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
