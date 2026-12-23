import math

import pytest

from kalkihawa.metrics import mae, new_warning_counts, rmse, warning_counts


def test_mae_and_rmse_by_hand():
    actual = [250, 150, 210, 90]
    predicted = [220, 230, 180, 50]          # errors: 30, 80, 30, 40
    assert mae(actual, predicted) == pytest.approx(45.0)                         # 180 / 4
    assert rmse(actual, predicted) == pytest.approx(math.sqrt((900 + 6400 + 900 + 1600) / 4))


def test_precision_recall_by_hand():
    actual = [250, 150, 210, 90]     # real warning (>200): yes, no, yes, no
    predicted = [220, 230, 180, 50]  # warned:              yes, yes, no, no
    c = warning_counts(actual, predicted, 200)
    assert (c["tp"], c["fp"], c["fn"]) == (1, 1, 1)
    assert c["precision"] == pytest.approx(0.5)
    assert c["recall"] == pytest.approx(0.5)
    assert c["actual_days"] == 2


def test_exactly_threshold_is_not_a_warning():
    c = warning_counts([200], [200], 200)
    assert (c["tp"], c["fp"], c["fn"]) == (0, 0, 0)


def test_zero_warning_case():
    c = warning_counts([50, 120, 199], [60, 110, 150], 200)  # no real warnings, none given
    assert (c["tp"], c["fp"], c["fn"]) == (0, 0, 0)
    assert c["precision"] is None   # no warnings given -> undefined, not 0 or 1
    assert c["recall"] is None      # no real warning days -> undefined


def test_false_alarms_only():
    c = warning_counts([50, 120], [250, 90], 200)
    assert (c["tp"], c["fp"], c["fn"]) == (0, 1, 0)
    assert c["precision"] == 0.0
    assert c["recall"] is None


def test_missed_everything():
    c = warning_counts([250, 300], [150, 190], 200)
    assert c["precision"] is None
    assert c["recall"] == 0.0


def test_new_warning_days():
    today = [150, 210, 190, 120]
    actual = [210, 250, 180, 230]     # new: day 0 (150->210) and day 3 (120->230); day 1 was already high
    predicted = [205, 260, 100, 150]  # caught day 0 only
    assert new_warning_counts(today, actual, predicted, 200) == {"new_days": 2, "caught": 1}


def test_persistence_can_never_catch_a_new_warning():
    today = [150, 120]
    actual = [210, 230]
    assert new_warning_counts(today, actual, today, 200)["caught"] == 0


def test_adjusted_cutoff_changes_only_when_we_warn():
    actual = [250, 150, 210, 90]
    predicted = [190, 230, 180, 50]
    plain = warning_counts(actual, predicted, 200)
    adjusted = warning_counts(actual, predicted, 200, predicted_threshold=170)
    assert (plain["tp"], plain["fp"], plain["fn"]) == (0, 1, 2)
    assert (adjusted["tp"], adjusted["fp"], adjusted["fn"]) == (2, 1, 0)  # real alert days unchanged
    assert adjusted["actual_days"] == plain["actual_days"] == 2


def test_f1_by_hand():
    from kalkihawa.metrics import f1
    assert f1({"tp": 1, "fp": 1, "fn": 1}) == pytest.approx(0.5)  # 2 / (2 + 1 + 1)
    assert f1({"tp": 0, "fp": 0, "fn": 0}) == 0.0
