# Phase 4A: live forecast features vs training features
- Live check on 2026-12-23 at 18:52 and 18:56 IST: in all 10 cities, `_previous_day1` = latest forecast from T 11:00 onwards, so 19 of the 21 window hours were true 1-day-lead values and 2 (T 11:00, 12:00) were not.

## A. Does the API still return the stored training values? (`_previous_day1`, 2026-11-23 → 2026-12-22)
| City | Hours compared | Identical |
|---|---:|---:|
| Jaipur | 720 | 720 |
| Delhi | 720 | 720 |
| Mumbai | 720 | 720 |
| Kolkata | 720 | 720 |
| Chennai | 720 | 720 |
| Bengaluru | 720 | 720 |
| Hyderabad | 720 | 720 |
| Lucknow | 720 | 720 |
| Patna | 720 | 720 |
| Ahmedabad | 720 | 720 |

## B. Model predictions if the last k hours of tomorrow's window come from the latest forecast (2026 rows)
- 3550 rows. Training-style features = all 21 hours from `_previous_day1` (what the model was tested on).
- Live-style = the last k hours (up to T 12:00) replaced with the latest forecast. Upper bound (see top of script).

| k hours replaced | Rows changed | Prediction diff median | 95th pct | max | MAE training-style | MAE live-style | Alert flips (> 190) | Caution flips (> 100) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 (T 11:00–12:00) | 3540 | 0.41 | 3.78 | 30.16 | 13.16 | 13.12 | 12 | 21 |
| 4 (T 09:00–12:00) | 3550 | 0.70 | 5.26 | 28.93 | 13.16 | 13.10 | 13 | 37 |
| 6 (T 07:00–12:00) | 3549 | 0.94 | 6.48 | 32.95 | 13.16 | 13.09 | 15 | 48 |

### Size of the feature differences for k = 2 (median / 95th pct / max)
| Feature | median | 95th pct | max |
|---|---:|---:|---:|
| temp_mean | 0.052 | 0.245 | 1.214 |
| humidity_mean | 0.286 | 1.286 | 4.905 |
| wind_speed_mean | 0.124 | 0.495 | 1.948 |
| wind_dir_sin | 0.007 | 0.098 | 1.911 |
| wind_dir_cos | 0.012 | 0.101 | 1.545 |
| precip_total | 0.000 | 1.455 | 32.700 |
| temp_change | 0.052 | 0.245 | 1.214 |
| humidity_change | 0.286 | 1.286 | 4.905 |
| wind_speed_change | 0.124 | 0.495 | 1.948 |
| precip_change | 0.000 | 1.455 | 32.700 |
