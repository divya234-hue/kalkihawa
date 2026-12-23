# Phase 3B: seed stability and the 10-seed average model (xgboost | change | shared | weather, {'max_depth': 5, 'learning_rate': 0.03, 'n_estimators': 400})

- Decided before looking at these results: the final model is the mean of 10 models (seeds 42..51) because of stability, whatever the fold scores. No best seed is picked; features, settings and test criteria are unchanged.
- Check: seed 42 here reproduces the Phase 3A predictions, max difference 0.000000

## 1. Spread of each prediction across the 10 seeds (max - min, AQI points)
- Rows: 3630. Median 4.13, 95th percentile 13.02, max 32.47
- Largest spread: Patna 2025-01-04 (actual 245, today 298), seed predictions 278 .. 311
- |average model - seed 42|: median 0.80, 95th percentile 4.20, max 14.34

## 2. Results per seed (all folds)
| Seed | Avg-city MAE | Alert excl. Delhi, > 200 | Alert excl. Delhi, > 195 | Alert all cities, > 195 | New Alert caught (> 195) |
|---|---:|---|---|---|---:|
| 42 | 14.27 | P 68% R 50% · TP 76 FP 35 FN 77 | P 64% R 55% · TP 84 FP 48 FN 69 | P 79% R 72% · TP 227 FP 61 FN 89 | 18 / 89 |
| 43 | 14.28 | P 65% R 46% · TP 70 FP 38 FN 83 | P 62% R 52% · TP 80 FP 49 FN 73 | P 78% R 70% · TP 222 FP 64 FN 94 | 18 / 89 |
| 44 | 14.30 | P 66% R 48% · TP 73 FP 37 FN 80 | P 63% R 54% · TP 82 FP 48 FN 71 | P 78% R 71% · TP 223 FP 63 FN 93 | 18 / 89 |
| 45 | 14.31 | P 68% R 49% · TP 75 FP 36 FN 78 | P 60% R 54% · TP 82 FP 54 FN 71 | P 76% R 70% · TP 222 FP 69 FN 94 | 19 / 89 |
| 46 | 14.29 | P 69% R 49% · TP 75 FP 34 FN 78 | P 64% R 54% · TP 83 FP 47 FN 70 | P 79% R 71% · TP 224 FP 61 FN 92 | 20 / 89 |
| 47 | 14.27 | P 66% R 46% · TP 71 FP 36 FN 82 | P 62% R 52% · TP 80 FP 49 FN 73 | P 77% R 70% · TP 220 FP 64 FN 96 | 18 / 89 |
| 48 | 14.30 | P 66% R 48% · TP 73 FP 37 FN 80 | P 65% R 56% · TP 85 FP 45 FN 68 | P 79% R 72% · TP 226 FP 59 FN 90 | 20 / 89 |
| 49 | 14.29 | P 66% R 48% · TP 73 FP 38 FN 80 | P 65% R 55% · TP 84 FP 45 FN 69 | P 79% R 72% · TP 227 FP 59 FN 89 | 19 / 89 |
| 50 | 14.33 | P 67% R 49% · TP 75 FP 37 FN 78 | P 61% R 54% · TP 82 FP 52 FN 71 | P 77% R 70% · TP 222 FP 66 FN 94 | 19 / 89 |
| 51 | 14.23 | P 67% R 47% · TP 72 FP 35 FN 81 | P 64% R 54% · TP 83 FP 47 FN 70 | P 78% R 71% · TP 223 FP 62 FN 93 | 20 / 89 |
| **average of 10** | 14.23 | P 69% R 48% · TP 74 FP 34 FN 79 | P 64% R 54% · TP 83 FP 47 FN 70 | P 78% R 71% · TP 224 FP 62 FN 92 | 19 / 89 |

Range across the 10 single seeds (min .. max):
- Avg-city MAE 14.23 .. 14.33
- Excl. Delhi Alert at > 200: precision 65% .. 69%, recall 46% .. 50%
- Excl. Delhi Alert at > 195: precision 60% .. 65%, recall 52% .. 56%
- New Alert days caught at > 195: 18 .. 20

## 3. Alert cutoff (same rule: max F1 over 120..200, all cities pooled, ties -> higher)
- **Average model, from all four folds: 190** (single seed 42 was 195); persistence: **200**
- Per fold, chosen on the other folds: average model {'Fold 1': 190, 'Fold 2': 190, 'Fold 3': 190, 'Fold 4': 185}; seed 42 {'Fold 1': 185, 'Fold 2': 195, 'Fold 3': 195, 'Fold 4': 195}; persistence {'Fold 1': 200, 'Fold 2': 195, 'Fold 3': 200, 'Fold 4': 195}

