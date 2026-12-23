# Phase 3C: 2026 test vs 2025 folds (frozen 10-seed model)
- 2025 folds: 3630 rows (2025-01-03 → 2025-12-31), out-of-fold predictions (each fold trained only on earlier target dates).
- 2026 test: 3550 rows (2026-01-01 → 2026-12-23), trained on all target dates to 2025-12-31.
- Facts only. Where 2026 is worse, the table shows where (city, month). No causes are claimed.

## 1. MAE per city: model / persistence, and improvement (persistence − model)
| City | Folds 2025 | Gain 2025 | Test 2026 | Gain 2026 | 2026 worse? |
|---|---|---:|---|---:|---|
| Jaipur | 18.7 / 20.9 | +2.17 | 15.7 / 18.4 | +2.77 |  |
| Delhi | 24.1 / 27.8 | +3.67 | 23.5 / 30.9 | +7.38 |  |
| Mumbai | 9.4 / 10.7 | +1.31 | 9.3 / 9.8 | +0.50 | smaller gain |
| Kolkata | 13.4 / 15.0 | +1.69 | 12.3 / 14.7 | +2.43 |  |
| Chennai | 13.5 / 14.5 | +1.03 | 13.8 / 16.0 | +2.23 |  |
| Bengaluru | 7.9 / 8.8 | +0.88 | 8.5 / 9.9 | +1.39 |  |
| Hyderabad | 6.7 / 7.2 | +0.53 | 5.4 / 4.7 | -0.72 | **loses to persistence** |
| Lucknow | 16.3 / 19.0 | +2.72 | 16.9 / 20.8 | +3.98 |  |
| Patna | 18.6 / 22.3 | +3.72 | 13.9 / 16.7 | +2.72 | smaller gain |
| Ahmedabad | 13.8 / 17.1 | +3.25 | 12.4 / 15.2 | +2.85 | smaller gain |
| **Average** | 14.23 / 16.33 | +2.10 | 13.16 / 15.72 | +2.55 | |

## 2. Improvement over persistence by city and month (MAE points; negative = model loses)
Each cell: 2025 folds → 2026 test. **Bold** = model loses to persistence in 2026.
| City | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Jaipur | +2.6 → +7.6 | +3.8 → +1.7 | +1.2 → +0.8 | -1.2 → +3.8 | +7.0 → +1.3 | +0.7 → +3.0 | +1.8 → +2.7 | +0.6 → +0.5 | +2.6 → +3.0 | +4.1 → +3.1 | +3.8 → +2.0 | -0.8 → +3.9 |
| Delhi | +9.0 → +11.3 | +9.0 → +8.1 | +4.8 → +13.1 | +5.3 → +11.8 | +1.9 → +6.7 | +2.1 → +3.4 | +4.7 → +4.4 | **+6.2 → -0.4** | -1.2 → +1.7 | +5.3 → +9.0 | -5.4 → +1.2 | +3.0 → +21.5 |
| Mumbai | +2.5 → +4.8 | +2.3 → +1.3 | **+1.0 → -0.4** | +2.4 → +1.6 | **-0.3 → -1.0** | **+0.8 → -0.1** | +0.5 → +0.6 | **+0.7 → -0.0** | **+0.9 → -0.7** | **+1.6 → -2.7** | +2.5 → +2.0 | +1.1 → +1.0 |
| Kolkata | +5.6 → +8.6 | +5.6 → +4.7 | +4.5 → +0.3 | +0.1 → +0.8 | **+0.3 → -0.3** | +1.2 → +0.4 | -0.5 → +0.8 | +0.8 → +0.8 | +1.9 → +1.0 | **+1.0 → -2.1** | +1.9 → +7.2 | -1.6 → +8.7 |
| Chennai | +1.3 → +3.0 | -1.3 → +3.8 | -0.1 → +0.9 | +0.3 → +0.5 | +1.7 → +3.2 | +1.6 → +2.1 | **+1.2 → -0.1** | +1.9 → +1.5 | +0.6 → +0.9 | +5.0 → +2.8 | -0.1 → +5.7 | -0.1 → +2.6 |
| Bengaluru | -0.5 → +1.6 | **-0.2 → -0.1** | +1.4 → +1.0 | **+1.0 → -0.1** | +1.5 → +1.5 | +1.0 → +2.1 | -0.1 → +0.8 | +1.1 → +1.0 | +1.8 → +3.3 | +1.4 → +2.2 | +0.3 → +1.8 | +1.7 → +1.6 |
| Hyderabad | **+0.7 → -0.2** | -1.8 → +0.8 | +0.9 → +0.8 | **+1.9 → -1.2** | **-0.2 → -1.4** | -0.4 → +0.8 | **-0.0 → -0.6** | **+1.4 → -1.3** | **+1.8 → -0.7** | **+2.0 → -2.5** | **-0.8 → -2.3** | **+0.8 → -0.8** |
| Lucknow | +5.4 → +10.0 | +3.4 → +2.6 | +5.5 → +4.0 | -0.9 → +6.2 | +1.3 → +2.9 | +0.1 → +2.6 | +0.9 → +1.9 | +2.2 → +0.5 | +2.8 → +3.2 | +4.6 → +1.6 | +3.7 → +2.8 | +3.6 → +10.8 |
| Patna | +4.7 → +5.9 | +11.8 → +4.1 | +7.6 → +2.2 | +8.0 → +3.6 | +1.6 → +2.6 | **+0.7 → -0.2** | +0.1 → +0.7 | +0.8 → +2.5 | +5.2 → +3.3 | +2.4 → +0.8 | +0.5 → +5.9 | +2.2 → +0.6 |
| Ahmedabad | +9.8 → +6.5 | +7.4 → +6.0 | +6.2 → +5.1 | +1.2 → +0.8 | +1.9 → +0.5 | **+3.6 → -0.2** | +0.8 → +1.3 | +0.4 → +1.7 | +1.9 → +3.2 | +2.3 → +3.6 | +0.7 → +3.4 | +3.5 → +1.9 |

