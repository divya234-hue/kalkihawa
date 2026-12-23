"""All fixed settings in one place, so every other file reads from here."""
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---- Paths ----
ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
CITIES_FILE = ROOT / "config" / "cities.json"

USER_AGENT = os.getenv("HTTP_USER_AGENT", "KalKiHawa-student-project/0.1")
TIMEZONE = "Asia/Kolkata"  # all cities are in India, so one time zone

# ---- Cities ----
REQUIRED_CITY_FIELDS = ["name", "state", "latitude", "longitude", "csv_name", "pdf_name"]


def load_cities(path=CITIES_FILE) -> list:
    """Read the list of cities from config/cities.json and check every field is present."""
    cities = json.loads(Path(path).read_text(encoding="utf-8"))["cities"]
    names = [c.get("name") for c in cities]
    if len(names) != len(set(names)):
        raise ValueError(f"Duplicate city names in {path}")
    for city in cities:
        missing = [f for f in REQUIRED_CITY_FIELDS if f not in city]
        if missing:
            raise ValueError(f"City {city.get('name')} in {path} is missing {missing}")
    return cities


def city_slug(name: str) -> str:
    """'Navi Mumbai' -> 'navi_mumbai', for file names."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


# ---- AQI source: UrbanEmissions copy of CPCB daily bulletins ----
AQI_CSV_URL = (
    "https://raw.githubusercontent.com/urbanemissionsinfo/AQI_bulletins/main/"
    "data/Processed/AllIndiaBulletinsMaster2026_openrefined.csv"
)
AQI_RAW_FILE = RAW_DIR / "AllIndiaBulletinsMaster2026_openrefined.csv"

# ---- Daily AQI from the CPCB bulletin PDF itself ----
# Configurable in .env. The new cpcb.gov.in site returned an HTML page for these paths (checked
# 2026-12-23); the old-website mirror serves the real PDF.
CPCB_BULLETIN_URL = os.getenv(
    "CPCB_BULLETIN_URL",
    "https://oldwebsite.cpcb.gov.in/upload/Downloads/AQI_Bulletin_{yyyymmdd}.pdf",
)
PDF_DIR = RAW_DIR / "cpcb_pdfs"

# ---- Timing ----
# Bulletin for day D = average of the 24 hours from 4 PM on D-1 to 4 PM on D (stated on every PDF).
# We predict once a day at 18:00 IST on day D, for bulletin D+1.
PREDICTION_HOUR_IST = 18

# Weather features for bulletin D+1 use forecast hours from D 16:00 to D+1 12:00 IST.
# Why stop at 12:00? A "_previous_day1" value for hour h comes from a model run started ~24 h
# before h, and model output takes ~4-6 h to publish. So at 18:00 on D, forecasts exist only for
# hours up to about D+1 12:00.
WEATHER_WINDOW_START_HOUR = 16   # on day D
WEATHER_WINDOW_END_HOUR = 12     # on day D+1 (inclusive)

# ---- Weather source: Open-Meteo Previous Runs API ----
OPEN_METEO_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
# boundary_layer_height is NOT here: it returned no data for Jaipur in any model (checked in Phase 1).
# "precipitation" is used instead of "rain": rain only starts 2024-12-06, precipitation starts 2024-01-19.
WEATHER_VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "wind_speed_10m",
    "wind_direction_10m",
    "precipitation",
]
WEATHER_LEAD = "_previous_day1"
WEATHER_DIR = RAW_DIR / "open_meteo"
WEATHER_START_DATE = "2024-01-01"  # ask from here; the report shows where real data begins

# ---- AQI categories (CPCB) ----
CATEGORIES = [
    (0, 50, "Good"),
    (51, 100, "Satisfactory"),
    (101, 200, "Moderate"),
    (201, 300, "Poor"),
    (301, 400, "Very Poor"),
    (401, 500, "Severe"),
]
ALERT_THRESHOLD = 200  # alert when predicted AQI > 200

# Two warning levels (Phase 2 decision). A warning is "on" when AQI is ABOVE the number.
WARNING_LEVELS = {"Caution": 100, "Alert": 200}
MIN_WARNING_DAYS = 20  # fewer actual warning days than this -> "too few to judge" per city

# ---- Time splits (same dates for every city). Rows are assigned by TARGET date (the day predicted). ----
TRAIN_START = "2024-01-20"   # first target date with complete forecast weather
TEST_START = "2026-01-01"    # LOCKED: nothing is scored on or after this date until Phase 3 is final
FOLDS = [  # expanding window: each fold trains on everything up to train_end
    {"name": "Fold 1", "train_end": "2024-12-31", "val_start": "2025-01-01", "val_end": "2025-03-31"},
    {"name": "Fold 2", "train_end": "2025-03-31", "val_start": "2025-04-01", "val_end": "2025-06-30"},
    {"name": "Fold 3", "train_end": "2025-06-30", "val_start": "2025-07-01", "val_end": "2025-09-30"},
    {"name": "Fold 4", "train_end": "2025-09-30", "val_start": "2025-10-01", "val_end": "2025-12-31"},
]
