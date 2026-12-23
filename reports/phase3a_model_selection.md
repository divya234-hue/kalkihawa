# Phase 3A: model selection on the 4 validation folds (2026 test set locked, not used)

Rules fixed before results were looked at:
- Recommended setup: lowest average-city MAE (all folds); if another setup is within 0.3 MAE points, take the simplest (Ridge < XGBoost, shared < per-city, no weather < weather), ties broken by MAE.
- Adjusted Alert cutoff: one number for all cities from 120..200 (step 5). For each fold it is chosen on the OTHER three folds' out-of-fold predictions (all cities pooled), maximising F1 = 2TP / (2TP + FP + FN); ties -> higher cutoff.
- 95% interval for MAE improvement: 2000 bootstrap samples of 7-day date blocks, all cities kept together, seed 42.
- Caveat: hyperparameters were chosen by the same folds that are reported, so fold scores are slightly optimistic. The locked 2026 test set will give the honest number in Phase 3B.

## All 16 setups (best setting of each), average-city MAE
| Setup (model / target / scope / weather) | Best setting | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds | RMSE | Cities beating persistence |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Persistence (tomorrow = today) | - | 21.52 | 14.58 | 9.18 | 20.22 | 16.33 | 22.95 | - |
| 7-day mean | - | 26.52 | 18.45 | 10.22 | 26.74 | 20.42 | 27.87 | - |
| xgboost | change | shared | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 17.77 | 13.10 | 7.73 | 18.60 | 14.27 | 19.81 | 10/10 |
| xgboost | change | per_city | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 17.84 | 13.46 | 8.44 | 18.53 | 14.53 | 20.17 | 10/10 |
| xgboost | direct | shared | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 18.24 | 13.07 | 7.81 | 19.21 | 14.55 | 20.26 | 10/10 |
| ridge | change | per_city | weather | {'alpha': 100} | 18.29 | 13.13 | 9.01 | 18.29 | 14.64 | 20.19 | 10/10 |
| ridge | direct | per_city | weather | {'alpha': 10} | 18.49 | 13.48 | 9.40 | 18.70 | 14.98 | 20.29 | 10/10 |
| ridge | change | shared | weather | {'alpha': 1000} | 19.41 | 13.84 | 8.93 | 18.83 | 15.21 | 21.11 | 8/10 |
| xgboost | direct | per_city | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 18.69 | 13.67 | 9.12 | 19.98 | 15.33 | 20.96 | 9/10 |
| ridge | direct | shared | weather | {'alpha': 100} | 19.36 | 14.08 | 9.30 | 18.95 | 15.38 | 21.12 | 7/10 |
| ridge | change | shared | no weather | {'alpha': 100} | 20.42 | 13.88 | 9.04 | 19.80 | 15.74 | 21.68 | 9/10 |
| ridge | change | per_city | no weather | {'alpha': 100} | 20.40 | 13.90 | 9.23 | 19.80 | 15.79 | 21.76 | 9/10 |
| xgboost | change | shared | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 20.84 | 14.08 | 9.04 | 19.67 | 15.86 | 21.90 | 9/10 |
| ridge | direct | shared | no weather | {'alpha': 100} | 20.66 | 14.02 | 9.02 | 20.01 | 15.88 | 21.83 | 9/10 |
| ridge | direct | per_city | no weather | {'alpha': 10} | 20.57 | 14.06 | 9.22 | 20.22 | 15.97 | 21.81 | 9/10 |
| xgboost | direct | shared | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 21.06 | 14.18 | 8.82 | 20.28 | 16.04 | 22.02 | 6/10 |
| xgboost | change | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 20.71 | 14.16 | 9.20 | 20.52 | 16.10 | 21.98 | 8/10 |
| xgboost | direct | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 21.12 | 14.89 | 9.51 | 21.60 | 16.74 | 22.52 | 3/10 |

## Does weather help? Same setup with vs without forecast-weather features (average-city MAE, all folds)
| Model / target / scope | With weather | Without weather | Difference (with - without) |
|---|---:|---:|---:|
| ridge | direct | shared | 15.38 | 15.88 | -0.50 |
| ridge | direct | per_city | 14.98 | 15.97 | -0.99 |
| ridge | change | shared | 15.21 | 15.74 | -0.53 |
| ridge | change | per_city | 14.64 | 15.79 | -1.15 |
| xgboost | direct | shared | 14.55 | 16.04 | -1.49 |
| xgboost | direct | per_city | 15.33 | 16.74 | -1.41 |
| xgboost | change | shared | 14.27 | 15.86 | -1.59 |
| xgboost | change | per_city | 14.53 | 16.10 | -1.57 |

Settings tried: 144 (48 Ridge, 96 XGBoost); failed: 0. Full list at the end of the file.

- Lowest MAE: **xgboost | change | shared | weather** (14.27)
- Setups within 0.3: xgboost | change | shared | weather (14.27); xgboost | change | per_city | weather (14.53); xgboost | direct | shared | weather (14.55)
- **Recommended by the rule: xgboost | change | shared | weather**

## Detail: xgboost | change | shared | weather
Cells are model / persistence.
### MAE per city
| City | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---:|---:|---:|---:|---:|
| Jaipur | 22.5 / 25.0 | 19.7 / 21.5 | 9.8 / 11.1 | 24.2 / 26.2 | 19.0 / 20.9 |
| Delhi | 28.5 / 36.0 | 24.8 / 28.1 | 11.4 / 14.8 | 31.0 / 32.5 | 23.9 / 27.8 |
| Mumbai | 11.7 / 13.3 | 8.4 / 9.3 | 4.5 / 5.0 | 13.5 / 15.3 | 9.5 / 10.7 |
| Kolkata | 17.1 / 22.0 | 7.0 / 7.5 | 7.3 / 8.0 | 22.5 / 22.9 | 13.5 / 15.0 |
| Chennai | 15.0 / 14.7 | 10.6 / 11.7 | 8.9 / 10.4 | 19.7 / 21.2 | 13.5 / 14.5 |
| Bengaluru | 9.0 / 9.2 | 7.0 / 8.2 | 5.7 / 6.6 | 10.4 / 11.2 | 8.0 / 8.8 |
| Hyderabad | 6.8 / 6.8 | 6.9 / 7.4 | 4.6 / 5.8 | 8.2 / 8.8 | 6.6 / 7.2 |
| Lucknow | 20.3 / 25.3 | 17.4 / 17.3 | 6.9 / 8.7 | 21.0 / 24.9 | 16.4 / 19.0 |
| Patna | 27.5 / 35.9 | 16.6 / 20.0 | 10.6 / 12.6 | 19.5 / 21.4 | 18.4 / 22.3 |
| Ahmedabad | 19.3 / 27.1 | 12.6 / 14.9 | 7.7 / 8.8 | 16.0 / 18.0 | 13.8 / 17.1 |
| **Average across cities** | **17.8 / 21.5** | **13.1 / 14.6** | **7.7 / 9.2** | **18.6 / 20.2** | **14.3 / 16.3** |

