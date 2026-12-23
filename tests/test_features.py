"""Features must only use information available at 18:00 IST on D = T - 1."""
import numpy as np
import pandas as pd
import pytest

from kalkihawa.features import (
    AQI_FEATURES, SEASON_FEATURES, WEATHER_FEATURES, build_feature_table, city_features, season_features,
)
from kalkihawa.folds import LockedTestSetError
from kalkihawa.models import build_pipeline, fit_predict, numeric_columns

FEATURES = AQI_FEATURES + WEATHER_FEATURES + SEASON_FEATURES
T = pd.Timestamp("2025-01-10")


def aqi(offset=0):
    dates = pd.date_range("2025-01-01", "2025-01-20")
    return pd.DataFrame({"date": dates, "aqi": offset + 100 + np.arange(len(dates)) * 3.0})


def hourly(offset=0.0):
    times = pd.date_range("2024-12-30 00:00", "2025-01-22 23:00", freq="h")
    rng = np.random.default_rng(0)
    return pd.DataFrame({
        "time": times,
        "temperature_2m": offset + rng.normal(20, 5, len(times)),
        "relative_humidity_2m": rng.uniform(20, 90, len(times)),
        "wind_speed_10m": rng.uniform(0, 20, len(times)),
        "wind_direction_10m": rng.uniform(0, 360, len(times)),
        "precipitation": rng.uniform(0, 1, len(times)),
    })


def features_at(aqi_df, hourly_df, day=T):
    return city_features("A", aqi_df, hourly_df, [day]).iloc[0][FEATURES]


def test_aqi_features_by_hand():
    row = city_features("A", aqi(), hourly(), [T]).iloc[0]
    # aqi on Jan k = 100 + 3*(k-1); D = Jan 9 -> 124
    assert row["aqi_today"] == 124
    assert row["aqi_lag1"] == 121 and row["aqi_lag2"] == 118 and row["aqi_lag6"] == 106
    assert row["aqi_mean7"] == pytest.approx(np.mean([106, 109, 112, 115, 118, 121, 124]))
    assert row["aqi_max7"] == 124
    assert row["aqi_change1"] == 3
    assert row["actual"] == 127  # Jan 10 is the target, kept apart from the features


def test_changing_aqi_on_or_after_target_day_changes_nothing():
    before = features_at(aqi(), hourly())
    changed = aqi()
    changed.loc[changed["date"] >= T, "aqi"] = 999.0  # T and every later day
    after = features_at(changed, hourly())
    pd.testing.assert_series_equal(before, after)


def test_changing_weather_outside_allowed_window_changes_nothing():
    # Allowed: forecast hours (T-2) 16:00 .. T 12:00 (window for T plus the previous window for the change)
    before = features_at(aqi(), hourly())
    changed = hourly()
    outside = (changed["time"] < T - pd.Timedelta(hours=32)) | (changed["time"] > T + pd.Timedelta(hours=12))
    changed.loc[outside, ["temperature_2m", "precipitation", "wind_speed_10m"]] = 999.0
    after = features_at(aqi(), changed)
    pd.testing.assert_series_equal(before, after)


def test_weather_inside_window_is_really_used():
    before = features_at(aqi(), hourly())
    changed = hourly()
    changed.loc[changed["time"] == T + pd.Timedelta(hours=12), "temperature_2m"] += 210  # last allowed hour
    after = features_at(aqi(), changed)
    assert after["temp_mean"] == pytest.approx(before["temp_mean"] + 10)  # 210 / 21 hours
    assert after["temp_change"] == pytest.approx(before["temp_change"] + 10)


