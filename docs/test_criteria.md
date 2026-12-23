# Phase 3B: frozen setup and test criteria (written BEFORE the 2026 test was run)

Frozen file: `config/frozen_phase3b.json` (written by `scripts/freeze_config.py`).

## What is frozen
- **Model:** XGBoost, predicts the change from today, one shared model for all cities (city one-hot),
  with forecast-weather features. `max_depth 5, learning_rate 0.03, n_estimators 400`, fixed
  `subsample 0.8, colsample_bytree 0.8, min_child_weight 5, reg_lambda 1.0`, seed 42.
- **Features:** AQI today, lags (D-1, D-2, D-6), 7-day mean and max, 1-day change; forecast-window
  summaries for tomorrow and their change from the previous window; day-of-year (sin/cos); city.
- **Alert cutoff:** warn when predicted AQI > **195** (chosen from all four folds' out-of-fold predictions:
  max F1 over 120..200, all cities pooled, ties -> higher). The same rule gives persistence **200**.
- **Training:** all Phase 2 rows with target dates 2024-01-20 → 2025-12-31.
- **Test:** Phase 2 rows with target dates 2026-01-01 → 2026-12-23.
- **Package versions and SHA-256 hashes of the 12 input data files.** The test script refuses to run if any differ.

## Test criteria (compared with persistence on the same 2026 rows)
| # | Criterion |
|---|---|
| a | Lower average-city MAE than persistence, **and** the 95% block-bootstrap interval of the improvement (7-day blocks of dates, all cities together, 2000 samples, seed 42) is above 0 |
| b | Lower MAE than persistence in at least 7 of 10 cities |
| c | Excluding Delhi: Alert precision **and** recall of the model (predicted > 195) are both at least equal to persistence (today > 200, which is also persistence's own frozen cutoff) |
| d | More new Alert days (today ≤ 200, tomorrow > 200) caught by the model (predicted > 195) than by the 7-day mean (> 200) |

All four results are reported as PASS or FAIL, with the numbers, whatever they turn out to be.

## How the test is run
1. Commit the frozen version (config, src, scripts) with no further changes.
2. `.\.venv\Scripts\python.exe scripts\final_test.py`
   - checks package versions, input-file hashes, and that the code's features/cities/timing equal the frozen file;
   - refuses unless `config/frozen_phase3b.json`, `src/`, `scripts/` and `config/` are committed and unchanged;
   - writes `reports/phase3b_test_run.json` **before** reading any 2026 row, so a crashed run still counts;
   - refuses a second run unless `--override-rerun "<reason>"` is given; the reason is recorded.
3. `--dry-run` scores Fold 4 of 2025 instead (never reads 2026) and checks that the frozen pipeline
   reproduces the Phase 3A Fold 4 predictions exactly.

## Known risk before testing (from the folds)
- On the folds, excluding Delhi, the model at cutoff 195 had **the same recall as persistence (84 TP each)**,
  so criterion c is on a knife edge. On the Fold 4 dry run it fails (recall 42% vs 45%).
