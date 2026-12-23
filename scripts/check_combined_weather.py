"""Phase 4A: is ONE Open-Meteo request for all 10 cities the same as 10 separate requests?

  .\\.venv\\Scripts\\python.exe scripts\\check_combined_weather.py

A. Tomorrow's live forecast: fetch_live_forecasts (one request) vs fetch_live_forecast (one per city).
B. The past 30 days of `_previous_day1`: one request for all cities vs the stored training files.
Both go through kalkihawa.http_client (time limit, retries). Writes reports/phase4a_combined_weather.md.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa import config, http_client  # noqa: E402
from kalkihawa.live_job import now_in_ist  # noqa: E402
from kalkihawa.weather_data import fetch_live_forecast, fetch_live_forecasts, weather_file, window_for_target  # noqa: E402

V = config.WEATHER_VARIABLES
cities = config.load_cities()
lines = []


def say(text=""):
    print(text)
    lines.append(text)


target = now_in_ist().date() + pd.Timedelta(days=1)
say("# Phase 4A: one request for all cities vs separate requests")
say(f"- Run at {now_in_ist():%Y-%m-%d %H:%M} IST.")
say()
started = time.monotonic()
combined = fetch_live_forecasts(cities, target)
say(f"## A. Live forecast for target {target}: 1 request ({time.monotonic() - started:.1f} s) vs 10 requests")
say("| City | Hours | Identical values | Window hours (of 21) = latest forecast |")
say("|---|---:|---|---:|")
for city in cities:
    separate = fetch_live_forecast(city["latitude"], city["longitude"], target)
    one = combined[city["name"]]
    same = one.shape == separate.shape and one.equals(separate)
    w0, w1 = window_for_target(target)
    in_window = one[(one["time"] >= w0) & (one["time"] <= w1)]
    say(f"| {city['name']} | {len(one)} | {'yes' if same else 'NO'} | {int(in_window['same_as_latest'].sum())} |")
say()

end = now_in_ist().date() - pd.Timedelta(days=1)
start = end - pd.Timedelta(days=29)
params = {"latitude": ",".join(str(c["latitude"]) for c in cities),
          "longitude": ",".join(str(c["longitude"]) for c in cities), "timezone": config.TIMEZONE,
          "hourly": ",".join(v + config.WEATHER_LEAD for v in V),
          "start_date": f"{start:%Y-%m-%d}", "end_date": f"{end:%Y-%m-%d}"}
answers = http_client.get(config.OPEN_METEO_URL, params=params, total_seconds=60).json()
say(f"## B. `_previous_day1` {start} → {end}: 1 request for all cities vs the stored training files")
say("| City | Hours compared | Identical |")
say("|---|---:|---:|")
for city, answer in zip(cities, answers):
    fresh = pd.DataFrame(answer["hourly"])
    fresh["time"] = pd.to_datetime(fresh["time"])
    fresh.columns = [c.replace(config.WEATHER_LEAD, "") for c in fresh.columns]
    stored = pd.read_csv(weather_file(city), parse_dates=["time"])
    both = stored.merge(fresh, on="time", suffixes=("_s", "_f"))
    same = np.isclose(both[[v + "_s" for v in V]].to_numpy(dtype=float), both[[v + "_f" for v in V]].to_numpy(dtype=float),
                      equal_nan=True).all(axis=1)
    say(f"| {city['name']} | {len(both)} | {int(same.sum())} |")

out = config.REPORTS_DIR / "phase4a_combined_weather.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nSaved reports/{out.name}")
