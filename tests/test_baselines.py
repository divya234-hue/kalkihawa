import math

import numpy as np
import pandas as pd
import pytest

from kalkihawa.baselines import all_city_baselines, city_baselines

VALUES = [100, 110, 120, 130, 140, 150, 160, 170, 180, 190]


def series(values, start="2025-01-01"):
    return pd.DataFrame({"date": pd.date_range(start, periods=len(values)), "aqi": values})


def row(out, day):
    return out[out["date"] == pd.Timestamp(day)].iloc[0]


def test_hand_example():
    out = city_baselines(series(VALUES))
    target = row(out, "2025-01-08")  # actual 170; today (Jan 7) = 160; Jan 1..7 = 100..160
    assert target["actual"] == 170
    assert target["persistence"] == 160
    assert target["mean7"] == pytest.approx(130.0)  # (100+110+...+160) / 7


def test_baselines_never_use_the_target_day():
    original = city_baselines(series(VALUES))
    for i in range(len(VALUES)):
        changed = list(VALUES)
        changed[i] = 9999  # change ONLY the target day's value
        out = city_baselines(series(changed))
        day = out["date"].iloc[i]
        before, after = row(original, day), row(out, day)
        assert after["actual"] == 9999
        for col in ["persistence", "mean7"]:
            assert (math.isnan(before[col]) and math.isnan(after[col])) or before[col] == after[col]


def test_missing_today_drops_both_baselines():
    df = series(VALUES).drop(index=6)  # remove Jan 7 = "today" for target Jan 8
    target = row(city_baselines(df), "2025-01-08")
    assert math.isnan(target["persistence"]) and math.isnan(target["mean7"])


def test_mean_skips_missing_days_but_needs_five_of_seven():
    df = series(VALUES).drop(index=[1, 2])  # Jan 2 and Jan 3 missing -> 5 of 7 present for target Jan 8
    target = row(city_baselines(df), "2025-01-08")
    assert target["mean7"] == pytest.approx(np.mean([100, 130, 140, 150, 160]))
    assert target["persistence"] == 160

    df = series(VALUES).drop(index=[1, 2, 3])  # only 4 of 7 -> no prediction for either baseline
    target = row(city_baselines(df), "2025-01-08")
    assert math.isnan(target["mean7"]) and math.isnan(target["persistence"])


def test_first_days_have_no_prediction():
    out = city_baselines(series(VALUES))
    assert out["persistence"].iloc[:5].isna().all()  # mean7 needs 5 earlier days, so both empty
    assert out["persistence"].iloc[5:].notna().all()


def test_cities_are_kept_apart():
    df = pd.concat([series([100] * 10).assign(city="A"), series([400] * 10).assign(city="B")])
    out = all_city_baselines(df)
    assert set(out.loc[out["city"] == "A", "mean7"].dropna()) == {100}
    assert set(out.loc[out["city"] == "B", "mean7"].dropna()) == {400}
