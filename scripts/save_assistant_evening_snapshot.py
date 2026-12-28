"""Save REAL evening data for the assistant's round-6 check: today's and tomorrow's forecasts plus today's
MEASURED AQI, for all 10 cities, from a running KalKiHawa API (read-only GET requests).

Why: the local database has only one day of forecasts, so "both days saved and today's bulletin saved" can only
come from the live record. The deployed API does not have the new measured_today field yet, so it is filled from
the same API's /history (its actual_aqi for today's date is today's CPCB bulletin, read from the actuals table).
Nothing is invented: every number in the file comes from the API's own replies.

Usage: python scripts/save_assistant_evening_snapshot.py https://kalkihawa-api.onrender.com
"""
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kalkihawa.categories import aqi_category  # noqa: E402
from kalkihawa.config import ROOT, load_cities  # noqa: E402

OUT = ROOT / "tests" / "data" / "assistant_forecasts_round6.json"
IST = timezone(timedelta(hours=5, minutes=30))


def get(base: str, path: str) -> dict:
    with urllib.request.urlopen(base.rstrip("/") + path, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def main(base: str) -> None:
    cities = {}
    for city in (c["name"] for c in load_cities()):
        today = get(base, f"/api/v1/forecast?city={city}&day=today")
        tomorrow = get(base, f"/api/v1/forecast?city={city}&day=tomorrow")
        history = get(base, f"/api/v1/history?city={city}&days=7")
        actual = [r["actual_aqi"] for r in history["live"] if r["target_date"] == today["today"]]
        measured = None
        if actual and actual[0] is not None:
            measured = {"date": today["today"], "aqi": actual[0], "category": aqi_category(actual[0]),
                        "source": "CPCB daily AQI bulletin"}
        for response in (today, tomorrow):
            response["measured_today"] = measured
        cities[city] = {"today": today, "tomorrow": tomorrow}
        print(city, "today", today.get("predicted_aqi"), today.get("category"), "| measured", measured and
              (measured["aqi"], measured["category"]), "| tomorrow", tomorrow.get("predicted_aqi"),
              tomorrow.get("category"))
    saved = {"_about": {
        "source": f"{base} (GET /forecast?day=today, ?day=tomorrow, /history), read-only",
        "saved_at_ist": datetime.now(IST).isoformat(timespec="minutes"),
        "measured_today": "filled from /history actual_aqi for today's date (the deployed API has no "
                          "measured_today field yet); category from kalkihawa.categories.aqi_category"},
        "cities": cities}
    OUT.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1])
