import math

import numpy as np
import pandas as pd
import pytest

from kalkihawa.weather_data import HOURS_PER_WINDOW, circular_mean_degrees, summarise_window, window_for_target


def make_hourly(start="2024-03-01 00:00", hours=72):
    """Synthetic hourly forecasts where temperature equals the hour index (easy to check)."""
    times = pd.date_range(start, periods=hours, freq="h")
    return pd.DataFrame({
        "time": times,
        "temperature_2m": np.arange(hours, dtype=float),
        "relative_humidity_2m": 50.0,
        "wind_speed_10m": 10.0,
        "wind_direction_10m": 90.0,
        "precipitation": 0.5,
    })


def test_window_is_previous_day_16h_to_target_noon():
    start, end = window_for_target("2024-03-02")
    assert start == pd.Timestamp("2024-03-01 16:00")
    assert end == pd.Timestamp("2024-03-02 12:00")
    assert HOURS_PER_WINDOW == 21


def test_summary_uses_only_window_hours():
    hourly = make_hourly()
    row = summarise_window(hourly, "2024-03-02")
    # hour index 16 (Mar 1 16:00) to 36 (Mar 2 12:00): mean = (16 + 36) / 2 = 26
    assert row["weather_hours"] == 21
    assert row["temp_mean"] == pytest.approx(26.0)
    assert row["precip_total"] == pytest.approx(21 * 0.5)
    assert row["wind_dir_mean"] == pytest.approx(90.0)


def test_hours_after_window_do_not_change_features():
    hourly = make_hourly()
    before = summarise_window(hourly, "2024-03-02")
    changed = hourly.copy()
    after_window = changed["time"] > pd.Timestamp("2024-03-02 12:00")
    changed.loc[after_window, ["temperature_2m", "precipitation"]] = 999.0
    after = summarise_window(changed, "2024-03-02")
    assert after == before


def test_incomplete_window_gives_nan_not_a_guess():
    hourly = make_hourly()
    hourly = hourly[hourly["time"] != pd.Timestamp("2024-03-02 03:00")]  # drop one hour inside window
    row = summarise_window(hourly, "2024-03-02")
    assert row["weather_hours"] == 20
    assert math.isnan(row["temp_mean"])
    assert math.isnan(row["precip_total"])


def test_circular_mean_wraps_around_north():
    north = circular_mean_degrees(pd.Series([350.0, 10.0]))
    distance_from_north = min(north, 360 - north)  # 0.0 and 359.999... both mean "north"
    assert distance_from_north == pytest.approx(0.0, abs=1e-6)
    assert circular_mean_degrees(pd.Series([80.0, 100.0])) == pytest.approx(90.0)
