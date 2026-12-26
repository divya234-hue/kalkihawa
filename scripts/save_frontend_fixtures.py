"""DEV ONLY: save REAL API responses as the website's test fixtures (frontend/src/test/fixtures/).

The real API code runs on the real LOCAL database (API_DATABASE_URL, the read-only user), with its clock set to a
chosen IST time. Nothing is invented and nothing is written to the database. The clock decides which state the
saved answer shows, using the 10 predictions the local job saved on 2026-12-23 evening (target 2026-12-24):

    2026-12-23 19:30 IST  -> tomorrow's forecast            (forecast-*.json, overview.json)
    2026-12-24 13:00 IST  -> daytime: TODAY's forecast       (forecast-jaipur-daytime.json, overview-daytime.json)
    2026-12-25 10:00 IST  -> nothing current (missed day)   (forecast-jaipur-stale.json, overview-stale.json)

    .\\.venv\\Scripts\\python.exe scripts\\save_frontend_fixtures.py

It also saves the forecast of all 10 cities at 2026-12-23 19:30 IST to tests/data/assistant_forecasts_20261223.json,
for the assistant's real-LLM check (scripts/assistant_check_gemini.py).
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

OUT = ROOT / "frontend" / "src" / "test" / "fixtures"
ASSISTANT_OUT = ROOT / "tests" / "data" / "assistant_forecasts_20261223.json"
IST = timezone(timedelta(hours=5, minutes=30))
SAVES = {
    "2026-12-23 19:30": {"forecast-jaipur.json": "/forecast?city=Jaipur", "forecast-delhi.json": "/forecast?city=Delhi",
                         "forecast-hyderabad.json": "/forecast?city=Hyderabad", "overview.json": "/overview"},
    "2026-12-24 13:00": {"forecast-jaipur-daytime.json": "/forecast?city=Jaipur",
                         "forecast-delhi-daytime.json": "/forecast?city=Delhi",
                         "overview-daytime.json": "/overview"},
    "2026-12-25 10:00": {"forecast-jaipur-stale.json": "/forecast?city=Jaipur", "overview-stale.json": "/overview"},
}


def main() -> None:
    settings = Settings.from_env()
    settings = Settings(**{**settings.__dict__, "cache_seconds": 0, "rate_limit_per_minute": 0})
    for clock, files in SAVES.items():
        moment = datetime.fromisoformat(clock).replace(tzinfo=IST)
        api = TestClient(create_app(settings, clock=lambda m=moment: m.astimezone(timezone.utc)))
        for name, path in files.items():
            response = api.get(f"/api/v1{path}")
            response.raise_for_status()
            (OUT / name).write_text(json.dumps(response.json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            body = response.json()
            print(f"{clock} IST  {path:28s} -> {name:30s} showing={body.get('showing', '-')}"
                  + (f" counts={body['showing_tomorrow']}/{body['showing_today']}/{body['showing_none']}"
                     if "showing_today" in body else ""))
    # all 10 cities, for the assistant check
    moment = datetime.fromisoformat("2026-12-23 19:30").replace(tzinfo=IST)
    api = TestClient(create_app(settings, clock=lambda: moment.astimezone(timezone.utc)))
    cities = [c["name"] for c in api.get("/api/v1/cities").json()["cities"]]
    forecasts = {}
    for city in cities:
        response = api.get("/api/v1/forecast", params={"city": city})
        response.raise_for_status()
        forecasts[city] = response.json()
    ASSISTANT_OUT.write_text(json.dumps(forecasts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"2026-12-23 19:30 IST  /forecast for {len(forecasts)} cities -> {ASSISTANT_OUT.name}: "
          + ", ".join(f"{c} {f['predicted_aqi']:.1f}" for c, f in forecasts.items()))


if __name__ == "__main__":
    main()
