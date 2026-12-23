"""Error and warning metrics, written out by hand so each step can be explained."""
import math

import numpy as np


def mae(actual, predicted) -> float:
    actual, predicted = np.asarray(actual, float), np.asarray(predicted, float)
    return float(np.mean(np.abs(actual - predicted)))


def rmse(actual, predicted) -> float:
    actual, predicted = np.asarray(actual, float), np.asarray(predicted, float)
    return float(math.sqrt(np.mean((actual - predicted) ** 2)))


def warning_counts(actual, predicted, threshold: float, predicted_threshold: float = None) -> dict:
    """A real warning day is actual > threshold. We warn when predicted > predicted_threshold
    (the same number unless an adjusted cutoff is given).
    precision = TP / (TP + FP): of the warnings we gave, how many were right (None if we gave none).
    recall    = TP / (TP + FN): of the real warning days, how many we warned about (None if there were none)."""
    cutoff = threshold if predicted_threshold is None else predicted_threshold
    real = np.asarray(actual, float) > threshold
    warned = np.asarray(predicted, float) > cutoff
    tp = int(np.sum(real & warned))
    fp = int(np.sum(~real & warned))
    fn = int(np.sum(real & ~warned))
    return {
        "tp": tp, "fp": fp, "fn": fn,
        "actual_days": tp + fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
    }


def f1(counts: dict) -> float:
    """Harmonic mean of precision and recall: 2TP / (2TP + FP + FN). 0 if there is nothing to score."""
    denominator = 2 * counts["tp"] + counts["fp"] + counts["fn"]
    return 2 * counts["tp"] / denominator if denominator else 0.0


def new_warning_counts(today, actual, predicted, threshold: float, predicted_threshold: float = None) -> dict:
    """'New' warning days: today <= threshold but tomorrow > threshold. How many did we catch?"""
    cutoff = threshold if predicted_threshold is None else predicted_threshold
    today, actual, predicted = (np.asarray(x, float) for x in (today, actual, predicted))
    new = (today <= threshold) & (actual > threshold)
    return {"new_days": int(new.sum()), "caught": int((new & (predicted > cutoff)).sum())}
