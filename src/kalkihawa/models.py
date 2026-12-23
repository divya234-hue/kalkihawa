"""Ridge and XGBoost models, wrapped so all preprocessing is fitted on the training rows only.

A setup ("config") has four choices:
- model:  "ridge" or "xgboost"
- target: "direct" (predict tomorrow's AQI) or "change" (predict tomorrow - today, then add today back)
- scope:  "shared" (one model for all cities, with city one-hot) or "per_city" (one model per city)
- weather: True / False (include the forecast-weather features or not)
"""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from kalkihawa.features import AQI_FEATURES, SEASON_FEATURES, WEATHER_FEATURES
from kalkihawa.folds import assert_not_test

SEED = 42                       # single-seed default (Phase 3A)
ENSEMBLE_SEEDS = list(range(42, 52))  # final model = mean of 10 models (Phase 3B, for stability)

# At most 20 settings per model (Phase 3A rule).
RIDGE_GRID = [{"alpha": a} for a in [0.01, 0.1, 1, 10, 100, 1000]]
XGB_GRID = [
    {"max_depth": depth, "learning_rate": rate, "n_estimators": trees}
    for depth in [2, 3, 5] for rate in [0.03, 0.1] for trees in [150, 400]
]
XGB_FIXED = {"subsample": 0.8, "colsample_bytree": 0.8, "min_child_weight": 5, "reg_lambda": 1.0}


def numeric_columns(weather: bool) -> list:
    return AQI_FEATURES + SEASON_FEATURES + (WEATHER_FEATURES if weather else [])


def build_pipeline(model: str, params: dict, numeric: list, use_city: bool, seed: int = SEED) -> Pipeline:
    """Missing-value filling (median), scaling and city one-hot live INSIDE the pipeline,
    so `fit` learns them from training rows only."""
    numeric_steps = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    parts = [("numeric", numeric_steps, numeric)]
    if use_city:
        parts.append(("city", OneHotEncoder(handle_unknown="ignore"), ["city"]))
    if model == "ridge":
        estimator = Ridge(**params)
    elif model == "xgboost":
        estimator = XGBRegressor(**params, **XGB_FIXED, random_state=seed, n_jobs=8, tree_method="hist")
    else:
        raise ValueError(f"Unknown model {model}")
    return Pipeline([("prep", ColumnTransformer(parts)), ("model", estimator)])


def _fit_one(train: pd.DataFrame, predict_on: pd.DataFrame, config: dict, params: dict, use_city: bool,
             seed: int = SEED):
    numeric = numeric_columns(config["weather"])
    columns = numeric + (["city"] if use_city else [])
    y = train["actual"] - train["aqi_today"] if config["target"] == "change" else train["actual"]
    pipe = build_pipeline(config["model"], params, numeric, use_city, seed)
    pipe.fit(train[columns], y)
    pred = pipe.predict(predict_on[columns])
    if config["target"] == "change":
        pred = pred + predict_on["aqi_today"].to_numpy()
    return np.clip(pred, 0, 500)  # AQI scale is 0-500


def fit_predict(train: pd.DataFrame, predict_on: pd.DataFrame, config: dict, params: dict,
                allow_test_predictions: bool = False, seeds: list = None) -> np.ndarray:
    """Fit on `train`, return predicted AQI for each row of `predict_on` (same order).
    seeds=None trains one model with SEED. A list of seeds trains one model per seed and returns
    the mean of their predicted AQI (the final Phase 3B model uses ENSEMBLE_SEEDS).
    Training rows may NEVER come from the test period. Predicting on test rows needs an explicit
    allow_test_predictions=True, which only scripts/final_test.py passes."""
    if seeds is not None:
        return np.mean([fit_predict(train, predict_on, config, params, allow_test_predictions, [s])[0]
                        if False else _fit_seed(train, predict_on, config, params, allow_test_predictions, s)
                        for s in seeds], axis=0)
    return _fit_seed(train, predict_on, config, params, allow_test_predictions, SEED)


def _fit_seed(train, predict_on, config, params, allow_test_predictions, seed):
    assert_not_test(train["date"])
    if not allow_test_predictions:
        assert_not_test(predict_on["date"])
    # XGBoost samples rows (subsample=0.8), so with a fixed seed the result still depends on row order.
    # Sorting here makes the model the same however the caller ordered the rows.
    train = train.sort_values(["date", "city"], kind="stable").reset_index(drop=True)
    if config["scope"] == "shared":
        return _fit_one(train, predict_on, config, params, use_city=True, seed=seed)
    pred = np.full(len(predict_on), np.nan)
    for city in predict_on["city"].unique():
        rows = (predict_on["city"] == city).to_numpy()
        pred[rows] = _fit_one(train[train["city"] == city], predict_on[rows], config, params, use_city=False, seed=seed)
    return pred