### RMSE per city
| City | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---:|---:|---:|---:|---:|
| Jaipur | 29.8 / 33.0 | 25.8 / 30.7 | 13.0 / 14.6 | 30.7 / 34.8 | 25.8 / 29.3 |
| Delhi | 36.6 / 45.9 | 33.2 / 39.1 | 14.8 / 19.3 | 42.8 / 43.9 | 33.5 / 38.4 |
| Mumbai | 14.4 / 17.6 | 10.7 / 12.7 | 5.7 / 6.3 | 18.1 / 21.5 | 13.0 / 15.6 |
| Kolkata | 22.4 / 27.8 | 9.2 / 9.8 | 12.0 / 13.9 | 30.0 / 31.6 | 20.2 / 22.7 |
| Chennai | 19.5 / 20.2 | 14.4 / 16.5 | 11.3 / 13.4 | 25.2 / 27.6 | 18.4 / 20.1 |
| Bengaluru | 12.0 / 12.6 | 9.7 / 11.2 | 7.2 / 8.5 | 13.6 / 15.0 | 10.9 / 12.1 |
| Hyderabad | 8.8 / 8.8 | 9.0 / 9.8 | 7.0 / 8.2 | 10.8 / 12.2 | 9.0 / 9.9 |
| Lucknow | 26.6 / 32.3 | 22.6 / 22.7 | 9.3 / 12.2 | 29.3 / 34.5 | 23.2 / 26.9 |
| Patna | 35.3 / 44.9 | 22.3 / 28.3 | 13.9 / 16.9 | 26.7 / 28.8 | 25.6 / 31.2 |
| Ahmedabad | 23.3 / 34.1 | 17.9 / 20.8 | 9.7 / 11.2 | 20.7 / 22.3 | 18.6 / 23.4 |
| **Average across cities** | **22.9 / 27.7** | **17.5 / 20.2** | **10.4 / 12.4** | **24.8 / 27.2** | **19.8 / 23.0** |

### Where the model loses to persistence (MAE): 3 of 50 city-periods
- Chennai, Fold 1: 15.0 vs 14.7
- Hyderabad, Fold 1: 6.8 vs 6.8
- Lucknow, Fold 2: 17.4 vs 17.3

### Caution (AQI > 100) pooled, warning when predicted > 100
| Pool | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| All cities | Model | P 88% R 93% · TP 557 FP 73 FN 44 | P 86% R 88% · TP 276 FP 46 FN 38 | P 68% R 52% · TP 28 FP 13 FN 26 | P 94% R 93% · TP 596 FP 35 FN 48 | P 90% R 90% · TP 1457 FP 167 FN 156 |
| All cities | Persistence | P 91% R 91% · TP 546 FP 55 FN 55 | P 84% R 86% · TP 270 FP 51 FN 44 | P 51% R 50% · TP 27 FP 26 FN 27 | P 92% R 91% · TP 587 FP 48 FN 57 | P 89% R 89% · TP 1430 FP 180 FN 183 |
| All except Delhi | Model | P 87% R 91% · TP 471 FP 72 FN 44 | P 83% R 85% · TP 199 FP 42 FN 35 | P 47% R 33% · TP 8 FP 9 FN 16 | P 94% R 91% · TP 508 FP 34 FN 48 | P 88% R 89% · TP 1186 FP 157 FN 143 |
| All except Delhi | Persistence | P 90% R 90% · TP 461 FP 54 FN 54 | P 80% R 82% · TP 192 FP 48 FN 42 | P 33% R 33% · TP 8 FP 16 FN 16 | P 92% R 90% · TP 501 FP 46 FN 55 | P 88% R 87% · TP 1162 FP 164 FN 167 |

### Alert (AQI > 200) pooled, warning when predicted > 200
| Pool | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| All cities | Model | P 86% R 71% · TP 94 FP 15 FN 39 | P 67% R 41% · TP 16 FP 8 FN 23 | P n/a R n/a · TP 0 FP 0 FN 0 | P 82% R 72% · TP 104 FP 23 FN 40 | P 82% R 68% · TP 214 FP 46 FN 102 |
| All cities | Persistence | P 71% R 73% · TP 97 FP 40 FN 36 | P 59% R 59% · TP 23 FP 16 FN 16 | P n/a R n/a · TP 0 FP 0 FN 0 | P 76% R 74% · TP 107 FP 34 FN 37 | P 72% R 72% · TP 227 FP 90 FN 89 |
| All except Delhi | Model | P 82% R 60% · TP 49 FP 11 FN 32 | P 0% R 0% · TP 0 FP 1 FN 7 | P n/a R n/a · TP 0 FP 0 FN 0 | P 54% R 42% · TP 27 FP 23 FN 38 | P 68% R 50% · TP 76 FP 35 FN 77 |
| All except Delhi | Persistence | P 63% R 65% · TP 53 FP 31 FN 28 | P 29% R 29% · TP 2 FP 5 FN 5 | P n/a R n/a · TP 0 FP 0 FN 0 | P 46% R 45% · TP 29 FP 34 FN 36 | P 55% R 55% · TP 84 FP 70 FN 69 |