## 4. Fold results: average model / old single seed / persistence
### MAE per city
| City | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---:|---:|---:|---:|---:|
| Jaipur | 22.5 / 22.5 / 25.0 | 19.3 / 19.7 / 21.5 | 9.5 / 9.8 / 11.1 | 23.8 / 24.2 / 26.2 | 18.7 / 19.0 / 20.9 |
| Delhi | 28.5 / 28.5 / 36.0 | 25.1 / 24.8 / 28.1 | 11.5 / 11.4 / 14.8 | 31.4 / 31.0 / 32.5 | 24.1 / 23.9 / 27.8 |
| Mumbai | 11.4 / 11.7 / 13.3 | 8.3 / 8.4 / 9.3 | 4.4 / 4.5 / 5.0 | 13.5 / 13.5 / 15.3 | 9.4 / 9.5 / 10.7 |
| Kolkata | 16.8 / 17.1 / 22.0 | 7.0 / 7.0 / 7.5 | 7.3 / 7.3 / 8.0 | 22.5 / 22.5 / 22.9 | 13.4 / 13.5 / 15.0 |
| Chennai | 14.8 / 15.0 / 14.7 | 10.5 / 10.6 / 11.7 | 9.2 / 8.9 / 10.4 | 19.6 / 19.7 / 21.2 | 13.5 / 13.5 / 14.5 |
| Bengaluru | 8.9 / 9.0 / 9.2 | 7.0 / 7.0 / 8.2 | 5.6 / 5.7 / 6.6 | 10.0 / 10.4 / 11.2 | 7.9 / 8.0 / 8.8 |
| Hyderabad | 6.8 / 6.8 / 6.8 | 7.0 / 6.9 / 7.4 | 4.8 / 4.6 / 5.8 | 8.1 / 8.2 / 8.8 | 6.7 / 6.6 / 7.2 |
| Lucknow | 20.5 / 20.3 / 25.3 | 17.1 / 17.4 / 17.3 | 6.7 / 6.9 / 8.7 | 20.9 / 21.0 / 24.9 | 16.3 / 16.4 / 19.0 |
| Patna | 27.9 / 27.5 / 35.9 | 16.6 / 16.6 / 20.0 | 10.6 / 10.6 / 12.6 | 19.7 / 19.5 / 21.4 | 18.6 / 18.4 / 22.3 |
| Ahmedabad | 19.4 / 19.3 / 27.1 | 12.6 / 12.6 / 14.9 | 7.8 / 7.7 / 8.8 | 15.8 / 16.0 / 18.0 | 13.8 / 13.8 / 17.1 |
| **Average across cities** | **17.74 / 17.77 / 21.52** | **13.05 / 13.10 / 14.58** | **7.73 / 7.73 / 9.18** | **18.54 / 18.60 / 20.22** | **14.23 / 14.27 / 16.33** |

