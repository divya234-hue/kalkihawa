"""Phase 3B step 1: write config/frozen_phase3b.json. Does NOT touch the 2026 test set.

Run after model_report.py:  .\\.venv\\Scripts\\python.exe scripts\\freeze_config.py
Refuses to overwrite an existing frozen file unless --force is given.
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kalkihawa import config  # noqa: E402
from kalkihawa.baselines import MIN_DAYS_FOR_MEAN  # noqa: E402
from kalkihawa.evaluation import CUTOFF_GRID  # noqa: E402
from kalkihawa.features import AQI_FEATURES, SEASON_FEATURES, WEATHER_FEATURES  # noqa: E402
from kalkihawa.frozen import FROZEN_FILE, LOCK_FILE, input_files, package_versions, relative, sha256  # noqa: E402
from kalkihawa.models import ENSEMBLE_SEEDS, XGB_FIXED  # noqa: E402

if LOCK_FILE.exists():
    sys.exit(f"{relative(LOCK_FILE)} exists: the test has been run, so the frozen config can no longer change.")
if FROZEN_FILE.exists() and "--force" not in sys.argv:
    sys.exit(f"{relative(FROZEN_FILE)} already exists. Use --force only if nothing has been tested yet.")

selection = json.loads((config.REPORTS_DIR / "phase3b_selection.json").read_text(encoding="utf-8"))
assert selection["seeds"] == ENSEMBLE_SEEDS
cities = config.load_cities()
files = input_files([config.city_slug(c["name"]) for c in cities])

frozen = {
    "frozen_on": date.today().isoformat(),
    "purpose": "Final setup for the one-time 2026 test (Phase 3B). Chosen on the 4 validation folds of 2025.",
    "cities": cities,
    "timing": {
        "prediction_hour_ist": config.PREDICTION_HOUR_IST,
        "weather_window": {"start_hour_on_D": config.WEATHER_WINDOW_START_HOUR,
                           "end_hour_on_T": config.WEATHER_WINDOW_END_HOUR},
        "weather_source": config.OPEN_METEO_URL, "weather_variables": config.WEATHER_VARIABLES,
        "weather_lead": config.WEATHER_LEAD,
    },
    "features": {"aqi": AQI_FEATURES, "weather": WEATHER_FEATURES, "season": SEASON_FEATURES,
                 "city": "one-hot (shared model)"},
    "model": {
        "setup": selection["setup"], "model": selection["model"], "target": selection["target"],
        "scope": selection["scope"], "weather": selection["weather"], "params": selection["params"],
        "fixed_params": XGB_FIXED, "seeds": ENSEMBLE_SEEDS,
        "ensemble": "final prediction = mean of the predicted AQI of 10 models, one per seed; "
                    "SHAP explanations must also be the mean over the same 10 models",
        "preprocessing": "median fill + standard scaling fitted on training rows; city one-hot; "
                         "change target adds today's AQI back; predictions clipped to 0-500",
    },
    "warnings": {
        "levels": config.WARNING_LEVELS,
        "alert_cutoff_model": selection["alert_cutoff"],
        "alert_cutoff_persistence": selection["persistence_alert_cutoff"],
        "cutoff_rule": f"max F1 over {CUTOFF_GRID[0]}..{CUTOFF_GRID[-1]} step 5 on all four folds' "
                       "out-of-fold predictions, all cities pooled, ties -> higher",
        "min_warning_days_per_city": config.MIN_WARNING_DAYS,
    },
    "baselines": {"persistence": "AQI on D", "mean7": f"mean of D-6..D, needs today and >= {MIN_DAYS_FOR_MEAN} of 7"},
    "rows_rule": "target AQI present, forecast window complete, both baselines present (Phase 2 rule)",
    "training_target_dates": [config.TRAIN_START, "2025-12-31"],
    "test_target_dates": [config.TEST_START, "2026-12-23"],
    "evaluation": {"bootstrap_reps": 2000, "bootstrap_block_days": 7, "bootstrap_seed": 42},
    "criteria": {
        "a": "Lower average-city MAE than persistence, and the 95% block-bootstrap interval of the improvement is above 0",
        "b": "Lower MAE than persistence in at least 7 of 10 cities",
        "c": "Excluding Delhi: Alert precision AND recall (model at the frozen cutoff) both >= persistence "
             "(at its frozen cutoff, 200)",
        "d": "More new Alert days caught (model at the frozen cutoff) than the 7-day mean (at > 200)",
    },
    "change_log": [
        {"date": "2026-12-23", "before_test_opened": True,
         "change": "Initial freeze: single model, seed 42, Alert cutoff 195."},
        {"date": date.today().isoformat(), "before_test_opened": True,
         "change": "Final model = mean of 10 models (seeds 42..51) instead of seed 42 alone; Alert cutoff "
                   f"re-chosen with the same rule on the averaged out-of-fold predictions: "
                   f"{selection['single_seed_alert_cutoff_before_change']} -> {selection['alert_cutoff']}. "
                   "Features, settings and test criteria unchanged.",
         "reason": "Stability: training row order alone changed single-seed predictions by up to 16.4 AQI; "
                   "across 10 seeds one prediction moved by up to 32.5 AQI (median 4.1). "
                   "Adopted regardless of fold scores; no best seed was picked."},
    ],
    "package_versions": package_versions(),
    "input_files_sha256": {relative(f): sha256(f) for f in files},
}
FROZEN_FILE.write_text(json.dumps(frozen, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: frozen[k] for k in ["model", "warnings", "training_target_dates", "test_target_dates",
                                          "package_versions"]}, indent=2))
print(f"{len(frozen['input_files_sha256'])} input files hashed. Saved {relative(FROZEN_FILE)}")
