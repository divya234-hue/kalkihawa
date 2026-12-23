"""Shared evaluation steps, used by the fold report, the freeze script and the final test script."""
import numpy as np
import pandas as pd

from kalkihawa.metrics import f1, mae, warning_counts

CUTOFF_GRID = list(range(120, 201, 5))  # candidate Alert cutoffs on predicted AQI
ALERT_LEVEL = 200                       # a real Alert day is actual AQI > 200


def choose_cutoff(actual, predicted, grid=CUTOFF_GRID, level=ALERT_LEVEL) -> int:
    """The cutoff with the highest F1 for 'predicted > cutoff' vs 'actual > level'. Ties -> higher cutoff."""
    scores = [(f1(warning_counts(actual, predicted, level, c)), c) for c in grid]
    best = max(score for score, _ in scores)
    return max(c for score, c in scores if score == best)


def cross_fold_cutoffs(df: pd.DataFrame, pred_col: str, fold_col: str = "fold") -> tuple:
    """For each fold, choose the cutoff on the OTHER folds only. Returns ({fold: cutoff}, warned flags)."""
    chosen, warned = {}, pd.Series(False, index=df.index)
    for fold in df[fold_col].unique():
        others = df[df[fold_col] != fold]
        chosen[fold] = choose_cutoff(others["actual"], others[pred_col])
        rows = df[fold_col] == fold
        warned[rows] = df.loc[rows, pred_col] > chosen[fold]
    return chosen, warned


def avg_city_mae(df: pd.DataFrame, col: str) -> float:
    """Simple average over cities of each city's MAE."""
    return float(np.mean([mae(g["actual"], g[col]) for _, g in df.groupby("city")]))


def city_mae(df: pd.DataFrame, col: str) -> dict:
    return {city: mae(g["actual"], g[col]) for city, g in df.groupby("city")}


def bootstrap_mae_gain(df: pd.DataFrame, model_col: str, ref_col: str, reps=2000, block_days=7, seed=42) -> tuple:
    """Improvement = avg-city MAE(ref) - avg-city MAE(model); > 0 means the model is better.
    Resamples blocks of `block_days` consecutive dates with replacement, keeping all cities of a date together.
    Returns (observed, lower 2.5%, upper 97.5%)."""
    cities = sorted(df["city"].unique())
    block = ((df["date"] - df["date"].min()).dt.days // block_days).to_numpy()
    city_idx = df["city"].map({c: i for i, c in enumerate(cities)}).to_numpy()
    n_blocks, n_cities = block.max() + 1, len(cities)

    def block_sums(values):
        sums = np.zeros((n_blocks, n_cities))
        np.add.at(sums, (block, city_idx), values)
        return sums

    err_model = block_sums(np.abs(df["actual"] - df[model_col]).to_numpy())
    err_ref = block_sums(np.abs(df["actual"] - df[ref_col]).to_numpy())
    counts = block_sums(np.ones(len(df)))
    rng = np.random.default_rng(seed)
    gains = []
    for _ in range(reps):
        weights = np.bincount(rng.integers(0, n_blocks, n_blocks), minlength=n_blocks)
        n = weights @ counts
        gains.append(np.mean((weights @ err_ref) / n) - np.mean((weights @ err_model) / n))
    observed = avg_city_mae(df, ref_col) - avg_city_mae(df, model_col)
    return observed, float(np.percentile(gains, 2.5)), float(np.percentile(gains, 97.5))