### RMSE per city
| City | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---:|---:|---:|---:|---:|
| Jaipur | 29.8 / 29.8 / 33.0 | 25.4 / 25.8 / 30.7 | 12.8 / 13.0 / 14.6 | 30.7 / 30.7 / 34.8 | 25.6 / 25.8 / 29.3 |
| Delhi | 36.1 / 36.6 / 45.9 | 33.3 / 33.2 / 39.1 | 14.8 / 14.8 / 19.3 | 43.5 / 42.8 / 43.9 | 33.6 / 33.5 / 38.4 |
| Mumbai | 14.2 / 14.4 / 17.6 | 10.6 / 10.7 / 12.7 | 5.5 / 5.7 / 6.3 | 18.2 / 18.1 / 21.5 | 13.0 / 13.0 / 15.6 |
| Kolkata | 22.1 / 22.4 / 27.8 | 9.2 / 9.2 / 9.8 | 12.0 / 12.0 / 13.9 | 30.0 / 30.0 / 31.6 | 20.1 / 20.2 / 22.7 |
| Chennai | 19.3 / 19.5 / 20.2 | 14.2 / 14.4 / 16.5 | 11.4 / 11.3 / 13.4 | 25.0 / 25.2 / 27.6 | 18.2 / 18.4 / 20.1 |
| Bengaluru | 11.9 / 12.0 / 12.6 | 9.7 / 9.7 / 11.2 | 7.1 / 7.2 / 8.5 | 13.3 / 13.6 / 15.0 | 10.8 / 10.9 / 12.1 |
| Hyderabad | 8.8 / 8.8 / 8.8 | 9.0 / 9.0 / 9.8 | 7.2 / 7.0 / 8.2 | 10.7 / 10.8 / 12.2 | 9.0 / 9.0 / 9.9 |
| Lucknow | 26.6 / 26.6 / 32.3 | 22.3 / 22.6 / 22.7 | 9.2 / 9.3 / 12.2 | 29.1 / 29.3 / 34.5 | 23.1 / 23.2 / 26.9 |
| Patna | 35.6 / 35.3 / 44.9 | 22.2 / 22.3 / 28.3 | 13.8 / 13.9 / 16.9 | 26.8 / 26.7 / 28.8 | 25.7 / 25.6 / 31.2 |
| Ahmedabad | 23.7 / 23.3 / 34.1 | 18.0 / 17.9 / 20.8 | 9.8 / 9.7 / 11.2 | 20.5 / 20.7 / 22.3 | 18.6 / 18.6 / 23.4 |
| **Average across cities** | **22.82 / 22.86 / 27.73** | **17.38 / 17.47 / 20.16** | **10.37 / 10.39 / 12.44** | **24.77 / 24.79 / 27.21** | **19.77 / 19.81 / 22.95** |

- Average of 10: beats persistence in 10/10 cities (all folds); loses in 2 of 50 city-periods: Chennai Fold 1, Hyderabad Fold 1
- Seed 42 (old): beats persistence in 10/10 cities (all folds); loses in 3 of 50 city-periods: Chennai Fold 1, Hyderabad Fold 1, Lucknow Fold 2
- Average of 10: MAE improvement over persistence +2.10, 95% interval [+1.54, +2.65]
- Seed 42 (old): MAE improvement over persistence +2.06, 95% interval [+1.51, +2.60]

### Alert (AQI > 200), pooled. Per-fold cutoffs are chosen on the other folds.
| Pool | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| All cities | Average, per-fold cutoff | P 77% R 80% · TP 107 FP 32 FN 26 | P 62% R 51% · TP 20 FP 12 FN 19 | P n/a R n/a · TP 0 FP 0 FN 0 | P 68% R 80% · TP 115 FP 53 FN 29 | P 71% R 77% · TP 242 FP 97 FN 74 |
| All cities | Average, > 200 | P 85% R 71% · TP 94 FP 16 FN 39 | P 68% R 44% · TP 17 FP 8 FN 22 | P n/a R n/a · TP 0 FP 0 FN 0 | P 82% R 72% · TP 103 FP 22 FN 41 | P 82% R 68% · TP 214 FP 46 FN 102 |
| All cities | Seed 42, per-fold cutoff | P 73% R 85% · TP 113 FP 41 FN 20 | P 67% R 51% · TP 20 FP 10 FN 19 | P n/a R n/a · TP 0 FP 0 FN 0 | P 79% R 72% · TP 104 FP 28 FN 40 | P 75% R 75% · TP 237 FP 79 FN 79 |
| All cities | Seed 42, > 200 | P 86% R 71% · TP 94 FP 15 FN 39 | P 67% R 41% · TP 16 FP 8 FN 23 | P n/a R n/a · TP 0 FP 0 FN 0 | P 82% R 72% · TP 104 FP 23 FN 40 | P 82% R 68% · TP 214 FP 46 FN 102 |
| All cities | Persistence, per-fold cutoff | P 71% R 73% · TP 97 FP 40 FN 36 | P 53% R 62% · TP 24 FP 21 FN 15 | P n/a R n/a · TP 0 FP 0 FN 0 | P 71% R 78% · TP 113 FP 47 FN 31 | P 68% R 74% · TP 234 FP 108 FN 82 |
| All cities | Persistence, > 200 | P 71% R 73% · TP 97 FP 40 FN 36 | P 59% R 59% · TP 23 FP 16 FN 16 | P n/a R n/a · TP 0 FP 0 FN 0 | P 76% R 74% · TP 107 FP 34 FN 37 | P 72% R 72% · TP 227 FP 90 FN 89 |
| All except Delhi | Average, per-fold cutoff | P 70% R 73% · TP 59 FP 25 FN 22 | P 25% R 14% · TP 1 FP 3 FN 6 | P n/a R n/a · TP 0 FP 0 FN 0 | P 42% R 57% · TP 37 FP 52 FN 28 | P 55% R 63% · TP 97 FP 80 FN 56 |
| All except Delhi | Average, > 200 | P 81% R 59% · TP 48 FP 11 FN 33 | P 0% R 0% · TP 0 FP 1 FN 7 | P n/a R n/a · TP 0 FP 0 FN 0 | P 54% R 40% · TP 26 FP 22 FN 39 | P 69% R 48% · TP 74 FP 34 FN 79 |
| All except Delhi | Seed 42, per-fold cutoff | P 67% R 79% · TP 64 FP 32 FN 17 | P 33% R 14% · TP 1 FP 2 FN 6 | P n/a R n/a · TP 0 FP 0 FN 0 | P 49% R 42% · TP 27 FP 28 FN 38 | P 60% R 60% · TP 92 FP 62 FN 61 |
| All except Delhi | Seed 42, > 200 | P 82% R 60% · TP 49 FP 11 FN 32 | P 0% R 0% · TP 0 FP 1 FN 7 | P n/a R n/a · TP 0 FP 0 FN 0 | P 54% R 42% · TP 27 FP 23 FN 38 | P 68% R 50% · TP 76 FP 35 FN 77 |
| All except Delhi | Persistence, per-fold cutoff | P 63% R 65% · TP 53 FP 31 FN 28 | P 20% R 29% · TP 2 FP 8 FN 5 | P n/a R n/a · TP 0 FP 0 FN 0 | P 43% R 54% · TP 35 FP 46 FN 30 | P 51% R 59% · TP 90 FP 85 FN 63 |
| All except Delhi | Persistence, > 200 | P 63% R 65% · TP 53 FP 31 FN 28 | P 29% R 29% · TP 2 FP 5 FN 5 | P n/a R n/a · TP 0 FP 0 FN 0 | P 46% R 45% · TP 29 FP 34 FN 36 | P 55% R 55% · TP 84 FP 70 FN 69 |

