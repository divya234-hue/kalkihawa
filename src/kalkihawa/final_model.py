"""The final (frozen) model: train it, save it, load it back, and explain it with SHAP.

Saved files (folder models/phase3b/, git-ignored):
- seed_42.ubj ... seed_51.ubj  one XGBoost booster per seed, in XGBoost's own format (no pickle)
- metadata.json                feature order, the preprocessing numbers (median fill, scaling,
                               city list), settings, training dates, package versions

The model predicts the CHANGE from today. Predicted AQI = today's AQI + mean change of the 10 models
(clipped to 0..500, as in training). SHAP values are computed per model and then averaged, so
base value + sum of SHAP values = predicted change.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import xgboost as xgb

from kalkihawa import config as project_config
from kalkihawa.baselines import all_city_baselines
from kalkihawa.features import build_feature_table
from kalkihawa.folds import assert_not_test
from kalkihawa.frozen import sha256
from kalkihawa.models import build_pipeline, numeric_columns
from kalkihawa.weather_data import weather_file


def frozen_rows(frozen: dict) -> pd.DataFrame:
    """All rows from the first training date to the last test date, built with the same steps as
    scripts/final_test.py (Phase 2 row rule, then features). final_test.py is left unchanged
    because it is the committed, frozen test script."""
    start, end = frozen["training_target_dates"][0], frozen["test_target_dates"][1]
    overlap = pd.read_csv(project_config.PROCESSED_DIR / "all_cities.csv", parse_dates=["date"])
    history = pd.read_csv(project_config.PROCESSED_DIR / "aqi_all_cities_full_history.csv", parse_dates=["date"])
    history = history[history["date"] <= pd.Timestamp(end)][["city", "date", "aqi"]]
    base = all_city_baselines(history)
    rows = overlap[["city", "date", "usable"]].merge(base, on=["city", "date"], how="left")
    rows = rows[rows["usable"] & rows["persistence"].notna() & rows["mean7"].notna()
                & (rows["date"] >= pd.Timestamp(start)) & (rows["date"] <= pd.Timestamp(end))]
    hourly = {c["name"]: pd.read_csv(weather_file(c), parse_dates=["time"]) for c in frozen["cities"]}
    features = build_feature_table(history, hourly, pd.date_range(start, end, freq="D"))
    data = rows[["city", "date", "persistence", "mean7"]].merge(features, on=["city", "date"], how="left")
    assert (data["persistence"] == data["aqi_today"]).all()
    return data.reset_index(drop=True)


def train_models(train: pd.DataFrame, config: dict, params: dict, seeds: list) -> list:
    """One fitted sklearn pipeline per seed, trained exactly like models.fit_predict does
    (same pipeline, same row order, change target). Training rows may never be test rows."""
    assert config["model"] == "xgboost" and config["target"] == "change" and config["scope"] == "shared"
    assert_not_test(train["date"])
    train = train.sort_values(["date", "city"], kind="stable").reset_index(drop=True)
    numeric = numeric_columns(config["weather"])
    y = train["actual"] - train["aqi_today"]
    pipes = []
    for seed in seeds:
        pipe = build_pipeline("xgboost", params, numeric, use_city=True, seed=seed)
        pipe.fit(train[numeric + ["city"]], y)
        pipes.append(pipe)
    return pipes


def save_models(pipes: list, seeds: list, folder: Path, extra_metadata: dict) -> None:
    """Write each booster in XGBoost's native format, plus the preprocessing numbers as JSON.
    The preprocessing is the same for every seed (it is learned from the same training rows)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    prep = pipes[0].named_steps["prep"]
    numeric_steps = prep.named_transformers_["numeric"]
    numeric = list(prep.transformers_[0][2])
    imputer, scaler = numeric_steps.named_steps["impute"], numeric_steps.named_steps["scale"]
    assert len(imputer.statistics_) == len(numeric), "a numeric column was dropped by the imputer"
    cities = [str(c) for c in prep.named_transformers_["city"].categories_[0]]
    for pipe in pipes[1:]:  # every seed must share the same preprocessing
        other = pipe.named_steps["prep"].named_transformers_["numeric"].named_steps
        assert np.array_equal(other["impute"].statistics_, imputer.statistics_)
        assert np.array_equal(other["scale"].mean_, scaler.mean_)
    files = {}
    for seed, pipe in zip(seeds, pipes):
        name = f"seed_{seed}.ubj"
        pipe.named_steps["model"].get_booster().save_model(folder / name)
        files[str(seed)] = name
    metadata = {
        "target": "change from today (tomorrow's AQI - today's AQI)",
        "prediction": "today's AQI + mean of the 10 models' predicted change, clipped to 0..500",
        "numeric_features": numeric,
        "cities": cities,
        "feature_order": numeric + [f"city={c}" for c in cities],
        "fill_median": imputer.statistics_.tolist(),
        "scale_mean": scaler.mean_.tolist(),
        "scale_std": scaler.scale_.tolist(),
        "model_files": files,
        **extra_metadata,
    }
    (folder / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")


class ModelFilesChangedError(RuntimeError):
    """A saved model file is missing, extra, or its SHA-256 differs from the stored hash."""


def file_hashes(folder: Path) -> dict:
    """SHA-256 of every file in a model folder, by file name."""
    return {f.name: sha256(f) for f in sorted(Path(folder).iterdir()) if f.is_file()}


def check_hashes(folder: Path, expected: dict) -> None:
    """Raise unless the folder holds exactly the expected files with exactly the expected hashes."""
    actual = file_hashes(folder)
    problems = [f"missing {name}" for name in expected if name not in actual]
    problems += [f"unexpected file {name}" for name in actual if name not in expected]
    problems += [f"{name} has changed" for name in expected if name in actual and actual[name] != expected[name]]
    if problems:
        raise ModelFilesChangedError(f"Model folder {folder} does not match its stored hashes: " + "; ".join(problems))


def version_file(version: str) -> Path:
    return project_config.ROOT / "config" / f"model_{version}.json"


def load_model_version(version: str = "phase3b") -> "SavedModels":
    """Load a committed model version, checking every file's SHA-256 first."""
    info = json.loads(version_file(version).read_text(encoding="utf-8"))
    return SavedModels(project_config.ROOT / info["folder"], expected_sha256=info["sha256"], version=version)


class SavedModels:
    """The 10 saved boosters plus their preprocessing, loaded from disk.
    With expected_sha256, the files are checked before anything is read."""

    def __init__(self, folder: Path, expected_sha256: dict = None, version: str = None):
        folder = Path(folder)
        if expected_sha256 is not None:
            check_hashes(folder, expected_sha256)
        self.version = version
        self.folder = folder
        self.meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.numeric = self.meta["numeric_features"]
        self.cities = self.meta["cities"]
        self.seeds = [int(s) for s in self.meta["model_files"]]
        self.boosters = []
        for seed in self.seeds:
            booster = xgb.Booster()
            booster.load_model(folder / self.meta["model_files"][str(seed)])
            self.boosters.append(booster)

    def matrix(self, rows: pd.DataFrame) -> np.ndarray:
        """The same steps as the training pipeline: fill gaps with the training median,
        scale with the training mean/std, then one column per city (1 for the row's city)."""
        x = rows[self.numeric].to_numpy(dtype=float)
        x = np.where(np.isnan(x), np.array(self.meta["fill_median"]), x)
        x = (x - np.array(self.meta["scale_mean"])) / np.array(self.meta["scale_std"])
        city = np.array([[1.0 if c == name else 0.0 for name in self.cities] for c in rows["city"]])
        return np.hstack([x, city.reshape(len(rows), len(self.cities))])

    def predicted_change_per_model(self, rows: pd.DataFrame) -> np.ndarray:
        """Shape (models, rows): each model's predicted change from today."""
        data = xgb.DMatrix(self.matrix(rows))
        return np.array([b.predict(data) for b in self.boosters], dtype=float)

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        """Predicted AQI, computed exactly as models.fit_predict does: per model clip(today + change), then mean."""
        today = rows["aqi_today"].to_numpy(dtype=float)
        return np.mean(np.clip(self.predicted_change_per_model(rows) + today, 0, 500), axis=0)

    def shap_values(self, rows: pd.DataFrame) -> tuple:
        """Mean over the 10 models of TreeSHAP values. Returns (base_value, values) where
        values has one column per entry of feature_order, and for every row
        base_value + values.sum() = mean predicted change of the 10 models."""
        x = self.matrix(rows)
        if not hasattr(self, "_explainers"):  # built once, reused for every later call
            self._explainers = [shap.TreeExplainer(booster) for booster in self.boosters]
        bases, values = [], []
        for explainer in self._explainers:
            values.append(explainer.shap_values(x))
            bases.append(float(np.ravel(explainer.expected_value)[0]))
        return float(np.mean(bases)), np.mean(np.array(values, dtype=float), axis=0)


def group_city_columns(values: np.ndarray, feature_order: list) -> pd.DataFrame:
    """Add the 10 one-hot city columns together into one 'city' column (SHAP values add up)."""
    df = pd.DataFrame(values, columns=feature_order)
    city_cols = [c for c in feature_order if c.startswith("city=")]
    df["city"] = df[city_cols].sum(axis=1)
    return df.drop(columns=city_cols)