def test_one_city_never_affects_another():
    dates = pd.date_range("2025-01-08", "2025-01-15")
    history = pd.concat([aqi().assign(city="A"), aqi(300).assign(city="B")])
    before = build_feature_table(history, {"A": hourly(), "B": hourly(50)}, dates)

    changed_history = pd.concat([aqi().assign(city="A"), aqi(-90).assign(city="B")])
    after = build_feature_table(changed_history, {"A": hourly(), "B": hourly(-40)}, dates)

    a_before = before[before["city"] == "A"].reset_index(drop=True)
    a_after = after[after["city"] == "A"].reset_index(drop=True)
    pd.testing.assert_frame_equal(a_before, a_after)
    assert (before.loc[before["city"] == "B", "aqi_today"] > 300).all()


def test_season_is_cyclical():
    s = season_features(pd.DatetimeIndex(["2025-12-31", "2026-01-01", "2025-07-01"]))
    dec31, jan1, jul1 = s.to_numpy()
    assert np.linalg.norm(dec31 - jan1) < 0.05
    assert np.linalg.norm(dec31 - jul1) > 1.9


def training_frame(start="2025-01-01", n=60):
    rng = np.random.default_rng(1)
    df = pd.DataFrame({c: rng.normal(100, 20, n) for c in numeric_columns(True)})
    df["date"] = pd.date_range(start, periods=n)
    df["city"] = ["A", "B"] * (n // 2)
    df["actual"] = df["aqi_today"] + 10
    return df


def test_scaling_is_learned_from_training_rows_only():
    train = training_frame()
    pipe = build_pipeline("ridge", {"alpha": 1.0}, numeric_columns(True), use_city=True)
    pipe.fit(train[numeric_columns(True) + ["city"]], train["actual"])
    scaler = pipe.named_steps["prep"].named_transformers_["numeric"].named_steps["scale"]
    assert scaler.mean_[0] == pytest.approx(train["aqi_today"].mean())


def test_change_target_adds_today_back():
    train, val = training_frame(), training_frame("2025-03-05", 10)
    config = {"model": "ridge", "target": "change", "scope": "shared", "weather": True}
    pred = fit_predict(train, val, config, {"alpha": 0.01})
    assert pred == pytest.approx(np.clip(val["aqi_today"] + 10, 0, 500), abs=0.5)


def test_models_refuse_test_rows():
    config = {"model": "ridge", "target": "direct", "scope": "shared", "weather": False}
    with pytest.raises(LockedTestSetError):
        fit_predict(training_frame(), training_frame("2026-01-01", 10), config, {"alpha": 1.0})
    with pytest.raises(LockedTestSetError):
        fit_predict(training_frame("2025-12-01", 60), training_frame("2025-11-01", 10), config, {"alpha": 1.0})


def test_test_rows_can_never_be_training_rows_even_with_the_flag():
    config = {"model": "ridge", "target": "direct", "scope": "shared", "weather": False}
    with pytest.raises(LockedTestSetError):
        fit_predict(training_frame("2025-12-01", 60), training_frame("2025-11-01", 10), config, {"alpha": 1.0},
                    allow_test_predictions=True)
    pred = fit_predict(training_frame(), training_frame("2026-01-01", 10), config, {"alpha": 1.0},
                       allow_test_predictions=True)
    assert len(pred) == 10


def test_row_order_does_not_change_xgboost_predictions():
    """XGBoost samples 80% of rows per tree, so without sorting inside fit_predict a different row
    order gives different predictions. The target here is noisy (unlike training_frame, where the
    change target is a constant 10 and every tree is the same), so the sampling really matters."""
    rng = np.random.default_rng(3)
    train, val = training_frame(n=300), training_frame("2025-11-01", 20)
    train["actual"] = train["aqi_today"] + 0.5 * train["temp_mean"] + rng.normal(0, 30, len(train))
    config = {"model": "xgboost", "target": "change", "scope": "shared", "weather": True}
    params = {"max_depth": 4, "learning_rate": 0.1, "n_estimators": 100}
    expected = fit_predict(train, val, config, params)
    for state in [1, 2, 3]:
        shuffled = train.sample(frac=1.0, random_state=state)
        assert fit_predict(shuffled, val, config, params) == pytest.approx(expected, abs=1e-9)
