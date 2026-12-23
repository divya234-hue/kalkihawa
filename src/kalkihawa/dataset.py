"""Join daily AQI and forecast weather into one table per city.

Each city is built ONLY from its own AQI rows and its own weather file, then the city tables are
stacked. That is what keeps one city's numbers out of another city's rows.
"""
import pandas as pd

from kalkihawa.weather_data import HOURS_PER_WINDOW, build_daily_weather


def build_city_table(city_name: str, aqi: pd.DataFrame, hourly: pd.DataFrame, start, end) -> pd.DataFrame:
    """One row per target date between start and end for one city. Missing values stay missing."""
    own_aqi = aqi[aqi["city"] == city_name].drop(columns="city")
    dates = pd.date_range(start, end, freq="D")
    table = pd.DataFrame({"date": dates})
    table = table.merge(own_aqi, on="date", how="left")
    table = table.merge(build_daily_weather(hourly, dates), on="date", how="left")
    table.insert(0, "city", city_name)
    table["has_aqi"] = table["aqi"].notna()
    table["has_weather"] = table["weather_hours"] == HOURS_PER_WINDOW
    table["usable"] = table["has_aqi"] & table["has_weather"]
    return table


def build_all_cities(aqi: pd.DataFrame, hourly_by_city: dict, start, end) -> pd.DataFrame:
    """hourly_by_city maps city name -> that city's hourly forecast table."""
    tables = [build_city_table(name, aqi, hourly, start, end) for name, hourly in hourly_by_city.items()]
    return pd.concat(tables, ignore_index=True)
