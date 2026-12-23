"""Download and clean daily city AQI from the UrbanEmissions copy of CPCB bulletins,
plus extra days read from CPCB bulletin PDFs after the CSV ends.

Each row is one CPCB bulletin for one city: the AQI for the 24 hours ending 4 PM on `date`.
We never fill missing days here; gaps stay as gaps and are reported.
"""
import pandas as pd
import requests

from kalkihawa.categories import aqi_category
from kalkihawa.config import AQI_CSV_URL, AQI_RAW_FILE, USER_AGENT

SOURCE_CSV = "urbanemissions_csv"
SOURCE_PDF = "cpcb_pdf"
COLUMNS = ["city", "date", "aqi", "aqi_category", "category_from_aqi", "prominent_pollutant",
           "no_stations", "source"]


def download_aqi_csv(url: str = AQI_CSV_URL, path=AQI_RAW_FILE) -> None:
    """Save the all-India bulletin CSV to data/raw/. Raises if the download fails."""
    path.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=120)
    response.raise_for_status()
    if not response.text.startswith("date,city"):
        raise RuntimeError(f"Unexpected CSV header from {url}: {response.text[:80]!r}")
    path.write_bytes(response.content)


def read_all_india_csv(path=AQI_RAW_FILE) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    return df


def city_rows(all_india: pd.DataFrame, city: dict) -> pd.DataFrame:
    """Rows for one city (CSV name matched exactly, ignoring case and spaces).
    The `city` column is replaced by our own config name."""
    match = all_india["city"].str.strip().str.lower() == city["csv_name"].strip().lower()
    out = all_india[match].copy()
    out["city"] = city["name"]
    out["source"] = SOURCE_CSV
    return out


def pdf_rows_to_frame(rows: list) -> pd.DataFrame:
    """Turn rows read from PDFs into the same shape as the CSV rows."""
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["city", "date", "aqi", "aqi_category", "prominent_pollutant",
                                     "no_stations", "source"])
    df["date"] = pd.to_datetime(df["date"])
    df["no_stations"] = df["stations_participated"]  # the CSV's no_stations is "stations participated"
    df["source"] = SOURCE_PDF
    return df[["city", "date", "aqi", "aqi_category", "prominent_pollutant", "no_stations", "source"]]


def find_duplicates(df: pd.DataFrame) -> dict:
    """Count exact duplicate rows and (city, date) pairs that have conflicting AQI values."""
    exact = int(df.duplicated().sum())
    per_day = df.drop_duplicates().groupby(["city", "date"])["aqi"].nunique()
    conflicting = per_day[per_day > 1].index.tolist()
    return {"exact_duplicate_rows": exact, "conflicting": conflicting}


def clean_aqi(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (city, date), sorted. Stops (raises) on conflicting duplicates or bad values."""
    dups = find_duplicates(df)
    if dups["conflicting"]:
        raise ValueError(f"(city, date) pairs with conflicting AQI values: {dups['conflicting']}")

    out = df.drop_duplicates().sort_values(["city", "date"]).reset_index(drop=True)

    bad = out[(out["aqi"] < 0) | (out["aqi"] > 500)]
    if not bad.empty:
        raise ValueError(f"AQI outside 0-500: {bad[['city', 'date', 'aqi']].to_dict('records')}")

    # Our own category from the number, to check against the bulletin's category text.
    out["category_from_aqi"] = out["aqi"].apply(aqi_category)
    return out[COLUMNS]


def combine_sources(csv_part: pd.DataFrame, pdf_part: pd.DataFrame) -> pd.DataFrame:
    """Use the CSV where it exists; add PDF rows only for dates after the CSV's last date."""
    csv_end = csv_part["date"].max()
    later = pdf_part[pdf_part["date"] > csv_end]
    return pd.concat([csv_part, later], ignore_index=True)


def missing_dates(dates: pd.Series, start, end) -> list:
    """List calendar days between start and end (inclusive) that are not in `dates`."""
    full = pd.date_range(start, end, freq="D")
    return sorted(set(full) - set(pd.to_datetime(dates)))