### Caution (AQI > 100) per city, warning when predicted > 100 (plain cutoff; P/R only with >= 20 actual days)
| City | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| Jaipur | Model | P 93% R 97% · TP 77 FP 6 FN 2 | P 86% R 89% · TP 59 FP 10 FN 7 | too few (12 d) · TP 2 FP 5 FN 10 | P 98% R 98% · TP 81 FP 2 FN 2 | P 90% R 91% · TP 219 FP 23 FN 21 |
| Jaipur | Persistence | P 94% R 94% · TP 74 FP 5 FN 5 | P 87% R 88% · TP 58 FP 9 FN 8 | too few (12 d) · TP 4 FP 8 FN 8 | P 96% R 95% · TP 79 FP 3 FN 4 | P 90% R 90% · TP 215 FP 25 FN 25 |
| Delhi | Model | P 99% R 100% · TP 86 FP 1 FN 0 | P 95% R 96% · TP 77 FP 4 FN 3 | P 83% R 67% · TP 20 FP 4 FN 10 | P 99% R 100% · TP 88 FP 1 FN 0 | P 96% R 95% · TP 271 FP 10 FN 13 |
| Delhi | Persistence | P 99% R 99% · TP 85 FP 1 FN 1 | P 96% R 98% · TP 78 FP 3 FN 2 | P 66% R 63% · TP 19 FP 10 FN 11 | P 98% R 98% · TP 86 FP 2 FN 2 | P 94% R 94% · TP 268 FP 16 FN 16 |
| Mumbai | Model | P 92% R 97% · TP 70 FP 6 FN 2 | too few (3 d) · TP 1 FP 2 FN 2 | too few (0 d) · TP 0 FP 0 FN 0 | P 95% R 95% · TP 63 FP 3 FN 3 | P 92% R 95% · TP 134 FP 11 FN 7 |
| Mumbai | Persistence | P 93% R 93% · TP 67 FP 5 FN 5 | too few (3 d) · TP 0 FP 4 FN 3 | too few (0 d) · TP 0 FP 0 FN 0 | P 94% R 92% · TP 61 FP 4 FN 5 | P 91% R 91% · TP 128 FP 13 FN 13 |
| Kolkata | Model | P 84% R 88% · TP 49 FP 9 FN 7 | too few (0 d) · TP 0 FP 0 FN 0 | too few (2 d) · TP 0 FP 0 FN 2 | P 96% R 97% · TP 69 FP 3 FN 2 | P 91% R 91% · TP 118 FP 12 FN 11 |
| Kolkata | Persistence | P 86% R 88% · TP 49 FP 8 FN 7 | too few (0 d) · TP 0 FP 0 FN 0 | too few (2 d) · TP 0 FP 2 FN 2 | P 96% R 94% · TP 67 FP 3 FN 4 | P 90% R 90% · TP 116 FP 13 FN 13 |
| Chennai | Model | P 71% R 74% · TP 17 FP 7 FN 6 | too few (5 d) · TP 0 FP 0 FN 5 | too few (0 d) · TP 0 FP 0 FN 0 | P 85% R 69% · TP 29 FP 5 FN 13 | P 79% R 66% · TP 46 FP 12 FN 24 |
| Chennai | Persistence | P 71% R 74% · TP 17 FP 7 FN 6 | too few (5 d) · TP 2 FP 3 FN 3 | too few (0 d) · TP 0 FP 0 FN 0 | P 78% R 76% · TP 32 FP 9 FN 10 | P 73% R 73% · TP 51 FP 19 FN 19 |
| Bengaluru | Model | P 47% R 35% · TP 7 FP 8 FN 13 | too few (4 d) · TP 2 FP 3 FN 2 | too few (0 d) · TP 0 FP 0 FN 0 | P 88% R 66% · TP 21 FP 3 FN 11 | P 68% R 54% · TP 30 FP 14 FN 26 |
| Bengaluru | Persistence | P 58% R 55% · TP 11 FP 8 FN 9 | too few (4 d) · TP 2 FP 3 FN 2 | too few (0 d) · TP 0 FP 0 FN 0 | P 81% R 78% · TP 25 FP 6 FN 7 | P 69% R 68% · TP 38 FP 17 FN 18 |
| Hyderabad | Model | P 40% R 67% · TP 14 FP 21 FN 7 | too few (2 d) · TP 1 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | P 59% R 67% · TP 20 FP 14 FN 10 | P 50% R 65% · TP 35 FP 35 FN 19 |
| Hyderabad | Persistence | P 52% R 52% · TP 11 FP 10 FN 10 | too few (2 d) · TP 1 FP 1 FN 1 | too few (1 d) · TP 0 FP 1 FN 1 | P 48% R 47% · TP 14 FP 15 FN 16 | P 49% R 48% · TP 26 FP 27 FN 28 |
| Lucknow | Model | P 94% R 96% · TP 78 FP 5 FN 3 | P 87% R 95% · TP 55 FP 8 FN 3 | too few (5 d) · TP 3 FP 1 FN 2 | P 99% R 96% · TP 77 FP 1 FN 3 | P 93% R 95% · TP 213 FP 15 FN 11 |
| Lucknow | Persistence | P 95% R 95% · TP 77 FP 4 FN 4 | P 88% R 90% · TP 52 FP 7 FN 6 | too few (5 d) · TP 3 FP 2 FN 2 | P 97% R 96% · TP 77 FP 2 FN 3 | P 93% R 93% · TP 209 FP 15 FN 15 |
| Patna | Model | P 100% R 99% · TP 87 FP 0 FN 1 | P 79% R 88% · TP 42 FP 11 FN 6 | too few (4 d) · TP 3 FP 3 FN 1 | P 97% R 96% · TP 75 FP 2 FN 3 | P 93% R 95% · TP 207 FP 16 FN 11 |
| Patna | Persistence | P 100% R 100% · TP 88 FP 0 FN 0 | P 80% R 81% · TP 39 FP 10 FN 9 | too few (4 d) · TP 1 FP 3 FN 3 | P 96% R 95% · TP 74 FP 3 FN 4 | P 93% R 93% · TP 202 FP 16 FN 16 |
| Ahmedabad | Model | P 88% R 96% · TP 72 FP 10 FN 3 | P 83% R 81% · TP 39 FP 8 FN 9 | too few (0 d) · TP 0 FP 0 FN 0 | P 99% R 99% · TP 73 FP 1 FN 1 | P 91% R 93% · TP 184 FP 19 FN 13 |
| Ahmedabad | Persistence | P 91% R 89% · TP 67 FP 7 FN 8 | P 78% R 79% · TP 38 FP 11 FN 10 | too few (0 d) · TP 0 FP 0 FN 0 | P 99% R 97% · TP 72 FP 1 FN 2 | P 90% R 90% · TP 177 FP 19 FN 20 |