City-months where the model loses to persistence in 2026: **23 of 120**
- Per city: Hyderabad 9, Mumbai 6, Kolkata 2, Bengaluru 2, Delhi 1, Chennai 1, Patna 1, Ahmedabad 1
- For reference, 2025 folds: 20 of 120 city-months lost to persistence.

## 3. Alert (actual > 200), excluding Delhi
| | Model | Persistence (> 200) |
|---|---|---|
| Folds 2025, cutoff chosen on the other folds | P 55% R 63% · TP 97 FP 80 FN 56 | P 55% R 55% · TP 84 FP 70 FN 69 |
| Folds 2025, frozen cutoff > 190 (in-sample: these rows chose it) | P 59% R 61% · TP 94 FP 64 FN 59 | P 55% R 55% · TP 84 FP 70 FN 69 |
| **Test 2026, frozen cutoff > 190** | **P 49% R 48% · TP 31 FP 32 FN 34** | P 42% R 42% · TP 27 FP 37 FN 38 |

Mean error (predicted − actual) on actual Alert days, excluding Delhi: folds -27.0, 2026 -34.1 AQI points.

### Alert counts per city: folds 2025 (cutoff from other folds) → test 2026 (> 190)
| City | Actual Alert days | TP | FP | FN |
|---|---|---|---|---|
| Jaipur | 25 → 13 | 12 → 6 | 16 → 9 | 13 → 7 |
| Delhi | 163 → 132 | 145 → 121 | 17 → 27 | 18 → 11 |
| Mumbai | 1 → 0 | 0 → 0 | 0 → 0 | 1 → 0 |
| Kolkata | 27 → 16 | 20 → 9 | 19 → 6 | 7 → 7 |
| Chennai | 0 → 3 | 0 → 1 | 0 → 0 | 0 → 2 |
| Bengaluru | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| Hyderabad | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 |
| Lucknow | 35 → 24 | 18 → 14 | 19 → 9 | 17 → 10 |
| Patna | 53 → 7 | 46 → 1 | 24 → 7 | 7 → 6 |
| Ahmedabad | 12 → 2 | 1 → 0 | 2 → 1 | 11 → 2 |

### 2026, excluding Delhi: Alert counts by month (where the misses and false alarms are)
| Month | Actual Alert days | TP | FP (false alarms) | FN (missed) | Persistence TP / FP / FN |
|---|---:|---:|---:|---:|---|
| Jan | 27 | 16 | 17 | 11 | 13 / 16 / 14 |
| Feb | 2 | 0 | 1 | 2 | 0 / 2 / 2 |
| Mar | 2 | 0 | 0 | 2 | 0 / 2 / 2 |
| Apr | 0 | 0 | 1 | 0 | 0 / 0 / 0 |
| Oct | 1 | 0 | 0 | 1 | 0 / 1 / 1 |
| Nov | 22 | 9 | 10 | 13 | 8 / 12 / 14 |
| Dec | 11 | 6 | 3 | 5 | 6 / 4 / 5 |
(Months with no actual Alert day and no false alarm are left out.)

## 4. New Alert days (today ≤ 200, tomorrow > 200), caught / total
| | Delhi | Other 9 cities |
|---|---:|---:|
| Folds 2025, cutoff from other folds | 7 / 20 | 20 / 69 |
| Folds 2025, > 190 | 6 / 20 | 19 / 69 |
| **Test 2026, > 190** | **15 / 24** | **5 / 38** |

### New Alert days outside Delhi, per city: folds 2025 (cutoff from other folds) → 2026
| City | Folds caught / total | 2026 caught / total |
|---|---:|---:|
| Jaipur | 3 / 13 | 3 / 9 |
| Mumbai | 0 / 1 | 0 / 0 |
| Kolkata | 5 / 12 | 0 / 7 |
| Chennai | 0 / 0 | 0 / 2 |
| Bengaluru | 0 / 0 | 0 / 0 |
| Hyderabad | 0 / 0 | 0 / 0 |
| Lucknow | 4 / 18 | 2 / 12 |
| Patna | 8 / 14 | 0 / 6 |
| Ahmedabad | 0 / 11 | 0 / 2 |

