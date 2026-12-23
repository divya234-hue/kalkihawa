"""Save the sample files the live-job tests use (tests/data/). Run once; the tests never touch the internet.

  .\\.venv\\Scripts\\python.exe scripts\\make_test_samples.py

- bulletin_YYYYMMDD.txt  text of the CPCB bulletins 2026-12-17 .. 2026-12-23 (read from the saved PDFs)
- bulletin_20261223.pdf  one real PDF, to test the PDF -> text step
- forecast_<city>_20261224.json  the raw Open-Meteo answer the live job gets for target 2026-12-24
  (fetched on 2026-12-23 evening, so it shows the 2 "latest forecast" hours at T 11:00 and 12:00)
"""
import json
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kalkihawa import http_client  # noqa: E402
from kalkihawa.config import OPEN_METEO_URL, city_slug, load_cities  # noqa: E402
from kalkihawa.cpcb_pdf import download_pdf, pdf_text  # noqa: E402
from kalkihawa.weather_data import live_forecast_params  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "tests" / "data"
OUT.mkdir(parents=True, exist_ok=True)
D = date(2026, 12, 23)
for offset in range(6, -1, -1):
    day = D - timedelta(days=offset)
    path = download_pdf(day)  # uses the saved PDF in data/raw/cpcb_pdfs/ when it is there
    (OUT / f"bulletin_{day:%Y%m%d}.txt").write_text(pdf_text(path), encoding="utf-8")
    print(f"saved bulletin_{day:%Y%m%d}.txt")
shutil.copy(download_pdf(D), OUT / f"bulletin_{D:%Y%m%d}.pdf")
print(f"saved bulletin_{D:%Y%m%d}.pdf")
T = D + timedelta(days=1)
for city in load_cities():
    data = http_client.get(OPEN_METEO_URL, params=live_forecast_params(city["latitude"], city["longitude"], T)).json()
    (OUT / f"forecast_{city_slug(city['name'])}_{T:%Y%m%d}.json").write_text(json.dumps(data), encoding="utf-8")
    print(f"saved forecast_{city_slug(city['name'])}_{T:%Y%m%d}.json")
