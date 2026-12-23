"""Download Open-Meteo *forecast* weather (issued ~1 day ahead) and summarise it per target bulletin.

We use the Previous Runs API with the `_previous_day1` suffix: for every hour it returns the value
that the model predicted about 24 hours before that hour. That is a real forecast, not observed
weather, so it is safe to use as "tomorrow's weather" when training.
"""
import numpy as np
import pandas as pd
from kalkihawa import http_client
from kalkihawa.config import (
    OPEN_METEO_URL, TIMEZONE, WEATHER_DIR, WEATHER_LEAD, WEATHER_VARIABLES,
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
    data = http_client.get(OPEN_METEO_URL, params=params, timeout=120).json()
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


def live_forecast_params(latitude: float, longitude: float, target_date) -> dict:
    """Request for the live job: `_previous_day1` AND latest values, from the day before D to T."""
    target = pd.Timestamp(target_date).normalize()
    return {
        "latitude": latitude, "longitude": longitude, "timezone": TIMEZONE,
        "hourly": ",".join([v + WEATHER_LEAD for v in WEATHER_VARIABLES] + WEATHER_VARIABLES),
        "start_date": (target - pd.Timedelta(days=2)).strftime("%Y-%m-%d"),
        "end_date": target.strftime("%Y-%m-%d"),
    }


def parse_live_forecast(data: dict) -> pd.DataFrame:
    """Turn an Open-Meteo answer into hourly `_previous_day1` values.

    The Previous Runs API fills hours that have no 1-day-old run yet with the LATEST forecast.
    Column `same_as_latest` marks hours where every `_previous_day1` value equals the latest forecast:
    those hours are probably not true 1-day-lead values (see reports/phase4a_weather_lead.md)."""
    if "hourly" not in data:
        raise RuntimeError(f"Open-Meteo returned no hourly data: {data}")
    raw = pd.DataFrame(data["hourly"])
    day1 = raw[[v + WEATHER_LEAD for v in WEATHER_VARIABLES]].to_numpy(dtype=float)
    latest = raw[WEATHER_VARIABLES].to_numpy(dtype=float)
    df = pd.DataFrame({"time": pd.to_datetime(raw["time"])})
    for v in WEATHER_VARIABLES:
        df[v] = raw[v + WEATHER_LEAD].astype(float)
    df["same_as_latest"] = (day1 == latest).all(axis=1)
    return df


WEATHER_TOTAL_SECONDS = 60  # whole download for all cities, all retries included
MAX_GRID_DISTANCE_DEGREES = 0.25  # the answer's grid point must be next to the city we asked for


def fetch_live_forecasts(cities: list, target_date, total_seconds: float = WEATHER_TOTAL_SECONDS) -> dict:
    """ONE request for all cities (Open-Meteo accepts comma-separated coordinates and answers with a list
    in the same order). Returns {city name: hourly DataFrame, or the Exception for that city}.
    Each answer is checked to be next to its own city, so cities can never be mixed up."""
    params = live_forecast_params(0, 0, target_date)
    params["latitude"] = ",".join(str(c["latitude"]) for c in cities)
    params["longitude"] = ",".join(str(c["longitude"]) for c in cities)
    data = http_client.get(OPEN_METEO_URL, params=params, timeout=30, total_seconds=total_seconds).json()
    answers = data if isinstance(data, list) else [data]
    if len(answers) != len(cities):
        raise RuntimeError(f"Open-Meteo answered for {len(answers)} locations, asked for {len(cities)}")
    result = {}
    for city, answer in zip(cities, answers):
        try:
            distance = max(abs(answer["latitude"] - city["latitude"]), abs(answer["longitude"] - city["longitude"]))
            if distance > MAX_GRID_DISTANCE_DEGREES:
                raise RuntimeError(f"answer is for {answer['latitude']},{answer['longitude']}, "
                                   f"not near {city['name']} ({city['latitude']},{city['longitude']})")
            result[city["name"]] = parse_live_forecast(answer)
        except Exception as error:  # noqa: BLE001 - a bad answer for one city must not stop the others
            result[city["name"]] = error
    return result


def fetch_live_forecast(latitude: float, longitude: float, target_date) -> pd.DataFrame:
    """Fetch now: hourly `_previous_day1` forecasts from the day before D to T (= target_date)."""
    params = live_forecast_params(latitude, longitude, target_date)
    return parse_live_forecast(http_client.get(OPEN_METEO_URL, params=params, timeout=30,
                                               total_seconds=WEATHER_TOTAL_SECONDS).json())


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