### Alert (AQI > 200) per city, warning when predicted > 200 (plain cutoff; P/R only with >= 20 actual days)
| City | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| Jaipur | Model | too few (4 d) · TP 1 FP 1 FN 3 | too few (4 d) · TP 0 FP 0 FN 4 | too few (0 d) · TP 0 FP 0 FN 0 | too few (17 d) · TP 9 FP 6 FN 8 | P 59% R 40% · TP 10 FP 7 FN 15 |
| Jaipur | Persistence | too few (4 d) · TP 1 FP 4 FN 3 | too few (4 d) · TP 2 FP 2 FN 2 | too few (0 d) · TP 0 FP 0 FN 0 | too few (17 d) · TP 9 FP 8 FN 8 | P 46% R 48% · TP 12 FP 14 FN 13 |
| Delhi | Model | P 92% R 87% · TP 45 FP 4 FN 7 | P 70% R 50% · TP 16 FP 7 FN 16 | too few (0 d) · TP 0 FP 0 FN 0 | P 100% R 97% · TP 77 FP 0 FN 2 | P 93% R 85% · TP 138 FP 11 FN 25 |
| Delhi | Persistence | P 83% R 85% · TP 44 FP 9 FN 8 | P 66% R 66% · TP 21 FP 11 FN 11 | too few (0 d) · TP 0 FP 0 FN 0 | P 100% R 99% · TP 78 FP 0 FN 1 | P 88% R 88% · TP 143 FP 20 FN 20 |
| Mumbai | Model | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 |
| Mumbai | Persistence | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (1 d) · TP 0 FP 1 FN 1 | too few (1 d) · TP 0 FP 1 FN 1 |
| Kolkata | Model | too few (7 d) · TP 4 FP 2 FN 3 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | P 63% R 60% · TP 12 FP 7 FN 8 | P 64% R 59% · TP 16 FP 9 FN 11 |
| Kolkata | Persistence | too few (7 d) · TP 4 FP 3 FN 3 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | P 55% R 55% · TP 11 FP 9 FN 9 | P 56% R 56% · TP 15 FP 12 FN 12 |
| Chennai | Model | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Chennai | Persistence | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Bengaluru | Model | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Bengaluru | Persistence | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | Model | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | Persistence | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Lucknow | Model | too few (18 d) · TP 7 FP 2 FN 11 | too few (1 d) · TP 0 FP 0 FN 1 | too few (0 d) · TP 0 FP 0 FN 0 | too few (16 d) · TP 3 FP 5 FN 13 | P 59% R 29% · TP 10 FP 7 FN 25 |
| Lucknow | Persistence | too few (18 d) · TP 10 FP 9 FN 8 | too few (1 d) · TP 0 FP 1 FN 1 | too few (0 d) · TP 0 FP 0 FN 0 | too few (16 d) · TP 7 FP 8 FN 9 | P 49% R 49% · TP 17 FP 18 FN 18 |
| Patna | Model | P 86% R 82% · TP 37 FP 6 FN 8 | too few (1 d) · TP 0 FP 1 FN 1 | too few (0 d) · TP 0 FP 0 FN 0 | too few (7 d) · TP 3 FP 5 FN 4 | P 77% R 75% · TP 40 FP 12 FN 13 |
| Patna | Persistence | P 80% R 82% · TP 37 FP 9 FN 8 | too few (1 d) · TP 0 FP 1 FN 1 | too few (0 d) · TP 0 FP 0 FN 0 | too few (7 d) · TP 2 FP 5 FN 5 | P 72% R 74% · TP 39 FP 15 FN 14 |
| Ahmedabad | Model | too few (7 d) · TP 0 FP 0 FN 7 | too few (1 d) · TP 0 FP 0 FN 1 | too few (0 d) · TP 0 FP 0 FN 0 | too few (4 d) · TP 0 FP 0 FN 4 | too few (12 d) · TP 0 FP 0 FN 12 |
| Ahmedabad | Persistence | too few (7 d) · TP 1 FP 6 FN 6 | too few (1 d) · TP 0 FP 1 FN 1 | too few (0 d) · TP 0 FP 0 FN 0 | too few (4 d) · TP 0 FP 3 FN 4 | too few (12 d) · TP 1 FP 10 FN 11 |

### New Caution days (today <= 100, tomorrow > 100): new / model caught / persistence caught
| Group | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|
| All cities | 55 / 17 / 0 | 44 / 14 / 0 | 27 / 4 / 0 | 57 / 19 / 0 | 183 / 54 / 0 |
| All except Delhi | 54 / 16 / 0 | 42 / 14 / 0 | 16 / 2 / 0 | 55 / 17 / 0 | 167 / 49 / 0 |
| Jaipur | 5 / 3 / 0 | 8 / 2 / 0 | 8 / 0 / 0 | 4 / 2 / 0 | 25 / 7 / 0 |
| Delhi | 1 / 1 / 0 | 2 / 0 / 0 | 11 / 2 / 0 | 2 / 2 / 0 | 16 / 5 / 0 |
| Mumbai | 5 / 3 / 0 | 3 / 1 / 0 | 0 / 0 / 0 | 5 / 3 / 0 | 13 / 7 / 0 |
| Kolkata | 7 / 1 / 0 | 0 / 0 / 0 | 2 / 0 / 0 | 4 / 2 / 0 | 13 / 3 / 0 |
| Chennai | 6 / 0 / 0 | 3 / 0 / 0 | 0 / 0 / 0 | 10 / 1 / 0 | 19 / 1 / 0 |
| Bengaluru | 9 / 0 / 0 | 2 / 0 / 0 | 0 / 0 / 0 | 7 / 0 / 0 | 18 / 0 / 0 |
| Hyderabad | 10 / 3 / 0 | 1 / 0 / 0 | 1 / 0 / 0 | 16 / 6 / 0 | 28 / 9 / 0 |
| Lucknow | 4 / 1 / 0 | 6 / 4 / 0 | 2 / 0 / 0 | 3 / 1 / 0 | 15 / 6 / 0 |
| Patna | 0 / 0 / 0 | 9 / 5 / 0 | 3 / 2 / 0 | 4 / 1 / 0 | 16 / 8 / 0 |
| Ahmedabad | 8 / 5 / 0 | 10 / 2 / 0 | 0 / 0 / 0 | 2 / 1 / 0 | 20 / 8 / 0 |

### New Alert days (today <= 200, tomorrow > 200): new / model caught / persistence caught
| Group | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|
| All cities | 36 / 9 / 0 | 16 / 0 / 0 | 0 / 0 / 0 | 37 / 5 / 0 | 89 / 14 / 0 |
| All except Delhi | 28 / 5 / 0 | 5 / 0 / 0 | 0 / 0 / 0 | 36 / 5 / 0 | 69 / 10 / 0 |
| Jaipur | 3 / 0 / 0 | 2 / 0 / 0 | 0 / 0 / 0 | 8 / 2 / 0 | 13 / 2 / 0 |
| Delhi | 8 / 4 / 0 | 11 / 0 / 0 | 0 / 0 / 0 | 1 / 0 / 0 | 20 / 4 / 0 |
| Mumbai | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Kolkata | 3 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 9 / 2 / 0 | 12 / 2 / 0 |
| Chennai | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Bengaluru | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Hyderabad | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Lucknow | 8 / 1 / 0 | 1 / 0 / 0 | 0 / 0 / 0 | 9 / 0 / 0 | 18 / 1 / 0 |
| Patna | 8 / 4 / 0 | 1 / 0 / 0 | 0 / 0 / 0 | 5 / 1 / 0 | 14 / 5 / 0 |
| Ahmedabad | 6 / 0 / 0 | 1 / 0 / 0 | 0 / 0 / 0 | 4 / 0 / 0 | 11 / 0 / 0 |

