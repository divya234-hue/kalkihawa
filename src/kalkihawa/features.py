"""Features for predicting bulletin T (tomorrow), using only what is known at 18:00 IST on D = T - 1.

AQI features use bulletins up to and including D (D's bulletin is out at ~16:00).
Weather features use the forecast window for T (D 16:00 -> T 12:00) and, for the "change" features,
the forecast window for D (D-1 16:00 -> D 12:00). Both are `_previous_day1` forecasts.
Everything is built one city at a time.
"""
import numpy as np
import pandas as pd

from kalkihawa.weather_data import build_daily_weather

AQI_FEATURES = ["aqi_today", "aqi_lag1", "aqi_lag2", "aqi_lag6", "aqi_mean7", "aqi_max7", "aqi_change1"]
WEATHER_FEATURES = [
    "temp_mean", "humidity_mean", "wind_speed_mean", "wind_dir_sin", "wind_dir_cos", "precip_total",
    "temp_change", "humidity_change", "wind_speed_change", "precip_change",
]
SEASON_FEATURES = ["doy_sin", "doy_cos"]
MIN_DAYS_FOR_7DAY = 5  # same rule as the 7-day-mean baseline


def aqi_features(aqi: pd.DataFrame, dates) -> pd.DataFrame:
    """aqi: one city's rows (date, aqi). Returns AQI features indexed by target date T.
    shift(k) on a daily series moves values k days later, so shift(1) at T is the value on D."""
    s = aqi.set_index("date")["aqi"].astype(float).sort_index()
    full_range = pd.date_range(min(s.index.min(), pd.Timestamp(min(dates))), max(dates), freq="D")
    s = s.reindex(full_range)  # gaps become NaN; nothing is filled
    out = pd.DataFrame(index=full_range)
    out["aqi_today"] = s.shift(1)   # D
    out["aqi_lag1"] = s.shift(2)    # D-1
    out["aqi_lag2"] = s.shift(3)    # D-2
    out["aqi_lag6"] = s.shift(7)    # D-6 (same weekday as T, one week earlier)
    out["aqi_mean7"] = s.rolling(7, min_periods=MIN_DAYS_FOR_7DAY).mean().shift(1)  # D-6..D
    out["aqi_max7"] = s.rolling(7, min_periods=MIN_DAYS_FOR_7DAY).max().shift(1)
    out["aqi_change1"] = out["aqi_today"] - out["aqi_lag1"]
    out["actual"] = s               # value on T: the TARGET, never a feature
    return out.loc[pd.DatetimeIndex(dates)]


def weather_features(hourly: pd.DataFrame, dates) -> pd.DataFrame:
    """Forecast-window summaries for T, and their change from the window for T-1."""
    dates = pd.DatetimeIndex(dates)
    previous = dates - pd.Timedelta(days=1)
    windows = build_daily_weather(hourly, dates.union(previous)).set_index("date")
    now, before = windows.loc[dates], windows.loc[previous]
    before.index = dates
    out = pd.DataFrame(index=dates)
    out["temp_mean"] = now["temp_mean"]
    out["humidity_mean"] = now["humidity_mean"]
    out["wind_speed_mean"] = now["wind_speed_mean"]
    out["wind_dir_sin"] = np.sin(np.deg2rad(now["wind_dir_mean"]))  # direction as a point on a circle
    out["wind_dir_cos"] = np.cos(np.deg2rad(now["wind_dir_mean"]))
    out["precip_total"] = now["precip_total"]
    for name in ["temp", "humidity", "wind_speed"]:
        out[f"{name}_change"] = now[f"{name}_mean"] - before[f"{name}_mean"]
    out["precip_change"] = now["precip_total"] - before["precip_total"]
    return out


def season_features(dates) -> pd.DataFrame:
    """Day of year of T as a point on a circle, so 31 Dec and 1 Jan are close together."""
    dates = pd.DatetimeIndex(dates)
    angle = 2 * np.pi * dates.day_of_year / 365.25
    return pd.DataFrame({"doy_sin": np.sin(angle), "doy_cos": np.cos(angle)}, index=dates)


def city_features(city: str, aqi: pd.DataFrame, hourly: pd.DataFrame, dates) -> pd.DataFrame:
    """All features for one city. `aqi` and `hourly` must be this city's data only."""
    dates = pd.DatetimeIndex(dates)
    table = pd.concat([aqi_features(aqi, dates), weather_features(hourly, dates), season_features(dates)], axis=1)
    table.index.name = "date"
    table = table.reset_index()
    table.insert(0, "city", city)
    return table


def build_feature_table(history: pd.DataFrame, hourly_by_city: dict, dates) -> pd.DataFrame:
    """Stack city tables. Each city sees only its own AQI rows and its own weather file."""
    parts = [
        city_features(city, history.loc[history["city"] == city, ["date", "aqi"]], hourly, dates)
        for city, hourly in hourly_by_city.items()
    ]
    return pd.concat(parts, ignore_index=True)
