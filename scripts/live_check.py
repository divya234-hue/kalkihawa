"""Live feasibility check: today's CPCB bulletin + tomorrow's forecast for all cities. Saves NOTHING.

  .\\.venv\\Scripts\\python.exe scripts\\live_check.py              (today in IST)
  .\\.venv\\Scripts\\python.exe scripts\\live_check.py --date 2026-12-22

D = bulletin date (today), T = D + 1 (the day we would predict).
1. Downloads D's bulletin PDF into memory, checks its date, reads every configured city.
2. Fetches `_previous_day1` hourly forecasts and summarises the window D 16:00 -> T 12:00 IST
   (the same 21 hours as training), plus the window for D, used by the "change" features.
3. Counts window hours whose `_previous_day1` values equal the latest forecast: those are probably
   not true 1-day-lead values yet.
Exit code 1 if the bulletin or any city's AQI or weather is missing or invalid.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa.config import CPCB_BULLETIN_URL, TIMEZONE, load_cities  # noqa: E402
from kalkihawa.cpcb_pdf import bulletin_url, fetch_pdf_bytes, pdf_text, read_bulletin_text  # noqa: E402
from kalkihawa.weather_data import HOURS_PER_WINDOW, fetch_live_forecast, summarise_window, window_for_target  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--date", default="", help="bulletin date YYYY-MM-DD (default: today in IST)")
args = parser.parse_args()

now = pd.Timestamp.now(tz=TIMEZONE)
day = pd.Timestamp(args.date).date() if args.date else now.date()
target = day + pd.Timedelta(days=1)
cities = load_cities()
failures = []

print(f"Run at {now:%Y-%m-%d %H:%M} IST. Bulletin date D = {day}, target date T = {target}.")
if not args.date and now.hour < 18:
    print("Note: before 18:00 IST, the bulletin may not be published yet.")

# ---------------- 1. CPCB bulletin ----------------
print(f"\n== CPCB bulletin: {bulletin_url(day, CPCB_BULLETIN_URL)}")
rows = {}
try:
    content = fetch_pdf_bytes(day)
    print(f"Downloaded {len(content) / 1024:.0f} KB into memory (not saved).")
    found, problems = read_bulletin_text(pdf_text(content), cities, day, f"bulletin {day}")
    rows = {r["city"]: r for r in found}
    for problem in problems:
        failures.append(problem)
except Exception as error:  # noqa: BLE001 - print any failure clearly, then continue to the weather part
    failures.append(f"bulletin: {type(error).__name__}: {error}")
    print(f"FAILED: {type(error).__name__}: {error}")

print(f"{'City':10s} {'AQI':>4s}  {'Category':13s} {'Prominent pollutant':26s} Stations")
for city in cities:
    r = rows.get(city["name"])
    if r is None:
        print(f"{city['name']:10s}  --   no value")
        continue
    ok = 0 <= r["aqi"] <= 500
    if not ok:
        failures.append(f"{city['name']}: AQI {r['aqi']} outside 0-500")
    print(f"{city['name']:10s} {r['aqi']:>4d}  {r['aqi_category']:13s} {r['prominent_pollutant'][:26]:26s} "
          f"{r['stations_participated']}/{r['stations_total']}{'' if ok else '  OUTSIDE 0-500'}")

# ---------------- 2. Forecast weather ----------------
start, end = window_for_target(target)
print(f"\n== Open-Meteo `_previous_day1` forecast, window {start:%Y-%m-%d %H:%M} -> {end:%Y-%m-%d %H:%M} IST")
print(f"{'City':10s} {'Hours':>5s} {'=latest':>7s} {'Temp °C':>7s} {'Hum %':>6s} {'Wind km/h':>9s} "
      f"{'Dir °':>6s} {'Rain mm':>7s}  Window for D (change features)")
for city in cities:
    try:
        hourly = fetch_live_forecast(city["latitude"], city["longitude"], target)
    except Exception as error:  # noqa: BLE001 - one failed city must not stop the others
        failures.append(f"{city['name']}: weather {type(error).__name__}: {error}")
        print(f"{city['name']:10s} FAILED: {type(error).__name__}: {error}")
        continue
    w = summarise_window(hourly, target)
    before = summarise_window(hourly, day)
    in_window = hourly[(hourly["time"] >= start) & (hourly["time"] <= end)]
    fallback = int(in_window["same_as_latest"].sum())
    if w["weather_hours"] != HOURS_PER_WINDOW:
        failures.append(f"{city['name']}: only {w['weather_hours']} of {HOURS_PER_WINDOW} forecast hours for T")
    if before["weather_hours"] != HOURS_PER_WINDOW:
        failures.append(f"{city['name']}: only {before['weather_hours']} of {HOURS_PER_WINDOW} forecast hours for D")
    late_hours = ", ".join(f"{t:%H:%M}" for t in in_window.loc[in_window["same_as_latest"], "time"])
    print(f"{city['name']:10s} {w['weather_hours']:>5d} {fallback:>7d} {w['temp_mean']:>7.1f} {w['humidity_mean']:>6.1f} "
          f"{w['wind_speed_mean']:>9.1f} {w['wind_dir_mean']:>6.0f} {w['precip_total']:>7.1f}  "
          f"{before['weather_hours']}/{HOURS_PER_WINDOW} hours"
          + (f"   (= latest at {late_hours})" if fallback else ""))

# ---------------- summary ----------------
print(f"\n== Summary: {len(rows)}/{len(cities)} cities with AQI; problems: {len(failures)}")
for failure in failures:
    print(f"  - {failure}")
print("Nothing was saved.")
sys.exit(1 if failures else 0)
