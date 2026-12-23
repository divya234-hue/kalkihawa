"""One city's data must never enter another city's rows."""
import json

import numpy as np
import pandas as pd
import pytest

from kalkihawa.config import load_cities
from kalkihawa.dataset import build_all_cities

START, END = "2024-03-02", "2024-03-04"


def hourly(offset):
    """Fake forecasts where temperature = offset + hour index, so each city is recognisable."""
    times = pd.date_range("2024-03-01 00:00", periods=24 * 5, freq="h")
    return pd.DataFrame({
        "time": times, "temperature_2m": offset + np.arange(len(times), dtype=float),
        "relative_humidity_2m": 50.0, "wind_speed_10m": 10.0, "wind_direction_10m": 90.0, "precipitation": 0.0,
    })


def aqi_rows(city, values):
    return pd.DataFrame({"city": city, "date": pd.date_range(START, periods=len(values)), "aqi": values})


def test_each_row_uses_only_its_own_city():
    aqi = pd.concat([aqi_rows("A", [100, 110, 120]), aqi_rows("B", [300, 310, 320])])
    table = build_all_cities(aqi, {"A": hourly(0), "B": hourly(1000)}, START, END)
    a = table[table["city"] == "A"]
    b = table[table["city"] == "B"]
    assert a["aqi"].tolist() == [100, 110, 120]
    assert b["aqi"].tolist() == [300, 310, 320]
    assert (a["temp_mean"] < 1000).all() and (b["temp_mean"] > 1000).all()


def test_changing_city_b_does_not_change_city_a():
    aqi = pd.concat([aqi_rows("A", [100, 110, 120]), aqi_rows("B", [300, 310, 320])])
    before = build_all_cities(aqi, {"A": hourly(0), "B": hourly(1000)}, START, END)

    changed_aqi = pd.concat([aqi_rows("A", [100, 110, 120]), aqi_rows("B", [1, 2, 3])])
    after = build_all_cities(changed_aqi, {"A": hourly(0), "B": hourly(5000)}, START, END)

    pd.testing.assert_frame_equal(
        before[before["city"] == "A"].reset_index(drop=True),
        after[after["city"] == "A"].reset_index(drop=True),
    )
    assert after[after["city"] == "B"]["aqi"].tolist() == [1, 2, 3]


def test_missing_day_in_one_city_is_not_filled_from_another():
    aqi = pd.concat([aqi_rows("A", [100, 110, 120]).drop(index=1), aqi_rows("B", [300, 310, 320])])
    table = build_all_cities(aqi, {"A": hourly(0), "B": hourly(1000)}, START, END)
    a_day2 = table[(table["city"] == "A") & (table["date"] == "2024-03-03")]
    assert len(a_day2) == 1
    assert a_day2["aqi"].isna().all()
    assert not a_day2["usable"].iloc[0]


def test_new_city_needs_only_config(tmp_path):
    entry = {"name": "Kota", "state": "Rajasthan", "latitude": 25.18, "longitude": 75.83,
             "csv_name": "Kota", "pdf_name": "Kota"}
    path = tmp_path / "cities.json"
    path.write_text(json.dumps({"cities": [entry]}))
    assert load_cities(path) == [entry]


def test_city_with_missing_field_is_rejected(tmp_path):
    path = tmp_path / "cities.json"
    path.write_text(json.dumps({"cities": [{"name": "Kota", "latitude": 25.18}]}))
    with pytest.raises(ValueError, match="missing"):
        load_cities(path)


def test_real_config_has_the_ten_cities():
    names = [c["name"] for c in load_cities()]
    assert names == ["Jaipur", "Delhi", "Mumbai", "Kolkata", "Chennai",
                     "Bengaluru", "Hyderabad", "Lucknow", "Patna", "Ahmedabad"]
