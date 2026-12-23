"""Download Open-Meteo *forecast* weather (issued ~1 day ahead) and summarise it per target bulletin.

We use the Previous Runs API with the `_previous_day1` suffix: for every hour it returns the value
that the model predicted about 24 hours before that hour. That is a real forecast, not observed
weather, so it is safe to use as "tomorrow's weather" when training.
"""
import numpy as np
import pandas as pd
import requests

from kalkihawa.config import (
    OPEN_METEO_URL, TIMEZONE, USER_AGENT, WEATHER_DIR, WEATHER_LEAD, WEATHER_VARIABLES,
    WEATHER_WINDOW_END_HOUR, WEATHER_WINDOW_START_HOUR, city_slug,
)

HOURS_PER_WINDOW = (24 - WEATHER_WINDOW_START_HOUR) + WEATHER_WINDOW_END_HOUR + 1  # 8 + 13 = 21


def weather_file(city: dict):
    return WEATHER_DIR / f"{city_slug(city['name'])}_previous_day1_hourly.csv"


def fetch_hourly(latitude: float, longitude: float, start_date: str, end_date: str) -> pd.DataFrame:
    """Fetch hourly previous_day1 forecasts for one point between two dates (local IST times)."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "timezone": TIMEZONE,
        "hourly": ",".join(v + WEATHER_LEAD for v in WEATHER_VARIABLES),
        "start_date": start_date,
        "end_date": end_date,
    }
    response = requests.get(OPEN_METEO_URL, params=params, headers={"User-Agent": USER_AGENT}, timeout=120)
    response.raise_for_status()
    data = response.json()
    if "hourly" not in data:
        raise RuntimeError(f"Open-Meteo returned no hourly data: {data}")
    df = pd.DataFrame(data["hourly"])
    df["time"] = pd.to_datetime(df["time"])  # already local IST because of `timezone`
    df.columns = [c.replace(WEATHER_LEAD, "") for c in df.columns]  # nicer names
    return df


def download_weather(city: dict, start_date: str, end_date: str) -> pd.DataFrame:
    """Download one city in yearly chunks (keeps each request small) and save one CSV."""
    chunks = []
    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)
    while start <= end:
        chunk_end = min(pd.Timestamp(year=start.year, month=12, day=31), end)
        chunks.append(fetch_hourly(city["latitude"], city["longitude"],
                                   start.strftime("%Y-%m-%d"), chunk_end.strftime("%Y-%m-%d")))
        start = chunk_end + pd.Timedelta(days=1)
    df = pd.concat(chunks, ignore_index=True)
    path = weather_file(city)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


def window_for_target(target_date) -> tuple:
    """Forecast hours used for bulletin `target_date`: (target-1) 16:00 to target 12:00, inclusive."""
    target = pd.Timestamp(target_date).normalize()
    start = target - pd.Timedelta(days=1) + pd.Timedelta(hours=WEATHER_WINDOW_START_HOUR)
    end = target + pd.Timedelta(hours=WEATHER_WINDOW_END_HOUR)
    return start, end


def circular_mean_degrees(degrees: pd.Series) -> float:
    """Average of angles (so 350 and 10 average to 0, not 180)."""
    radians = np.deg2rad(degrees)
    angle = np.rad2deg(np.arctan2(np.sin(radians).mean(), np.cos(radians).mean()))
    return float(angle % 360)


def summarise_window(hourly: pd.DataFrame, target_date) -> dict:
    """One row of weather numbers for one target bulletin. Incomplete windows give NaN (no filling)."""
    start, end = window_for_target(target_date)
    rows = hourly[(hourly["time"] >= start) & (hourly["time"] <= end)].dropna()
    result = {"date": pd.Timestamp(target_date).normalize(), "weather_hours": len(rows)}
    complete = len(rows) == HOURS_PER_WINDOW
    result["temp_mean"] = rows["temperature_2m"].mean() if complete else np.nan
    result["humidity_mean"] = rows["relative_humidity_2m"].mean() if complete else np.nan
    result["wind_speed_mean"] = rows["wind_speed_10m"].mean() if complete else np.nan
    result["wind_dir_mean"] = circular_mean_degrees(rows["wind_direction_10m"]) if complete else np.nan
    result["precip_total"] = rows["precipitation"].sum() if complete else np.nan
    return result


def build_daily_weather(hourly: pd.DataFrame, target_dates) -> pd.DataFrame:
    """Summarise every target date. Rows with weather_hours < 21 have NaN features."""
    return pd.DataFrame([summarise_window(hourly, d) for d in target_dates])
