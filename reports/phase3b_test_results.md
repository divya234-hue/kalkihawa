# Phase 3B: Final 2026 test
- Frozen config: config/frozen_phase3b.json (sha256 f2c67f6f58f8a9fa...)
- Setup: xgboost | change | shared | weather {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400}, mean of 10 models (seeds 42..51); Alert cutoff model 190, persistence 200
- Rows: 3550 (10 cities); training rows: 7090

## MAE / RMSE per city: model / persistence / 7-day mean
| City | Rows | MAE | RMSE |
|---|---:|---|---|
| Jaipur | 355 | 15.7 / 18.4 / 21.4 | 21.4 / 24.6 / 27.8 |
| Delhi | 355 | 23.5 / 30.9 / 38.4 | 32.3 / 42.3 / 51.1 |
| Mumbai | 355 | 9.3 / 9.8 / 13.0 | 12.9 / 14.1 / 17.6 |
| Kolkata | 355 | 12.3 / 14.7 / 18.8 | 18.5 / 23.1 / 27.4 |
| Chennai | 355 | 13.8 / 16.0 / 19.7 | 20.7 / 24.2 / 28.4 |
| Bengaluru | 355 | 8.5 / 9.9 / 13.5 | 11.8 / 13.5 / 17.9 |
| Hyderabad | 355 | 5.4 / 4.7 / 5.4 | 7.5 / 6.5 / 7.5 |
| Lucknow | 355 | 16.9 / 20.8 / 25.5 | 22.4 / 28.2 / 33.8 |
| Patna | 355 | 13.9 / 16.7 / 18.1 | 20.1 / 23.5 / 25.4 |
| Ahmedabad | 355 | 12.4 / 15.2 / 17.2 | 17.2 / 21.4 / 23.0 |
| **Average across cities** | 3550 | **13.16 / 15.72 / 19.11** | |
- MAE improvement over persistence: +2.55, 95% block-bootstrap interval [+2.07, +3.07]
- Cities where the model has lower MAE than persistence: 9/10; loses in: Hyderabad (5.4 vs 4.7)

## Alert (actual AQI > 200), pooled
| Pool | Model, frozen cutoff | Model, > 200 | Persistence, frozen cutoff | 7-day mean, > 200 |
|---|---|---|---|---|
| All cities | P 72% R 77% · TP 152 FP 59 FN 45 | P 80% R 70% · TP 138 FP 34 FN 59 | P 69% R 69% · TP 135 FP 61 FN 62 | P 70% R 60% · TP 119 FP 50 FN 78 |
| All except Delhi | P 49% R 48% · TP 31 FP 32 FN 34 | P 61% R 35% · TP 23 FP 15 FN 42 | P 42% R 42% · TP 27 FP 37 FN 38 | P 35% R 17% · TP 11 FP 20 FN 54 |

## Caution (AQI > 100), pooled, warning when predicted > 100
| Pool | Model | Persistence | 7-day mean |
|---|---|---|---|
| All cities | P 86% R 90% · TP 1375 FP 219 FN 148 | P 86% R 86% · TP 1310 FP 214 FN 213 | P 80% R 84% · TP 1282 FP 317 FN 241 |
| All except Delhi | P 85% R 89% · TP 1093 FP 200 FN 138 | P 85% R 85% · TP 1042 FP 190 FN 189 | P 78% R 82% · TP 1007 FP 277 FN 224 |

## Alert per city (P/R only with >= 20 actual Alert days)
| City | Model, frozen cutoff | Model, > 200 | Persistence, frozen cutoff | 7-day mean, > 200 |
|---|---|---|---|---|
| Jaipur | too few (13 d) · TP 6 FP 9 FN 7 | too few (13 d) · TP 3 FP 5 FN 10 | too few (13 d) · TP 4 FP 8 FN 9 | too few (13 d) · TP 1 FP 2 FN 12 |
| Delhi | P 82% R 92% · TP 121 FP 27 FN 11 | P 86% R 87% · TP 115 FP 19 FN 17 | P 82% R 82% · TP 108 FP 24 FN 24 | P 78% R 82% · TP 108 FP 30 FN 24 |
| Mumbai | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Kolkata | too few (16 d) · TP 9 FP 6 FN 7 | too few (16 d) · TP 9 FP 3 FN 7 | too few (16 d) · TP 9 FP 7 FN 7 | too few (16 d) · TP 6 FP 11 FN 10 |
| Chennai | too few (3 d) · TP 1 FP 0 FN 2 | too few (3 d) · TP 0 FP 0 FN 3 | too few (3 d) · TP 1 FP 2 FN 2 | too few (3 d) · TP 0 FP 0 FN 3 |
| Bengaluru | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Lucknow | P 61% R 58% · TP 14 FP 9 FN 10 | P 83% R 42% · TP 10 FP 2 FN 14 | P 50% R 50% · TP 12 FP 12 FN 12 | P 36% R 17% · TP 4 FP 7 FN 20 |
| Patna | too few (7 d) · TP 1 FP 7 FN 6 | too few (7 d) · TP 1 FP 5 FN 6 | too few (7 d) · TP 1 FP 5 FN 6 | too few (7 d) · TP 0 FP 0 FN 7 |
| Ahmedabad | too few (2 d) · TP 0 FP 1 FN 2 | too few (2 d) · TP 0 FP 0 FN 2 | too few (2 d) · TP 0 FP 3 FN 2 | too few (2 d) · TP 0 FP 0 FN 2 |

## New Alert days (today <= 200, tomorrow > 200): caught / total
| Who | Delhi | Other 9 cities | All cities |
|---|---:|---:|---:|
| Model, frozen cutoff | 15 / 24 | 5 / 38 | 20 / 62 |
| Model, > 200 | 11 / 24 | 2 / 38 | 13 / 62 |
| Persistence, frozen cutoff | 0 / 24 | 0 / 38 | 0 / 62 |
| 7-day mean, > 200 | 12 / 24 | 2 / 38 | 14 / 62 |

## Frozen test criteria
| # | Criterion | Result | Verdict |
|---|---|---|---|
| a | Lower average-city MAE than persistence, and the 95% block-bootstrap interval of the improvement is above 0 | model 13.16 vs persistence 15.72; improvement +2.55 [+2.07, +3.07] | **PASS** |
| b | Lower MAE than persistence in at least 7 of 10 cities | 9/10 cities | **PASS** |
| c | Excluding Delhi: Alert precision AND recall (model at the frozen cutoff) both >= persistence (at its frozen cutoff, 200) | model P 49% R 48% · TP 31 FP 32 FN 34 vs persistence P 42% R 42% · TP 27 FP 37 FN 38 | **PASS** |
| d | More new Alert days caught (model at the frozen cutoff) than the 7-day mean (at > 200) | model 20 vs 7-day mean 14 (of 62) | **PASS** |
