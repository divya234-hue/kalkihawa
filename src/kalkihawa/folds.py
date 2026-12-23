"""Time-based folds. A row's `date` is its TARGET date: the bulletin day being predicted."""
import pandas as pd

from kalkihawa.config import TEST_START, TRAIN_START


class LockedTestSetError(RuntimeError):
    """Raised when code tries to score rows from the locked test period."""


def assert_not_test(dates) -> None:
    """Stop if any target date is in the locked test period."""
    dates = pd.to_datetime(pd.Series(dates))
    if (dates >= pd.Timestamp(TEST_START)).any():
        raise LockedTestSetError(f"Rows on or after {TEST_START} are the locked test set and cannot be scored yet")


def fold_masks(dates, fold: dict) -> tuple:
    """(train_mask, validation_mask) for one fold, by target date."""
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    train = (dates >= pd.Timestamp(TRAIN_START)) & (dates <= pd.Timestamp(fold["train_end"]))
    val = (dates >= pd.Timestamp(fold["val_start"])) & (dates <= pd.Timestamp(fold["val_end"]))
    return train.to_numpy(), val.to_numpy()