### Adjusted Alert cutoff (chosen per fold on the other folds): {'Fold 1': 185, 'Fold 2': 195, 'Fold 3': 195, 'Fold 4': 195}
| Pool | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| All cities | Model, adjusted cutoff | P 73% R 85% · TP 113 FP 41 FN 20 | P 67% R 51% · TP 20 FP 10 FN 19 | P n/a R n/a · TP 0 FP 0 FN 0 | P 79% R 72% · TP 104 FP 28 FN 40 | P 75% R 75% · TP 237 FP 79 FN 79 |
| All cities | Model, > 200 | P 86% R 71% · TP 94 FP 15 FN 39 | P 67% R 41% · TP 16 FP 8 FN 23 | P n/a R n/a · TP 0 FP 0 FN 0 | P 82% R 72% · TP 104 FP 23 FN 40 | P 82% R 68% · TP 214 FP 46 FN 102 |
| All cities | Persistence | P 71% R 73% · TP 97 FP 40 FN 36 | P 59% R 59% · TP 23 FP 16 FN 16 | P n/a R n/a · TP 0 FP 0 FN 0 | P 76% R 74% · TP 107 FP 34 FN 37 | P 72% R 72% · TP 227 FP 90 FN 89 |
| All except Delhi | Model, adjusted cutoff | P 67% R 79% · TP 64 FP 32 FN 17 | P 33% R 14% · TP 1 FP 2 FN 6 | P n/a R n/a · TP 0 FP 0 FN 0 | P 49% R 42% · TP 27 FP 28 FN 38 | P 60% R 60% · TP 92 FP 62 FN 61 |
| All except Delhi | Model, > 200 | P 82% R 60% · TP 49 FP 11 FN 32 | P 0% R 0% · TP 0 FP 1 FN 7 | P n/a R n/a · TP 0 FP 0 FN 0 | P 54% R 42% · TP 27 FP 23 FN 38 | P 68% R 50% · TP 76 FP 35 FN 77 |
| All except Delhi | Persistence | P 63% R 65% · TP 53 FP 31 FN 28 | P 29% R 29% · TP 2 FP 5 FN 5 | P n/a R n/a · TP 0 FP 0 FN 0 | P 46% R 45% · TP 29 FP 34 FN 36 | P 55% R 55% · TP 84 FP 70 FN 69 |
- New Alert days caught with adjusted cutoff (all folds): 24 of 89

## Alert cutoff checks for the recommended setup: xgboost | change | shared | weather
- Cutoffs chosen per fold on the other folds (same rule for both): model {'Fold 1': 185, 'Fold 2': 195, 'Fold 3': 195, 'Fold 4': 195}; persistence {'Fold 1': 200, 'Fold 2': 195, 'Fold 3': 200, 'Fold 4': 195}
### Fairness check: persistence also gets an adjusted cutoff (Alert, pooled)
| Pool | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| All cities | Model, adjusted | P 73% R 85% · TP 113 FP 41 FN 20 | P 67% R 51% · TP 20 FP 10 FN 19 | P n/a R n/a · TP 0 FP 0 FN 0 | P 79% R 72% · TP 104 FP 28 FN 40 | P 75% R 75% · TP 237 FP 79 FN 79 |
| All cities | Model, > 200 | P 86% R 71% · TP 94 FP 15 FN 39 | P 67% R 41% · TP 16 FP 8 FN 23 | P n/a R n/a · TP 0 FP 0 FN 0 | P 82% R 72% · TP 104 FP 23 FN 40 | P 82% R 68% · TP 214 FP 46 FN 102 |
| All cities | Persistence, adjusted | P 71% R 73% · TP 97 FP 40 FN 36 | P 53% R 62% · TP 24 FP 21 FN 15 | P n/a R n/a · TP 0 FP 0 FN 0 | P 71% R 78% · TP 113 FP 47 FN 31 | P 68% R 74% · TP 234 FP 108 FN 82 |
| All cities | Persistence, > 200 | P 71% R 73% · TP 97 FP 40 FN 36 | P 59% R 59% · TP 23 FP 16 FN 16 | P n/a R n/a · TP 0 FP 0 FN 0 | P 76% R 74% · TP 107 FP 34 FN 37 | P 72% R 72% · TP 227 FP 90 FN 89 |
| All except Delhi | Model, adjusted | P 67% R 79% · TP 64 FP 32 FN 17 | P 33% R 14% · TP 1 FP 2 FN 6 | P n/a R n/a · TP 0 FP 0 FN 0 | P 49% R 42% · TP 27 FP 28 FN 38 | P 60% R 60% · TP 92 FP 62 FN 61 |
| All except Delhi | Model, > 200 | P 82% R 60% · TP 49 FP 11 FN 32 | P 0% R 0% · TP 0 FP 1 FN 7 | P n/a R n/a · TP 0 FP 0 FN 0 | P 54% R 42% · TP 27 FP 23 FN 38 | P 68% R 50% · TP 76 FP 35 FN 77 |
| All except Delhi | Persistence, adjusted | P 63% R 65% · TP 53 FP 31 FN 28 | P 20% R 29% · TP 2 FP 8 FN 5 | P n/a R n/a · TP 0 FP 0 FN 0 | P 43% R 54% · TP 35 FP 46 FN 30 | P 51% R 59% · TP 90 FP 85 FN 63 |
| All except Delhi | Persistence, > 200 | P 63% R 65% · TP 53 FP 31 FN 28 | P 29% R 29% · TP 2 FP 5 FN 5 | P n/a R n/a · TP 0 FP 0 FN 0 | P 46% R 45% · TP 29 FP 34 FN 36 | P 55% R 55% · TP 84 FP 70 FN 69 |

### New Alert days caught / total (all folds), Delhi vs the other 9 cities
| Who | Delhi | Other 9 cities | All cities |
|---|---:|---:|---:|
| Model, adjusted | 6 / 20 | 18 / 69 | 24 / 89 |
| Model, > 200 | 4 / 20 | 10 / 69 | 14 / 89 |
| Persistence, adjusted | 1 / 20 | 6 / 69 | 7 / 89 |
| Persistence, > 200 | 0 / 20 | 0 / 69 | 0 / 89 |
| 7-day mean, > 200 | 4 / 20 | 8 / 69 | 12 / 89 |

### Alert per city, all folds, both cutoffs (P/R only with >= 20 actual Alert days)
| City | Model, adjusted | Model, > 200 | Persistence, adjusted | Persistence, > 200 |
|---|---|---|---|---|
| Jaipur | P 50% R 48% · TP 12 FP 12 FN 13 | P 59% R 40% · TP 10 FP 7 FN 15 | P 41% R 48% · TP 12 FP 17 FN 13 | P 46% R 48% · TP 12 FP 14 FN 13 |
| Delhi | P 90% R 89% · TP 145 FP 17 FN 18 | P 93% R 85% · TP 138 FP 11 FN 25 | P 86% R 88% · TP 144 FP 23 FN 19 | P 88% R 88% · TP 143 FP 20 FN 20 |
| Mumbai | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 2 FN 1 | too few (1 d) · TP 0 FP 1 FN 1 |
| Kolkata | P 59% R 63% · TP 17 FP 12 FN 10 | P 64% R 59% · TP 16 FP 9 FN 11 | P 53% R 70% · TP 19 FP 17 FN 8 | P 56% R 56% · TP 15 FP 12 FN 12 |
| Chennai | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 1 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Bengaluru | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Lucknow | P 55% R 46% · TP 16 FP 13 FN 19 | P 59% R 29% · TP 10 FP 7 FN 25 | P 45% R 49% · TP 17 FP 21 FN 18 | P 49% R 49% · TP 17 FP 18 FN 18 |
| Patna | P 67% R 87% · TP 46 FP 23 FN 7 | P 77% R 75% · TP 40 FP 12 FN 13 | P 70% R 75% · TP 40 FP 17 FN 13 | P 72% R 74% · TP 39 FP 15 FN 14 |
| Ahmedabad | too few (12 d) · TP 1 FP 2 FN 11 | too few (12 d) · TP 0 FP 0 FN 12 | too few (12 d) · TP 2 FP 10 FN 10 | too few (12 d) · TP 1 FP 10 FN 11 |

