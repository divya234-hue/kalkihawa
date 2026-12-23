# Phase 3C: the model's reasons (SHAP, mean over the 10 frozen models)
- Rows explained: the 3550 test rows of 2026 (2026-01-01 → 2026-12-23).
- The model predicts the change from today. A SHAP value of +8 means this feature pushes tomorrow's AQI 8 points up compared with today, in the model's view.
- These are **the model's reasons**: how it uses the inputs. They are not proven causes of pollution.

## Checks
- Base value + sum of SHAP values = mean predicted change of the 10 models: max |difference| 0.000027 AQI
- Same values from XGBoost's own TreeSHAP (pred_contribs): max |difference| 0.000005
- Today's AQI + base value + SHAP values = predicted AQI: max |difference| 0.000027 (no prediction was clipped)
- Base value (the model's average predicted change): -0.03 AQI

## 1. Overall: which inputs move the predicted change most (2026 rows)
Mean |SHAP| = average size of the push, up or down. Share = part of all pushes.
| Rank | Input | Mean \|SHAP\| (AQI) | Share | Mean SHAP on Alert days (actual > 200) |
|---:|---|---:|---:|---:|
| 1 | Today's AQI | 6.69 | 20% | -21.77 |
| 2 | Forecast wind speed | 2.93 | 9% | +2.78 |
| 3 | Change in forecast wind speed | 2.78 | 8% | +0.58 |
| 4 | Forecast humidity | 2.34 | 7% | +0.08 |
| 5 | AQI 1 day before today | 2.33 | 7% | -7.28 |
| 6 | Forecast rain | 2.19 | 7% | +1.60 |
| 7 | City | 2.14 | 6% | +6.10 |
| 8 | Change in forecast temperature | 1.94 | 6% | +0.85 |
| 9 | Time of year | 1.61 | 5% | +2.03 |
| 10 | Forecast temperature | 1.41 | 4% | +4.27 |
| 11 | Change in AQI since yesterday | 1.40 | 4% | -1.47 |
| 12 | AQI 6 days before today | 1.37 | 4% | +2.88 |
| 13 | Forecast wind direction | 1.31 | 4% | +0.89 |
| 14 | Change in forecast humidity | 0.91 | 3% | +0.29 |
| 15 | Mean AQI of the last 7 days | 0.66 | 2% | +1.72 |
| 16 | AQI 2 days before today | 0.64 | 2% | +2.11 |
| 17 | Highest AQI of the last 7 days | 0.56 | 2% | +2.55 |
| 18 | Change in forecast rain | 0.35 | 1% | +0.18 |

### Top 5 per single model (to show the ranking is not one seed's quirk)
- seed 42: Today's AQI, Forecast wind speed, Change in forecast wind speed, AQI 1 day before today, Forecast humidity
- seed 43: Today's AQI, Forecast wind speed, Change in forecast wind speed, Forecast humidity, AQI 1 day before today
- seed 44: Today's AQI, Forecast wind speed, Change in forecast wind speed, AQI 1 day before today, Forecast humidity
- seed 45: Today's AQI, Forecast wind speed, Change in forecast wind speed, Forecast humidity, Forecast rain
- seed 46: Today's AQI, Forecast wind speed, Change in forecast wind speed, AQI 1 day before today, Forecast humidity
- seed 47: Today's AQI, Forecast wind speed, Change in forecast wind speed, Forecast humidity, Forecast rain
- seed 48: Today's AQI, Forecast wind speed, Change in forecast wind speed, AQI 1 day before today, Forecast humidity
- seed 49: Today's AQI, Forecast wind speed, Change in forecast wind speed, Forecast humidity, City
- seed 50: Today's AQI, Forecast wind speed, Change in forecast wind speed, AQI 1 day before today, Forecast humidity
- seed 51: Today's AQI, Forecast wind speed, Change in forecast wind speed, AQI 1 day before today, Forecast humidity

## 2. Three example days (2026, fixed rule)
### Correct Alert
Rule: actual > 200 and predicted > 190. Outside Delhi, first target date (ties: city A–Z). Matching days in 2026: 31.
**Kolkata, target date 2026-01-02** (predicted at 18:00 IST on 2026-01-01). Today's AQI 263 → predicted 232 → actual 228.

| Input | Value | SHAP | The model's reason |
|---|---|---:|---|
| Today's AQI | 263.0 | -38.3 | pushes AQI **down** by 38.3 compared with today |
| Forecast wind speed | 3.7 km/h | +5.8 | pushes AQI **up** by 5.8 compared with today |
| Change in AQI since yesterday | 140.0 | -5.4 | pushes AQI **down** by 5.4 compared with today |
| Change in forecast wind speed | 0.3 km/h | -3.0 | pushes AQI **down** by 3.0 compared with today |
| AQI 6 days before today | 199.0 | +2.4 | pushes AQI **up** by 2.4 compared with today |
| Forecast humidity | 63.3 % | +2.3 | pushes AQI **up** by 2.3 compared with today |
| City | Kolkata | -2.3 | pushes AQI **down** by 2.3 compared with today |
| Highest AQI of the last 7 days | 263.0 | +2.1 | pushes AQI **up** by 2.1 compared with today |
| Forecast rain | 0.0 mm | +2.1 | pushes AQI **up** by 2.1 compared with today |
| Mean AQI of the last 7 days | 197.0 | +1.5 | pushes AQI **up** by 1.5 compared with today |
| Forecast wind direction | from 24° | +1.4 | pushes AQI **up** by 1.4 compared with today |
| Change in forecast humidity | -5.6 points | -1.1 | pushes AQI **down** by 1.1 compared with today |
| Time of year | 02 Jan | +0.9 | pushes AQI **up** by 0.9 compared with today |
| Change in forecast temperature | 1.2 °C | +0.8 | pushes AQI **up** by 0.8 compared with today |
| AQI 1 day before today | 123.0 | -0.6 | pushes AQI **down** by 0.6 compared with today |
| 3 other inputs | | +0.6 | each under 0.5 |

Today 263 + base -0.0 + SHAP total -30.8 = **232.2** predicted.
Top 3 reasons as the page would show them: Today's AQI (263.0) pushes AQI down by 38; Forecast wind speed (3.7 km/h) pushes AQI up by 6; Change in AQI since yesterday (140.0) pushes AQI down by 5.

### Missed Alert
Rule: actual > 200 and predicted ≤ 190. Outside Delhi, first target date (ties: city A–Z). Matching days in 2026: 34.
**Kolkata, target date 2026-01-01** (predicted at 18:00 IST on 2025-12-31). Today's AQI 123 → predicted 154 → actual 263.

| Input | Value | SHAP | The model's reason |
|---|---|---:|---|
| Forecast wind speed | 3.5 km/h | +8.1 | pushes AQI **up** by 8.1 compared with today |
| Forecast wind direction | from 0° | +3.8 | pushes AQI **up** by 3.8 compared with today |
| AQI 6 days before today | 193.0 | +3.1 | pushes AQI **up** by 3.1 compared with today |
| Forecast temperature | 17.5 °C | +3.0 | pushes AQI **up** by 3.0 compared with today |
| Highest AQI of the last 7 days | 243.0 | +2.5 | pushes AQI **up** by 2.5 compared with today |
| Change in forecast temperature | 0.9 °C | +2.5 | pushes AQI **up** by 2.5 compared with today |
| Change in AQI since yesterday | -47.0 | +2.2 | pushes AQI **up** by 2.2 compared with today |
| AQI 1 day before today | 170.0 | -2.0 | pushes AQI **down** by 2.0 compared with today |
| City | Kolkata | -2.0 | pushes AQI **down** by 2.0 compared with today |
| Time of year | 01 Jan | +1.9 | pushes AQI **up** by 1.9 compared with today |
| Forecast humidity | 69.0 % | +1.7 | pushes AQI **up** by 1.7 compared with today |
| Change in forecast wind speed | -0.6 km/h | +1.6 | pushes AQI **up** by 1.6 compared with today |
| Forecast rain | 0.0 mm | +1.5 | pushes AQI **up** by 1.5 compared with today |
| AQI 2 days before today | 180.0 | +1.5 | pushes AQI **up** by 1.5 compared with today |
| Mean AQI of the last 7 days | 187.0 | +1.3 | pushes AQI **up** by 1.3 compared with today |
| 3 other inputs | | +0.6 | each under 0.5 |

Today 123 + base -0.0 + SHAP total +31.4 = **154.4** predicted.
Top 3 reasons as the page would show them: Forecast wind speed (3.5 km/h) pushes AQI up by 8; Forecast wind direction (from 0°) pushes AQI up by 4; AQI 6 days before today (193.0) pushes AQI up by 3.

### False alarm
Rule: actual ≤ 200 and predicted > 190. Outside Delhi, first target date (ties: city A–Z). Matching days in 2026: 32.
**Kolkata, target date 2026-01-05** (predicted at 18:00 IST on 2026-01-04). Today's AQI 235 → predicted 202 → actual 190.

| Input | Value | SHAP | The model's reason |
|---|---|---:|---|
| Today's AQI | 235.0 | -26.8 | pushes AQI **down** by 26.8 compared with today |
| AQI 1 day before today | 212.0 | -8.2 | pushes AQI **down** by 8.2 compared with today |
| Forecast rain | 0.0 mm | +2.1 | pushes AQI **up** by 2.1 compared with today |
| Change in AQI since yesterday | 23.0 | -2.0 | pushes AQI **down** by 2.0 compared with today |
| Change in forecast temperature | -1.3 °C | -1.9 | pushes AQI **down** by 1.9 compared with today |
| Highest AQI of the last 7 days | 263.0 | +1.8 | pushes AQI **up** by 1.8 compared with today |
| Change in forecast wind speed | 0.5 km/h | -1.7 | pushes AQI **down** by 1.7 compared with today |
| City | Kolkata | -1.7 | pushes AQI **down** by 1.7 compared with today |
| AQI 6 days before today | 180.0 | +1.6 | pushes AQI **up** by 1.6 compared with today |
| Forecast humidity | 66.3 % | +1.4 | pushes AQI **up** by 1.4 compared with today |
| Forecast wind speed | 5.4 km/h | -1.4 | pushes AQI **down** by 1.4 compared with today |
| Mean AQI of the last 7 days | 201.6 | +1.3 | pushes AQI **up** by 1.3 compared with today |
| Time of year | 05 Jan | +1.1 | pushes AQI **up** by 1.1 compared with today |
| Forecast temperature | 17.8 °C | +0.7 | pushes AQI **up** by 0.7 compared with today |
| 4 other inputs | | +0.8 | each under 0.5 |

Today 235 + base -0.0 + SHAP total -33.0 = **202.0** predicted.
Top 3 reasons as the page would show them: Today's AQI (235.0) pushes AQI down by 27; AQI 1 day before today (212.0) pushes AQI down by 8; Forecast rain (0.0 mm) pushes AQI up by 2.

