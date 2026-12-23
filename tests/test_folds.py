import pandas as pd
import pytest

from kalkihawa.config import FOLDS, TEST_START
from kalkihawa.folds import LockedTestSetError, assert_not_test, fold_masks

DATES = pd.date_range("2024-01-20", "2026-12-23", freq="D")  # every target date we have


def test_validation_windows_never_overlap():
    masks = [fold_masks(DATES, f)[1] for f in FOLDS]
    for i in range(len(masks)):
        for j in range(i + 1, len(masks)):
            assert not (masks[i] & masks[j]).any(), f"{FOLDS[i]['name']} overlaps {FOLDS[j]['name']}"


@pytest.mark.parametrize("fold", FOLDS, ids=[f["name"] for f in FOLDS])
def test_training_targets_are_all_earlier_than_validation_targets(fold):
    train, val = fold_masks(DATES, fold)
    assert train.any() and val.any()
    assert not (train & val).any()
    assert DATES[train].max() < DATES[val].min()


def test_folds_expand_and_follow_each_other():
    for previous, current in zip(FOLDS, FOLDS[1:]):
        assert pd.Timestamp(current["train_end"]) > pd.Timestamp(previous["train_end"])
        # the next fold validates on the day right after the previous validation window
        assert pd.Timestamp(current["val_start"]) == pd.Timestamp(previous["val_end"]) + pd.Timedelta(days=1)
        # and trains on everything up to the start of its own validation window
        assert pd.Timestamp(current["train_end"]) + pd.Timedelta(days=1) == pd.Timestamp(current["val_start"])


def test_no_fold_touches_the_test_period():
    for fold in FOLDS:
        train, val = fold_masks(DATES, fold)
        assert DATES[train | val].max() < pd.Timestamp(TEST_START)


def test_guard_blocks_test_rows():
    assert_not_test(["2025-12-31"])  # fine
    with pytest.raises(LockedTestSetError):
        assert_not_test(["2025-12-31", "2026-01-01"])