### Final Alert cutoff from all four folds' out-of-fold predictions (same rule): **195**
These rows were used to choose it, so the numbers below are in-sample for the cutoff, not a test:
- All cities: P 79% R 72% · TP 227 FP 61 FN 89
- All except Delhi: P 64% R 55% · TP 84 FP 48 FN 69
- Persistence, same rule on the same rows: cutoff **200** -> All cities: P 72% R 72% · TP 227 FP 90 FN 89; All except Delhi: P 55% R 55% · TP 84 FP 70 FN 69

## 95% interval for MAE improvement over persistence (persistence MAE - model MAE; > 0 means the model is better)
- xgboost | change | shared | weather: +2.06 [+1.51, +2.60]
- Weather effect for xgboost | change | shared: MAE without weather - MAE with weather = +1.59 [+1.10, +2.06]

## Success criteria for the recommended setup: xgboost | change | shared | weather
| # | Criterion | Result | Verdict |
|---|---|---|---|
| 1 | Average city MAE < 16.3 | 14.27 | **PASS** |
| 2 | Beats persistence MAE in >= 7 of 10 cities | 10/10 | **PASS** |
| 3a | Excl. Delhi, Alert P >= 55% and R > 55% (predicted > 200) | P 68% R 50% · TP 76 FP 35 FN 77 | **FAIL** |
| 3b | Same, adjusted cutoff | P 60% R 60% · TP 92 FP 62 FN 61 | **PASS** |
| 4a | New Alert days caught > 12 of 89 (predicted > 200) | 14 | **PASS** |
| 4b | Same, adjusted cutoff | 24 | **PASS** |