### Caution (AQI > 100), pooled, predicted > 100
| Pool | Who | Fold 1 | Fold 2 | Fold 3 | Fold 4 | All folds |
|---|---|---|---|---|---|---|
| All cities | Average of 10 | P 88% R 93% · TP 558 FP 75 FN 43 | P 86% R 88% · TP 276 FP 44 FN 38 | P 70% R 48% · TP 26 FP 11 FN 28 | P 95% R 92% · TP 594 FP 34 FN 50 | P 90% R 90% · TP 1454 FP 164 FN 159 |
| All cities | Seed 42 (old) | P 88% R 93% · TP 557 FP 73 FN 44 | P 86% R 88% · TP 276 FP 46 FN 38 | P 68% R 52% · TP 28 FP 13 FN 26 | P 94% R 93% · TP 596 FP 35 FN 48 | P 90% R 90% · TP 1457 FP 167 FN 156 |
| All cities | Persistence | P 91% R 91% · TP 546 FP 55 FN 55 | P 84% R 86% · TP 270 FP 51 FN 44 | P 51% R 50% · TP 27 FP 26 FN 27 | P 92% R 91% · TP 587 FP 48 FN 57 | P 89% R 89% · TP 1430 FP 180 FN 183 |
| All except Delhi | Average of 10 | P 86% R 92% · TP 472 FP 74 FN 43 | P 83% R 85% · TP 199 FP 40 FN 35 | P 50% R 33% · TP 8 FP 8 FN 16 | P 94% R 91% · TP 507 FP 33 FN 49 | P 88% R 89% · TP 1186 FP 155 FN 143 |
| All except Delhi | Seed 42 (old) | P 87% R 91% · TP 471 FP 72 FN 44 | P 83% R 85% · TP 199 FP 42 FN 35 | P 47% R 33% · TP 8 FP 9 FN 16 | P 94% R 91% · TP 508 FP 34 FN 48 | P 88% R 89% · TP 1186 FP 157 FN 143 |
| All except Delhi | Persistence | P 90% R 90% · TP 461 FP 54 FN 54 | P 80% R 82% · TP 192 FP 48 FN 42 | P 33% R 33% · TP 8 FP 16 FN 16 | P 92% R 90% · TP 501 FP 46 FN 55 | P 88% R 87% · TP 1162 FP 164 FN 167 |

