"""Phase 1B: download raw AQI and weather files for every city in config/cities.json.

1. UrbanEmissions all-India CSV (one file for all cities)
2. Open-Meteo previous_day1 forecasts, one file per city
3. CPCB bulletin PDFs for every day after the CSV ends, up to today (one PDF holds all cities)

Run:  .\\.venv\\Scripts\\python.exe scripts\\download_data.py
"""
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from kalkihawa.aqi_data import download_aqi_csv, read_all_india_csv  # noqa: E402
from kalkihawa.config import AQI_RAW_FILE, PDF_DIR, WEATHER_START_DATE, load_cities  # noqa: E402
from kalkihawa.cpcb_pdf import NotAPdfError, download_pdf  # noqa: E402
from kalkihawa.weather_data import download_weather, weather_file  # noqa: E402

cities = load_cities()
today = date.today()

print("1) UrbanEmissions AQI CSV")
download_aqi_csv()
csv_end = read_all_india_csv()["date"].max().date()
print(f"   saved {AQI_RAW_FILE.name} ({AQI_RAW_FILE.stat().st_size:,} bytes), last date {csv_end}")

print(f"2) Open-Meteo previous_day1 forecasts {WEATHER_START_DATE} -> {today}")
for city in cities:
    hourly = download_weather(city, WEATHER_START_DATE, today.isoformat())
    print(f"   {city['name']:10s} {len(hourly):,} hourly rows -> {weather_file(city).name}")
    time.sleep(1)  # be polite to the free API

print(f"3) CPCB bulletin PDFs after the CSV ends: {pd.Timestamp(csv_end) + pd.Timedelta(days=1):%Y-%m-%d} -> {today}")
failed = []
for day in pd.date_range(pd.Timestamp(csv_end) + pd.Timedelta(days=1), today, freq="D"):
    try:
        download_pdf(day.date())
    except (NotAPdfError, OSError) as error:  # requests errors are OSError subclasses
        failed.append(day.date())
        print(f"   {day.date()} FAILED: {error}")
    time.sleep(0.5)
saved = len(list(PDF_DIR.glob("AQI_Bulletin_*.pdf")))
print(f"   PDFs in {PDF_DIR}: {saved}; failed dates this run: {len(failed)}")
