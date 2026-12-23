# Phase 3B: DRY RUN on Fold 4 (2025-10-01..2025-12-31), not the test
- Frozen config: config/frozen_phase3b.json (sha256 f2c67f6f58f8a9fa...)
- Setup: xgboost | change | shared | weather {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400}, mean of 10 models (seeds 42..51); Alert cutoff model 190, persistence 200
- Rows: 920 (10 cities); training rows: 6170

## MAE / RMSE per city: model / persistence / 7-day mean
| City | Rows | MAE | RMSE |
|---|---:|---|---|
| Jaipur | 92 | 23.8 / 26.2 / 31.3 | 30.7 / 34.8 / 40.9 |
| Delhi | 92 | 31.4 / 32.5 / 40.2 | 43.5 / 43.9 / 52.2 |
| Mumbai | 92 | 13.5 / 15.3 / 23.9 | 18.2 / 21.5 / 32.7 |
| Kolkata | 92 | 22.5 / 22.9 / 32.1 | 30.0 / 31.6 / 43.0 |
| Chennai | 92 | 19.6 / 21.2 / 27.4 | 25.0 / 27.6 / 33.6 |
| Bengaluru | 92 | 10.0 / 11.2 / 16.0 | 13.3 / 15.0 / 20.2 |
| Hyderabad | 92 | 8.1 / 8.8 / 11.3 | 10.7 / 12.2 / 14.9 |
| Lucknow | 92 | 20.9 / 24.9 / 29.0 | 29.1 / 34.5 / 39.2 |
| Patna | 92 | 19.7 / 21.4 / 28.0 | 26.8 / 28.8 / 37.5 |
| Ahmedabad | 92 | 15.8 / 18.0 / 28.1 | 20.5 / 22.3 / 37.5 |
| **Average across cities** | 920 | **18.54 / 20.22 / 26.74** | |
- MAE improvement over persistence: +1.68, 95% block-bootstrap interval [+0.62, +2.78]
- Cities where the model has lower MAE than persistence: 10/10; loses in: none

## Alert (actual AQI > 200), pooled
| Pool | Model, frozen cutoff | Model, > 200 | Persistence, frozen cutoff | 7-day mean, > 200 |
|---|---|---|---|---|
| All cities | P 76% R 77% · TP 111 FP 36 FN 33 | P 82% R 72% · TP 103 FP 22 FN 41 | P 76% R 74% · TP 107 FP 34 FN 37 | P 79% R 65% · TP 93 FP 24 FN 51 |
| All except Delhi | P 49% R 52% · TP 34 FP 36 FN 31 | P 54% R 40% · TP 26 FP 22 FN 39 | P 46% R 45% · TP 29 FP 34 FN 36 | P 41% R 26% · TP 17 FP 24 FN 48 |

## Caution (AQI > 100), pooled, warning when predicted > 100
| Pool | Model | Persistence | 7-day mean |
|---|---|---|---|
| All cities | P 95% R 92% · TP 594 FP 34 FN 50 | P 92% R 91% · TP 587 FP 48 FN 57 | P 90% R 87% · TP 562 FP 62 FN 82 |
| All except Delhi | P 94% R 91% · TP 507 FP 33 FN 49 | P 92% R 90% · TP 501 FP 46 FN 55 | P 89% R 85% · TP 474 FP 58 FN 82 |

## Alert per city (P/R only with >= 20 actual Alert days)
| City | Model, frozen cutoff | Model, > 200 | Persistence, frozen cutoff | 7-day mean, > 200 |
|---|---|---|---|---|
| Jaipur | too few (17 d) · TP 10 FP 7 FN 7 | too few (17 d) · TP 9 FP 6 FN 8 | too few (17 d) · TP 9 FP 8 FN 8 | too few (17 d) · TP 3 FP 5 FN 14 |
| Delhi | P 100% R 97% · TP 77 FP 0 FN 2 | P 100% R 97% · TP 77 FP 0 FN 2 | P 100% R 99% · TP 78 FP 0 FN 1 | P 100% R 96% · TP 76 FP 0 FN 3 |
| Mumbai | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 1 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 |
| Kolkata | P 56% R 75% · TP 15 FP 12 FN 5 | P 63% R 60% · TP 12 FP 7 FN 8 | P 55% R 55% · TP 11 FP 9 FN 9 | P 48% R 60% · TP 12 FP 13 FN 8 |
| Chennai | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Bengaluru | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Lucknow | too few (16 d) · TP 6 FP 9 FN 10 | too few (16 d) · TP 3 FP 4 FN 13 | too few (16 d) · TP 7 FP 8 FN 9 | too few (16 d) · TP 2 FP 4 FN 14 |
| Patna | too few (7 d) · TP 3 FP 8 FN 4 | too few (7 d) · TP 2 FP 5 FN 5 | too few (7 d) · TP 2 FP 5 FN 5 | too few (7 d) · TP 0 FP 2 FN 7 |
| Ahmedabad | too few (4 d) · TP 0 FP 0 FN 4 | too few (4 d) · TP 0 FP 0 FN 4 | too few (4 d) · TP 0 FP 3 FN 4 | too few (4 d) · TP 0 FP 0 FN 4 |

## New Alert days (today <= 200, tomorrow > 200): caught / total
| Who | Delhi | Other 9 cities | All cities |
|---|---:|---:|---:|
| Model, frozen cutoff | 0 / 1 | 10 / 36 | 10 / 37 |
| Model, > 200 | 0 / 1 | 5 / 36 | 5 / 37 |
| Persistence, frozen cutoff | 0 / 1 | 0 / 36 | 0 / 37 |
| 7-day mean, > 200 | 0 / 1 | 4 / 36 | 4 / 37 |

## Frozen test criteria
| # | Criterion | Result | Verdict |
|---|---|---|---|
| a | Lower average-city MAE than persistence, and the 95% block-bootstrap interval of the improvement is above 0 | model 18.54 vs persistence 20.22; improvement +1.68 [+0.62, +2.78] | **PASS** |
| b | Lower MAE than persistence in at least 7 of 10 cities | 10/10 cities | **PASS** |
| c | Excluding Delhi: Alert precision AND recall (model at the frozen cutoff) both >= persistence (at its frozen cutoff, 200) | model P 49% R 52% · TP 34 FP 36 FN 31 vs persistence P 46% R 45% · TP 29 FP 34 FN 36 | **PASS** |
| d | More new Alert days caught (model at the frozen cutoff) than the 7-day mean (at > 200) | model 10 vs 7-day mean 4 (of 37) | **PASS** |

Dry-run check: 920 rows compared with the 10-seed out-of-fold Fold 4 predictions (scripts/seed_study.py), max difference 0.000000