## Every setting tried (average-city MAE)
| Setup | Setting | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds | Error |
|---|---|---:|---:|---:|---:|---:|---|
| ridge | direct | shared | weather | {'alpha': 0.01} | 19.25 | 14.13 | 9.51 | 18.88 | 15.40 |  |
| ridge | direct | shared | weather | {'alpha': 0.1} | 19.25 | 14.13 | 9.51 | 18.88 | 15.40 |  |
| ridge | direct | shared | weather | {'alpha': 1} | 19.25 | 14.13 | 9.50 | 18.88 | 15.40 |  |
| ridge | direct | shared | weather | {'alpha': 10} | 19.25 | 14.11 | 9.47 | 18.88 | 15.39 |  |
| ridge | direct | shared | weather | {'alpha': 100} | 19.36 | 14.08 | 9.30 | 18.95 | 15.38 |  |
| ridge | direct | shared | weather | {'alpha': 1000} | 20.45 | 14.49 | 9.12 | 19.89 | 15.94 |  |
| ridge | direct | shared | no weather | {'alpha': 0.01} | 20.62 | 13.99 | 9.35 | 19.88 | 15.91 |  |
| ridge | direct | shared | no weather | {'alpha': 0.1} | 20.62 | 13.99 | 9.35 | 19.88 | 15.91 |  |
| ridge | direct | shared | no weather | {'alpha': 1} | 20.62 | 13.99 | 9.34 | 19.88 | 15.91 |  |
| ridge | direct | shared | no weather | {'alpha': 10} | 20.62 | 13.99 | 9.30 | 19.90 | 15.90 |  |
| ridge | direct | shared | no weather | {'alpha': 100} | 20.66 | 14.02 | 9.02 | 20.01 | 15.88 |  |
| ridge | direct | shared | no weather | {'alpha': 1000} | 21.43 | 14.77 | 9.01 | 21.05 | 16.51 |  |
| ridge | direct | per_city | weather | {'alpha': 0.01} | 18.56 | 13.67 | 9.47 | 18.75 | 15.08 |  |
| ridge | direct | per_city | weather | {'alpha': 0.1} | 18.55 | 13.67 | 9.47 | 18.75 | 15.08 |  |
| ridge | direct | per_city | weather | {'alpha': 1} | 18.53 | 13.64 | 9.46 | 18.75 | 15.06 |  |
| ridge | direct | per_city | weather | {'alpha': 10} | 18.49 | 13.48 | 9.40 | 18.70 | 14.98 |  |
| ridge | direct | per_city | weather | {'alpha': 100} | 19.21 | 13.52 | 9.22 | 19.23 | 15.26 |  |
| ridge | direct | per_city | weather | {'alpha': 1000} | 23.00 | 16.47 | 13.42 | 24.69 | 19.36 |  |
| ridge | direct | per_city | no weather | {'alpha': 0.01} | 20.69 | 14.03 | 9.23 | 20.20 | 15.99 |  |
| ridge | direct | per_city | no weather | {'alpha': 0.1} | 20.69 | 14.03 | 9.24 | 20.20 | 15.99 |  |
| ridge | direct | per_city | no weather | {'alpha': 1} | 20.66 | 14.03 | 9.24 | 20.20 | 15.99 |  |
| ridge | direct | per_city | no weather | {'alpha': 10} | 20.57 | 14.06 | 9.22 | 20.22 | 15.97 |  |
| ridge | direct | per_city | no weather | {'alpha': 100} | 20.88 | 14.57 | 9.55 | 20.86 | 16.42 |  |
| ridge | direct | per_city | no weather | {'alpha': 1000} | 23.99 | 18.25 | 16.06 | 26.34 | 21.14 |  |
| ridge | change | shared | weather | {'alpha': 0.01} | 18.96 | 14.13 | 9.51 | 18.88 | 15.34 |  |
| ridge | change | shared | weather | {'alpha': 0.1} | 18.96 | 14.13 | 9.51 | 18.88 | 15.34 |  |
| ridge | change | shared | weather | {'alpha': 1} | 18.96 | 14.13 | 9.50 | 18.88 | 15.33 |  |
| ridge | change | shared | weather | {'alpha': 10} | 18.97 | 14.10 | 9.47 | 18.87 | 15.32 |  |
| ridge | change | shared | weather | {'alpha': 100} | 19.01 | 13.99 | 9.28 | 18.83 | 15.24 |  |
| ridge | change | shared | weather | {'alpha': 1000} | 19.41 | 13.84 | 8.93 | 18.83 | 15.21 |  |
| ridge | change | shared | no weather | {'alpha': 0.01} | 20.35 | 13.99 | 9.35 | 19.88 | 15.85 |  |
| ridge | change | shared | no weather | {'alpha': 0.1} | 20.35 | 13.99 | 9.35 | 19.88 | 15.85 |  |
| ridge | change | shared | no weather | {'alpha': 1} | 20.35 | 13.99 | 9.34 | 19.88 | 15.85 |  |
| ridge | change | shared | no weather | {'alpha': 10} | 20.36 | 13.96 | 9.29 | 19.87 | 15.83 |  |
| ridge | change | shared | no weather | {'alpha': 100} | 20.42 | 13.88 | 9.04 | 19.80 | 15.74 |  |
| ridge | change | shared | no weather | {'alpha': 1000} | 20.69 | 13.94 | 8.91 | 19.69 | 15.76 |  |
| ridge | change | per_city | weather | {'alpha': 0.01} | 18.38 | 13.67 | 9.47 | 18.75 | 15.04 |  |
| ridge | change | per_city | weather | {'alpha': 0.1} | 18.37 | 13.67 | 9.47 | 18.75 | 15.03 |  |
| ridge | change | per_city | weather | {'alpha': 1} | 18.34 | 13.64 | 9.46 | 18.74 | 15.01 |  |
| ridge | change | per_city | weather | {'alpha': 10} | 18.19 | 13.46 | 9.37 | 18.61 | 14.88 |  |
| ridge | change | per_city | weather | {'alpha': 100} | 18.29 | 13.13 | 9.01 | 18.29 | 14.64 |  |
| ridge | change | per_city | weather | {'alpha': 1000} | 20.03 | 13.52 | 8.43 | 18.95 | 15.18 |  |
| ridge | change | per_city | no weather | {'alpha': 0.01} | 20.50 | 14.03 | 9.23 | 20.20 | 15.95 |  |
| ridge | change | per_city | no weather | {'alpha': 0.1} | 20.50 | 14.03 | 9.23 | 20.20 | 15.95 |  |
| ridge | change | per_city | no weather | {'alpha': 1} | 20.48 | 14.02 | 9.23 | 20.19 | 15.94 |  |
| ridge | change | per_city | no weather | {'alpha': 10} | 20.39 | 13.97 | 9.22 | 20.12 | 15.88 |  |
| ridge | change | per_city | no weather | {'alpha': 100} | 20.40 | 13.90 | 9.23 | 19.80 | 15.79 |  |
| ridge | change | per_city | no weather | {'alpha': 1000} | 20.99 | 14.23 | 9.28 | 19.83 | 16.03 |  |
| xgboost | direct | shared | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 19.56 | 13.83 | 8.54 | 19.91 | 15.42 |  |
| xgboost | direct | shared | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 18.76 | 13.51 | 8.01 | 18.92 | 14.76 |  |
| xgboost | direct | shared | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 18.82 | 13.82 | 7.98 | 19.26 | 14.93 |  |
| xgboost | direct | shared | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 18.83 | 13.77 | 7.97 | 19.09 | 14.87 |  |
| xgboost | direct | shared | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 19.15 | 13.41 | 8.02 | 19.33 | 14.94 |  |
| xgboost | direct | shared | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 18.55 | 13.21 | 7.82 | 18.84 | 14.56 |  |
| xgboost | direct | shared | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 18.72 | 13.27 | 7.84 | 19.15 | 14.70 |  |
| xgboost | direct | shared | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 18.86 | 13.23 | 7.99 | 19.64 | 14.89 |  |
| xgboost | direct | shared | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 18.69 | 13.14 | 7.87 | 19.15 | 14.67 |  |
| xgboost | direct | shared | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 18.24 | 13.07 | 7.81 | 19.21 | 14.55 |  |
| xgboost | direct | shared | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 18.55 | 13.28 | 7.94 | 19.45 | 14.77 |  |
| xgboost | direct | shared | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 18.57 | 13.75 | 8.06 | 20.15 | 15.10 |  |
| xgboost | direct | shared | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 20.87 | 14.36 | 9.05 | 20.50 | 16.15 |  |
| xgboost | direct | shared | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 21.06 | 14.18 | 8.82 | 20.28 | 16.04 |  |
| xgboost | direct | shared | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 21.29 | 14.33 | 8.87 | 20.52 | 16.20 |  |
| xgboost | direct | shared | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 21.89 | 14.27 | 8.89 | 20.96 | 16.45 |  |
| xgboost | direct | shared | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 20.91 | 14.23 | 8.89 | 20.33 | 16.04 |  |
| xgboost | direct | shared | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 21.32 | 14.21 | 8.77 | 20.53 | 16.16 |  |
| xgboost | direct | shared | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 21.59 | 14.41 | 8.76 | 20.75 | 16.33 |  |
| xgboost | direct | shared | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 22.22 | 14.61 | 8.84 | 21.89 | 16.84 |  |
| xgboost | direct | shared | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 21.02 | 14.28 | 8.75 | 20.68 | 16.14 |  |
| xgboost | direct | shared | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 21.52 | 14.59 | 8.69 | 21.57 | 16.54 |  |
| xgboost | direct | shared | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 21.92 | 14.79 | 8.67 | 21.69 | 16.72 |  |
| xgboost | direct | shared | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 22.50 | 15.70 | 8.85 | 23.12 | 17.49 |  |
| xgboost | direct | per_city | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 18.73 | 13.57 | 9.41 | 20.31 | 15.47 |  |
| xgboost | direct | per_city | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 18.43 | 13.90 | 8.96 | 20.59 | 15.44 |  |
| xgboost | direct | per_city | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 19.11 | 14.19 | 9.20 | 20.99 | 15.84 |  |
| xgboost | direct | per_city | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 19.65 | 14.91 | 9.66 | 21.82 | 16.48 |  |
| xgboost | direct | per_city | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 18.69 | 13.67 | 9.12 | 19.98 | 15.33 |  |
| xgboost | direct | per_city | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 18.70 | 13.90 | 9.16 | 20.37 | 15.50 |  |
| xgboost | direct | per_city | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 18.72 | 14.28 | 9.38 | 20.69 | 15.74 |  |
| xgboost | direct | per_city | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 19.19 | 14.79 | 9.90 | 21.68 | 16.37 |  |
| xgboost | direct | per_city | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 19.06 | 14.16 | 8.99 | 20.17 | 15.56 |  |
| xgboost | direct | per_city | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 19.16 | 14.36 | 9.16 | 20.45 | 15.75 |  |
| xgboost | direct | per_city | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 19.32 | 14.38 | 9.47 | 20.74 | 15.95 |  |
| xgboost | direct | per_city | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 19.43 | 14.48 | 9.66 | 20.86 | 16.08 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 21.12 | 14.89 | 9.51 | 21.60 | 16.74 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 21.98 | 15.23 | 9.22 | 22.31 | 17.14 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 22.26 | 15.34 | 9.47 | 23.08 | 17.49 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 23.60 | 16.93 | 9.95 | 24.76 | 18.76 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 21.73 | 15.47 | 9.23 | 22.29 | 17.13 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 22.78 | 16.11 | 9.21 | 23.56 | 17.87 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 22.72 | 16.36 | 9.53 | 24.17 | 18.15 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 23.80 | 17.69 | 10.23 | 26.10 | 19.41 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 22.36 | 16.58 | 9.34 | 23.57 | 17.92 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 23.34 | 17.44 | 9.57 | 24.80 | 18.74 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 23.34 | 17.67 | 9.99 | 25.53 | 19.09 |  |
| xgboost | direct | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 23.77 | 18.48 | 10.72 | 26.31 | 19.78 |  |
| xgboost | change | shared | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 19.15 | 13.74 | 8.61 | 18.76 | 15.03 |  |
| xgboost | change | shared | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 18.58 | 13.39 | 8.16 | 18.42 | 14.60 |  |
| xgboost | change | shared | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 18.34 | 13.45 | 8.23 | 18.44 | 14.58 |  |
| xgboost | change | shared | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 18.14 | 13.38 | 8.02 | 18.58 | 14.49 |  |
| xgboost | change | shared | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 18.64 | 13.49 | 8.42 | 18.50 | 14.72 |  |
| xgboost | change | shared | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 18.19 | 13.27 | 7.95 | 18.43 | 14.42 |  |
| xgboost | change | shared | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 18.15 | 13.29 | 7.99 | 18.45 | 14.43 |  |
| xgboost | change | shared | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 17.86 | 13.24 | 7.87 | 19.40 | 14.56 |  |
| xgboost | change | shared | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 18.17 | 13.18 | 8.01 | 18.29 | 14.37 |  |
| xgboost | change | shared | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 17.77 | 13.10 | 7.73 | 18.60 | 14.27 |  |
| xgboost | change | shared | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 18.06 | 13.21 | 7.74 | 18.86 | 14.43 |  |
| xgboost | change | shared | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 18.13 | 13.49 | 8.03 | 19.65 | 14.79 |  |
| xgboost | change | shared | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 20.87 | 14.21 | 9.13 | 19.77 | 15.95 |  |
| xgboost | change | shared | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 20.94 | 14.09 | 9.04 | 19.77 | 15.91 |  |
| xgboost | change | shared | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 20.88 | 14.08 | 8.98 | 19.94 | 15.92 |  |
| xgboost | change | shared | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 21.50 | 14.14 | 8.93 | 20.70 | 16.26 |  |
| xgboost | change | shared | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 20.84 | 14.08 | 9.04 | 19.67 | 15.86 |  |
| xgboost | change | shared | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 21.09 | 14.06 | 8.92 | 20.18 | 16.01 |  |
| xgboost | change | shared | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 21.19 | 14.17 | 8.87 | 20.22 | 16.06 |  |
| xgboost | change | shared | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 21.84 | 14.63 | 8.87 | 21.71 | 16.71 |  |
| xgboost | change | shared | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 20.98 | 14.16 | 8.81 | 20.08 | 15.96 |  |
| xgboost | change | shared | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 21.25 | 14.46 | 8.70 | 21.21 | 16.36 |  |
| xgboost | change | shared | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 21.30 | 14.63 | 8.63 | 21.67 | 16.51 |  |
| xgboost | change | shared | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 22.04 | 15.37 | 8.91 | 23.16 | 17.32 |  |
| xgboost | change | per_city | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 18.02 | 13.52 | 8.76 | 18.57 | 14.68 |  |
| xgboost | change | per_city | weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 17.92 | 13.60 | 8.62 | 19.02 | 14.76 |  |
| xgboost | change | per_city | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 18.27 | 13.69 | 8.74 | 19.16 | 14.93 |  |
| xgboost | change | per_city | weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 18.81 | 14.23 | 9.01 | 20.39 | 15.58 |  |
| xgboost | change | per_city | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 17.84 | 13.46 | 8.44 | 18.53 | 14.53 |  |
| xgboost | change | per_city | weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 17.85 | 13.67 | 8.36 | 19.25 | 14.75 |  |
| xgboost | change | per_city | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 18.55 | 13.93 | 8.79 | 19.49 | 15.16 |  |
| xgboost | change | per_city | weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 18.83 | 14.44 | 9.31 | 20.36 | 15.70 |  |
| xgboost | change | per_city | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 17.88 | 13.47 | 8.34 | 18.73 | 14.57 |  |
| xgboost | change | per_city | weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 18.07 | 13.78 | 8.50 | 19.31 | 14.88 |  |
| xgboost | change | per_city | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 18.83 | 14.06 | 9.00 | 19.93 | 15.42 |  |
| xgboost | change | per_city | weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 18.93 | 14.24 | 9.16 | 20.06 | 15.56 |  |
| xgboost | change | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 150} | 20.71 | 14.16 | 9.20 | 20.52 | 16.10 |  |
| xgboost | change | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.03, 'n_estimators': 400} | 21.50 | 14.46 | 9.06 | 21.88 | 16.68 |  |
| xgboost | change | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 150} | 21.83 | 14.53 | 9.26 | 22.41 | 16.96 |  |
| xgboost | change | per_city | no weather | {'max_depth': 2, 'learning_rate': 0.1, 'n_estimators': 400} | 23.31 | 16.11 | 9.63 | 24.45 | 18.33 |  |
| xgboost | change | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 150} | 21.00 | 14.30 | 9.03 | 21.15 | 16.32 |  |
| xgboost | change | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.03, 'n_estimators': 400} | 22.07 | 15.10 | 9.03 | 22.80 | 17.20 |  |
| xgboost | change | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 150} | 22.60 | 15.31 | 9.32 | 23.51 | 17.64 |  |
| xgboost | change | per_city | no weather | {'max_depth': 3, 'learning_rate': 0.1, 'n_estimators': 400} | 23.77 | 16.60 | 9.99 | 25.35 | 18.88 |  |
| xgboost | change | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 150} | 21.38 | 14.99 | 8.92 | 22.12 | 16.81 |  |
| xgboost | change | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400} | 22.55 | 16.20 | 9.30 | 23.80 | 17.92 |  |
| xgboost | change | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 150} | 23.11 | 16.59 | 9.56 | 24.17 | 18.31 |  |
| xgboost | change | per_city | no weather | {'max_depth': 5, 'learning_rate': 0.1, 'n_estimators': 400} | 23.68 | 17.42 | 10.24 | 25.02 | 19.04 |  |
