# Phase 3B: DRY RUN on Fold 4 (2025-10-01..2025-12-31), not the test
- Frozen config: config/frozen_phase3b.json (sha256 d244bab5aa91ec82...)
- Setup: xgboost | change | shared | weather {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400}; Alert cutoff model 195, persistence 200
- Rows: 920 (10 cities); training rows: 6170

## MAE / RMSE per city: model / persistence / 7-day mean
| City | Rows | MAE | RMSE |
|---|---:|---|---|
| Jaipur | 92 | 24.2 / 26.2 / 31.3 | 30.7 / 34.8 / 40.9 |
| Delhi | 92 | 31.0 / 32.5 / 40.2 | 42.8 / 43.9 / 52.2 |
| Mumbai | 92 | 13.5 / 15.3 / 23.9 | 18.1 / 21.5 / 32.7 |
| Kolkata | 92 | 22.5 / 22.9 / 32.1 | 30.0 / 31.6 / 43.0 |
| Chennai | 92 | 19.7 / 21.2 / 27.4 | 25.2 / 27.6 / 33.6 |
| Bengaluru | 92 | 10.4 / 11.2 / 16.0 | 13.6 / 15.0 / 20.2 |
| Hyderabad | 92 | 8.2 / 8.8 / 11.3 | 10.8 / 12.2 / 14.9 |
| Lucknow | 92 | 21.0 / 24.9 / 29.0 | 29.3 / 34.5 / 39.2 |
| Patna | 92 | 19.5 / 21.4 / 28.0 | 26.7 / 28.8 / 37.5 |
| Ahmedabad | 92 | 16.0 / 18.0 / 28.1 | 20.7 / 22.3 / 37.5 |
| **Average across cities** | 920 | **18.60 / 20.22 / 26.74** | |
- MAE improvement over persistence: +1.62, 95% block-bootstrap interval [+0.61, +2.70]
- Cities where the model has lower MAE than persistence: 10/10; loses in: none

## Alert (actual AQI > 200), pooled
| Pool | Model, frozen cutoff | Model, > 200 | Persistence, frozen cutoff | 7-day mean, > 200 |
|---|---|---|---|---|
| All cities | P 79% R 72% · TP 104 FP 28 FN 40 | P 82% R 72% · TP 104 FP 23 FN 40 | P 76% R 74% · TP 107 FP 34 FN 37 | P 79% R 65% · TP 93 FP 24 FN 51 |
| All except Delhi | P 49% R 42% · TP 27 FP 28 FN 38 | P 54% R 42% · TP 27 FP 23 FN 38 | P 46% R 45% · TP 29 FP 34 FN 36 | P 41% R 26% · TP 17 FP 24 FN 48 |

## Caution (AQI > 100), pooled, warning when predicted > 100
| Pool | Model | Persistence | 7-day mean |
|---|---|---|---|
| All cities | P 94% R 93% · TP 596 FP 35 FN 48 | P 92% R 91% · TP 587 FP 48 FN 57 | P 90% R 87% · TP 562 FP 62 FN 82 |
| All except Delhi | P 94% R 91% · TP 508 FP 34 FN 48 | P 92% R 90% · TP 501 FP 46 FN 55 | P 89% R 85% · TP 474 FP 58 FN 82 |

## Alert per city (P/R only with >= 20 actual Alert days)
| City | Model, frozen cutoff | Model, > 200 | Persistence, frozen cutoff | 7-day mean, > 200 |
|---|---|---|---|---|
| Jaipur | too few (17 d) · TP 9 FP 6 FN 8 | too few (17 d) · TP 9 FP 6 FN 8 | too few (17 d) · TP 9 FP 8 FN 8 | too few (17 d) · TP 3 FP 5 FN 14 |
| Delhi | P 100% R 97% · TP 77 FP 0 FN 2 | P 100% R 97% · TP 77 FP 0 FN 2 | P 100% R 99% · TP 78 FP 0 FN 1 | P 100% R 96% · TP 76 FP 0 FN 3 |
| Mumbai | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 1 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 |
| Kolkata | P 57% R 60% · TP 12 FP 9 FN 8 | P 63% R 60% · TP 12 FP 7 FN 8 | P 55% R 55% · TP 11 FP 9 FN 9 | P 48% R 60% · TP 12 FP 13 FN 8 |
| Chennai | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Bengaluru | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Lucknow | too few (16 d) · TP 3 FP 8 FN 13 | too few (16 d) · TP 3 FP 5 FN 13 | too few (16 d) · TP 7 FP 8 FN 9 | too few (16 d) · TP 2 FP 4 FN 14 |
| Patna | too few (7 d) · TP 3 FP 5 FN 4 | too few (7 d) · TP 3 FP 5 FN 4 | too few (7 d) · TP 2 FP 5 FN 5 | too few (7 d) · TP 0 FP 2 FN 7 |
| Ahmedabad | too few (4 d) · TP 0 FP 0 FN 4 | too few (4 d) · TP 0 FP 0 FN 4 | too few (4 d) · TP 0 FP 3 FN 4 | too few (4 d) · TP 0 FP 0 FN 4 |

## New Alert days (today <= 200, tomorrow > 200): caught / total
| Who | Delhi | Other 9 cities | All cities |
|---|---:|---:|---:|
| Model, frozen cutoff | 0 / 1 | 5 / 36 | 5 / 37 |
| Model, > 200 | 0 / 1 | 5 / 36 | 5 / 37 |
| Persistence, frozen cutoff | 0 / 1 | 0 / 36 | 0 / 37 |
| 7-day mean, > 200 | 0 / 1 | 4 / 36 | 4 / 37 |

## Frozen test criteria
| # | Criterion | Result | Verdict |
|---|---|---|---|
| a | Lower average-city MAE than persistence, and the 95% block-bootstrap interval of the improvement is above 0 | model 18.60 vs persistence 20.22; improvement +1.62 [+0.61, +2.70] | **PASS** |
| b | Lower MAE than persistence in at least 7 of 10 cities | 10/10 cities | **PASS** |
| c | Excluding Delhi: Alert precision AND recall (model at the frozen cutoff) both >= persistence (at its frozen cutoff, 200) | model P 49% R 42% · TP 27 FP 28 FN 38 vs persistence P 46% R 45% · TP 29 FP 34 FN 36 | **FAIL** |
| d | More new Alert days caught (model at the frozen cutoff) than the 7-day mean (at > 200) | model 5 vs 7-day mean 4 (of 37) | **PASS** |

Dry-run check: 920 rows compared with Phase 3A Fold 4 predictions, max difference 0.000000