### All 2026 new Alert days outside Delhi (target date = the day being predicted)
| City | Target date | Today | Predicted | Actual | Caught (> 190)? |
|---|---|---:|---:|---:|---|
| Kolkata | 2026-01-01 | 123 | 154 | 263 | no |
| Lucknow | 2026-01-02 | 165 | 179 | 224 | no |
| Lucknow | 2026-01-05 | 180 | 166 | 220 | no |
| Jaipur | 2026-01-06 | 192 | 198 | 226 | yes |
| Kolkata | 2026-01-07 | 179 | 182 | 264 | no |
| Lucknow | 2026-01-11 | 195 | 185 | 210 | no |
| Patna | 2026-01-11 | 157 | 160 | 226 | no |
| Jaipur | 2026-01-14 | 142 | 212 | 218 | yes |
| Lucknow | 2026-01-16 | 198 | 200 | 214 | yes |
| Kolkata | 2026-01-17 | 176 | 186 | 220 | no |
| Patna | 2026-01-17 | 162 | 175 | 236 | no |
| Jaipur | 2026-01-20 | 192 | 183 | 238 | no |
| Kolkata | 2026-01-24 | 177 | 188 | 213 | no |
| Jaipur | 2026-01-28 | 147 | 148 | 213 | no |
| Chennai | 2026-02-11 | 191 | 145 | 204 | no |
| Kolkata | 2026-02-21 | 174 | 168 | 206 | no |
| Lucknow | 2026-03-08 | 170 | 181 | 205 | no |
| Lucknow | 2026-03-11 | 182 | 180 | 207 | no |
| Ahmedabad | 2026-10-07 | 123 | 148 | 226 | no |
| Lucknow | 2026-11-04 | 120 | 123 | 223 | no |
| Jaipur | 2026-11-06 | 177 | 164 | 207 | no |
| Lucknow | 2026-11-07 | 193 | 170 | 207 | no |
| Ahmedabad | 2026-11-09 | 195 | 181 | 223 | no |
| Jaipur | 2026-11-09 | 185 | 174 | 227 | no |
| Patna | 2026-11-09 | 186 | 187 | 280 | no |
| Jaipur | 2026-11-11 | 200 | 186 | 209 | no |
| Lucknow | 2026-11-12 | 147 | 164 | 202 | no |
| Patna | 2026-11-16 | 184 | 182 | 220 | no |
| Patna | 2026-11-18 | 161 | 187 | 209 | no |
| Chennai | 2026-11-20 | 166 | 164 | 222 | no |
| Lucknow | 2026-11-25 | 178 | 197 | 203 | yes |
| Jaipur | 2026-11-30 | 198 | 210 | 217 | yes |
| Lucknow | 2026-11-30 | 199 | 188 | 226 | no |
| Kolkata | 2026-12-06 | 165 | 161 | 231 | no |
| Kolkata | 2026-12-18 | 146 | 157 | 204 | no |
| Lucknow | 2026-12-19 | 131 | 158 | 215 | no |
| Patna | 2026-12-22 | 174 | 183 | 232 | no |
| Jaipur | 2026-12-23 | 153 | 146 | 207 | no |

On these 38 days the actual rise from today averaged +50 AQI; the model's predicted rise averaged +4.
Folds 2025, same days outside Delhi (69): actual rise +48, predicted rise +4.

## 5. Hyderabad (the one city that loses on MAE in 2026)
| Month | Rows | Model MAE | Persistence MAE | Gain |
|---|---:|---:|---:|---:|
| Jan | 31 | 4.5 | 4.4 | -0.2 |
| Feb | 28 | 3.2 | 4.0 | +0.8 |
| Mar | 31 | 4.7 | 5.4 | +0.8 |
| Apr | 30 | 6.3 | 5.2 | -1.2 |
| May | 31 | 7.1 | 5.7 | -1.4 |
| Jun | 29 | 3.9 | 4.7 | +0.8 |
| Jul | 30 | 4.5 | 3.9 | -0.6 |
| Aug | 31 | 3.5 | 2.2 | -1.3 |
| Sep | 30 | 5.3 | 4.6 | -0.7 |
| Oct | 31 | 6.6 | 4.1 | -2.5 |
| Nov | 30 | 10.0 | 7.8 | -2.3 |
| Dec | 23 | 5.9 | 5.0 | -0.8 |

2026 Hyderabad: actual AQI range 38–119, mean |day-to-day change| 4.7; mean error (predicted − actual) +3.0.
2025 folds Hyderabad: actual AQI range 52–132, mean |day-to-day change| 7.2; mean error +0.1.
