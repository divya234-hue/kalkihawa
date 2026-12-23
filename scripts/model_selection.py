"""Phase 3A step 1: run every model setup and setting on the 4 folds; save out-of-fold predictions.

Run after data_report.py:  .\\.venv\\Scripts\\python.exe scripts\\model_selection.py
Writes data/processed/phase3a_rows.csv (the Phase 2 rows + features),
       data/processed/phase3a_oof.csv  (out-of-fold predictions of the best setting of each setup),
       reports/phase3a_all_settings.csv (every setting tried, with fold scores or the error).
The 2026 test period is never built: features are only made for target dates before TEST_START.
"""
import sys
import time
from itertools import product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from kalkihawa.baselines import all_city_baselines  # noqa: E402
from kalkihawa.config import FOLDS, PROCESSED_DIR, REPORTS_DIR, TEST_START, TRAIN_START, load_cities  # noqa: E402
from kalkihawa.features import build_feature_table  # noqa: E402
from kalkihawa.folds import fold_masks  # noqa: E402
from kalkihawa.metrics import mae  # noqa: E402
from kalkihawa.models import RIDGE_GRID, XGB_GRID, fit_predict  # noqa: E402
from kalkihawa.weather_data import weather_file  # noqa: E402

cities = load_cities()

# ---------------- Phase 2 rows ----------------
overlap = pd.read_csv(PROCESSED_DIR / "all_cities.csv", parse_dates=["date"])
history = pd.read_csv(PROCESSED_DIR / "aqi_all_cities_full_history.csv", parse_dates=["date"])
base = all_city_baselines(history[["city", "date", "aqi"]])
rows = overlap[["city", "date", "usable"]].merge(base, on=["city", "date"], how="left")
rows = rows[(rows["date"] < pd.Timestamp(TEST_START)) & rows["usable"]
            & rows["persistence"].notna() & rows["mean7"].notna()]

# ---------------- Features (only for dates before the test period) ----------------
dates = pd.date_range(TRAIN_START, pd.Timestamp(TEST_START) - pd.Timedelta(days=1), freq="D")
hourly = {c["name"]: pd.read_csv(weather_file(c), parse_dates=["time"]) for c in cities}
features = build_feature_table(history[["city", "date", "aqi"]], hourly, dates)
data = rows[["city", "date", "persistence", "mean7"]].merge(features, on=["city", "date"], how="left")
data = data.sort_values(["date", "city"]).reset_index(drop=True)

# Same numbers as Phase 2: persistence == today's AQI, 7-day-mean baseline == aqi_mean7.
assert (data["persistence"] == data["aqi_today"]).all()
assert np.allclose(data["mean7"], data["aqi_mean7"])
print(f"Phase 2 rows with features: {len(data)} (target dates {data['date'].min().date()} -> {data['date'].max().date()})")
missing = data.drop(columns=["persistence", "mean7"]).isna().sum()
print("Missing feature values (filled by the median of the training fold inside the pipeline):",
      missing[missing > 0].to_dict() or "none")

in_validation = np.zeros(len(data), bool)
for fold in FOLDS:
    in_validation |= fold_masks(data["date"], fold)[1]


def avg_city_mae(frame, pred):
    return float(np.mean([mae(g["actual"], pred[g.index]) for _, g in frame.groupby("city")]))


# ---------------- Every setup x every setting ----------------
setups = [
    {"model": m, "target": t, "scope": s, "weather": w}
    for m, t, s, w in product(["ridge", "xgboost"], ["direct", "change"], ["shared", "per_city"], [True, False])
]
log, best_oof = [], {}
for setup in setups:
    name = f"{setup['model']} | {setup['target']} | {setup['scope']} | {'weather' if setup['weather'] else 'no weather'}"
    grid = RIDGE_GRID if setup["model"] == "ridge" else XGB_GRID
    best_score = None
    started = time.time()
    for params in grid:
        entry = {"setup": name, **setup, "params": str(params)}
        try:
            pred = pd.Series(np.nan, index=data.index)
            for fold in FOLDS:
                train, val = fold_masks(data["date"], fold)
                pred[val] = fit_predict(data[train], data[val], setup, params)
                entry[fold["name"]] = avg_city_mae(data[val], pred)
            entry["All folds"] = avg_city_mae(data[in_validation], pred)
            entry["error"] = ""
        except Exception as error:  # record failures instead of hiding them
            entry["error"] = f"{type(error).__name__}: {error}"
            log.append(entry)
            continue
        log.append(entry)
        if best_score is None or entry["All folds"] < best_score:
            best_score, best_oof[name] = entry["All folds"], pred.copy()
    print(f"{name:45s} best avg-city MAE {best_score:.2f}  ({len(grid)} settings, {time.time() - started:.0f}s)")

oof = data[["city", "date", "actual", "aqi_today", "persistence", "mean7"]].copy()
for name, pred in best_oof.items():
    oof[name] = pred
oof = oof[in_validation]

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
data.to_csv(PROCESSED_DIR / "phase3a_rows.csv", index=False)
oof.to_csv(PROCESSED_DIR / "phase3a_oof.csv", index=False)
pd.DataFrame(log).to_csv(REPORTS_DIR / "phase3a_all_settings.csv", index=False)
print(f"Saved {len(log)} settings tried; failures: {sum(1 for e in log if e['error'])}")