### Alert per city, all folds (P/R only with >= 20 actual Alert days)
| City | Average, per-fold cutoff | Average, > 200 | Seed 42, per-fold cutoff | Seed 42, > 200 | Persistence, per-fold cutoff | Persistence, > 200 |
|---|---|---|---|---|---|---|
| Jaipur | P 43% R 48% · TP 12 FP 16 FN 13 | P 59% R 40% · TP 10 FP 7 FN 15 | P 50% R 48% · TP 12 FP 12 FN 13 | P 59% R 40% · TP 10 FP 7 FN 15 | P 41% R 48% · TP 12 FP 17 FN 13 | P 46% R 48% · TP 12 FP 14 FN 13 |
| Delhi | P 90% R 89% · TP 145 FP 17 FN 18 | P 92% R 86% · TP 140 FP 12 FN 23 | P 90% R 89% · TP 145 FP 17 FN 18 | P 93% R 85% · TP 138 FP 11 FN 25 | P 86% R 88% · TP 144 FP 23 FN 19 | P 88% R 88% · TP 143 FP 20 FN 20 |
| Mumbai | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 0 FN 1 | too few (1 d) · TP 0 FP 2 FN 1 | too few (1 d) · TP 0 FP 1 FN 1 |
| Kolkata | P 51% R 74% · TP 20 FP 19 FN 7 | P 64% R 59% · TP 16 FP 9 FN 11 | P 59% R 63% · TP 17 FP 12 FN 10 | P 64% R 59% · TP 16 FP 9 FN 11 | P 53% R 70% · TP 19 FP 17 FN 8 | P 56% R 56% · TP 15 FP 12 FN 12 |
| Chennai | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 1 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Bengaluru | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Hyderabad | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 | too few (0 d) · TP 0 FP 0 FN 0 |
| Lucknow | P 49% R 51% · TP 18 FP 19 FN 17 | P 62% R 29% · TP 10 FP 6 FN 25 | P 55% R 46% · TP 16 FP 13 FN 19 | P 59% R 29% · TP 10 FP 7 FN 25 | P 45% R 49% · TP 17 FP 21 FN 18 | P 49% R 49% · TP 17 FP 18 FN 18 |
| Patna | P 66% R 87% · TP 46 FP 24 FN 7 | P 76% R 72% · TP 38 FP 12 FN 15 | P 67% R 87% · TP 46 FP 23 FN 7 | P 77% R 75% · TP 40 FP 12 FN 13 | P 70% R 75% · TP 40 FP 17 FN 13 | P 72% R 74% · TP 39 FP 15 FN 14 |
| Ahmedabad | too few (12 d) · TP 1 FP 2 FN 11 | too few (12 d) · TP 0 FP 0 FN 12 | too few (12 d) · TP 1 FP 2 FN 11 | too few (12 d) · TP 0 FP 0 FN 12 | too few (12 d) · TP 2 FP 10 FN 10 | too few (12 d) · TP 1 FP 10 FN 11 |

### New Alert days caught / total (all folds)
| Who | Delhi | Other 9 cities | All cities |
|---|---:|---:|---:|
| Average, per-fold cutoff | 7 / 20 | 20 / 69 | 27 / 89 |
| Average, > 200 | 5 / 20 | 10 / 69 | 15 / 89 |
| Seed 42, per-fold cutoff | 6 / 20 | 18 / 69 | 24 / 89 |
| Seed 42, > 200 | 4 / 20 | 10 / 69 | 14 / 89 |
| Persistence, per-fold cutoff | 1 / 20 | 6 / 69 | 7 / 89 |
| Persistence, > 200 | 0 / 20 | 0 / 69 | 0 / 89 |
| 7-day mean, > 200 | 4 / 20 | 8 / 69 | 12 / 89 |

### Final cutoffs applied to all folds (in-sample for the cutoff: these rows chose it)
- All cities: average model > 190: P 75% R 75% · TP 238 FP 80 FN 78; seed 42 > 195: P 79% R 72% · TP 227 FP 61 FN 89; persistence > 200: P 72% R 72% · TP 227 FP 90 FN 89
- All except Delhi: average model > 190: P 59% R 61% · TP 94 FP 64 FN 59; seed 42 > 195: P 64% R 55% · TP 84 FP 48 FN 69; persistence > 200: P 55% R 55% · TP 84 FP 70 FN 69
