import numpy as np
import pandas as pd
import pytest

from kalkihawa.evaluation import avg_city_mae, bootstrap_mae_gain, choose_cutoff, cross_fold_cutoffs


def test_choose_cutoff_by_hand():
    actual = [250, 230, 150, 120]
    predicted = [190, 175, 160, 100]   # model under-predicts the two real Alert days
    # cutoff 170: warns 190,175 -> TP 2, FP 0 -> F1 = 1.0 ; cutoffs 160..170 give F1 1.0 only up to 170
    # cutoff 155: also warns 160 (FP) -> F1 0.8. Ties among perfect cutoffs -> the highest (170).
    assert choose_cutoff(actual, predicted, grid=[150, 155, 160, 165, 170, 175, 180, 200]) == 170


def test_cutoff_is_never_chosen_from_the_fold_being_scored():
    df = pd.DataFrame({
        "fold": ["A", "A", "B", "B"],
        "actual": [250, 100, 250, 100],
        "pred": [150, 90, 185, 90],
    })
    chosen, warned = cross_fold_cutoffs(df, "pred")
    # Fold A's cutoff comes only from fold B (pred 185 for the real alert), and vice versa.
    assert chosen["A"] == choose_cutoff([250, 100], [185, 90])
    assert chosen["B"] == choose_cutoff([250, 100], [150, 90])
    df2 = df.copy()
    df2.loc[df2["fold"] == "A", "pred"] = [10, 10]  # changing fold A's predictions...
    chosen2, _ = cross_fold_cutoffs(df2, "pred")
    assert chosen2["A"] == chosen["A"]            # ...does not change fold A's own cutoff


def test_avg_city_mae_is_mean_of_city_maes():
    df = pd.DataFrame({"city": ["A", "A", "B"], "actual": [100, 100, 100], "p": [90, 110, 70]})
    assert avg_city_mae(df, "p") == pytest.approx((10 + 30) / 2)


def test_bootstrap_interval_contains_observed_and_has_right_sign():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2025-01-01", periods=140)
    df = pd.concat([pd.DataFrame({"city": c, "date": dates, "actual": rng.normal(150, 30, 140)}) for c in "AB"],
                   ignore_index=True)
    df["good"] = df["actual"] + rng.normal(0, 5, len(df))
    df["bad"] = df["actual"] + rng.normal(0, 20, len(df))
    observed, low, high = bootstrap_mae_gain(df, "good", "bad", reps=300)
    assert low < observed < high
    assert low > 0
