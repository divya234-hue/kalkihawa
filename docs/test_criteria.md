# Phase 3B: frozen setup and test criteria (written BEFORE the 2026 test was run)

Frozen file: `config/frozen_phase3b.json` (written by `scripts/freeze_config.py`).

## What is frozen
- **Model:** XGBoost, predicts the change from today, one shared model for all cities (city one-hot),
  with forecast-weather features. `max_depth 5, learning_rate 0.03, n_estimators 400`, fixed
  `subsample 0.8, colsample_bytree 0.8, min_child_weight 5, reg_lambda 1.0`.
- **Final prediction = the mean predicted AQI of 10 models, seeds 42..51** (same data, same settings,
  only the random seed differs). See the change log below.
- **Features:** AQI today, lags (D-1, D-2, D-6), 7-day mean and max, 1-day change; forecast-window
  summaries for tomorrow and their change from the previous window; day-of-year (sin/cos); city.
- **Alert cutoff:** warn when predicted AQI > **190** (chosen from all four folds' out-of-fold predictions of
  the 10-model average: max F1 over 120..200, all cities pooled, ties -> higher). The same rule gives persistence **200**.
- **Training:** all Phase 2 rows with target dates 2024-01-20 → 2025-12-31.
- **Test:** Phase 2 rows with target dates 2026-01-01 → 2026-12-23.
- **Package versions and SHA-256 hashes of the 12 input data files.** The test script refuses to run if any differ.

## Test criteria (compared with persistence on the same 2026 rows; unchanged by the seed change)
| # | Criterion |
|---|---|
| a | Lower average-city MAE than persistence, **and** the 95% block-bootstrap interval of the improvement (7-day blocks of dates, all cities together, 2000 samples, seed 42) is above 0 |
| b | Lower MAE than persistence in at least 7 of 10 cities |
| c | Excluding Delhi: Alert precision **and** recall of the model (predicted > frozen cutoff, 190) are both at least equal to persistence (today > 200, which is also persistence's own frozen cutoff) |
| d | More new Alert days (today ≤ 200, tomorrow > 200) caught by the model (predicted > 190) than by the 7-day mean (> 200) |

All four results are reported as PASS or FAIL, with the numbers, whatever they turn out to be.

## Explanations (Phase 3C, later)
**SHAP values must be the mean over the same 10 models** (one TreeExplainer per seed, then average the
SHAP values per row and feature). Because the prediction is the mean of the 10 models, the mean of their
SHAP values adds up to the final prediction. Explanations from a single seed must not be shown.

## How the test is run
1. Commit the frozen version (config, src, scripts) with no further changes.
2. `.\.venv\Scripts\python.exe scripts\final_test.py`
   - checks package versions, input-file hashes, and that the code's features/cities/timing/seeds equal the frozen file;
   - refuses unless `config/frozen_phase3b.json`, `src/`, `scripts/` and `config/` are committed and unchanged;
   - writes `reports/phase3b_test_run.json` **before** reading any 2026 row, so a crashed run still counts;
   - refuses a second run unless `--override-rerun "<reason>"` is given; the reason is recorded.
   `freeze_config.py` refuses to change the frozen file once that lock file exists.
3. `--dry-run` scores Fold 4 of 2025 instead (never reads 2026) and checks that the frozen pipeline
   reproduces the 10-seed Fold 4 out-of-fold predictions from `scripts/seed_study.py` exactly.

## Change log (all made before the 2026 test set was opened)
| Date | Change | Reason |
|---|---|---|
| 2026-12-23 | Initial freeze: single XGBoost model, seed 42, Alert cutoff 195 | Phase 3A selection |
| 2026-12-23 | Training rows are sorted by (date, city) inside `fit_predict` | The Fold 4 dry run differed from Phase 3A by up to 16.4 AQI only because of row order (XGBoost samples 80% of rows per tree) |
| 2026-12-23 | Final model = mean of 10 models (seeds 42..51); Alert cutoff re-chosen with the same rule: 195 → 190 | Stability. Across 10 seeds a single prediction moved by a median 4.1 and up to 32.5 AQI. Decided before seeing the averaged results and adopted regardless of fold scores; no best seed was picked; features, settings and criteria unchanged. Report: `reports/phase3b_seed_study.md` |

## Known risks before testing (from the folds)
- Criterion c is close. Excluding Delhi, on all folds: model at > 190 P 59% R 61% (TP 94 FP 64 FN 59) vs persistence
  P 55% R 55% (TP 84 FP 70 FN 69). These numbers are in-sample for the cutoff (the same rows chose it).
  With cutoffs chosen only on other folds: P 55% R 63%, so precision equals persistence's.
- Fold 2 (Apr–Jun 2025) excluding Delhi: the model caught 1 of 7 Alert days.
