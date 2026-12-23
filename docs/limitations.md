# Known limitations (kept up to date phase by phase)

## Data
- **Short training history.** Forecast weather (Open-Meteo `_previous_day1`) starts 2024-01-19, so every
  city has at most ~2 years of usable rows before the locked 2026 test set.
- **No boundary-layer height.** It returned no data for Jaipur in any Open-Meteo model tried.
- **Few high-pollution days in several cities.** Over 2024-01-20 → 2026-12-23 Bengaluru and Hyderabad have
  0 days with AQI > 200, Mumbai 3, Chennai 4. Alert precision/recall cannot be judged for them;
  they are kept for AQI accuracy and the Caution (> 100) level.
- **Patna level shift in 2025 (kept, not adjusted).** Patna's quarterly mean AQI (from
  `data/processed/all_cities.csv`) was 217 in 2024 Q4 and 203 in 2025 Q1, then 111 (2025 Q2) and
  140 in 2025 Q4, the next winter, while the median number of reporting stations stayed at 5–6.
  Days with AQI > 200: 176 in 2024-01-20 → 2025-06-30, but 7 in 2025-07-01 → 2025-12-31.
  The data does not tell us why. A model trained on 2024 Patna data may over-predict later Patna days.
- **Bulletin boundary labels.** A few old CSV rows print a category that does not match their number at the
  exact boundaries (e.g. AQI 50 printed "Satisfactory"). We always use the category computed from the number.
- **Live source depends on a mirror.** Daily PDFs come from `oldwebsite.cpcb.gov.in`; the new `cpcb.gov.in`
  returned an HTML page instead of the PDF when tested on 2026-12-23.

## Evaluation
- **Fold 3 (Jul–Sep 2025, monsoon) has 0 Alert days in every city**, so Alert precision/recall is
  undefined there; it only informs MAE/RMSE and Caution.
- **Per-city Alert metrics are mostly "too few to judge"** (< 20 actual Alert days per fold).
  Pooled numbers (all cities, and all cities except Delhi) are the main Alert evidence.

## Model stability
- **Seed sensitivity.** With one XGBoost model, changing only the random seed moved single predictions by a
  median 4.1 and up to 32.5 AQI points on the folds (`reports/phase3b_seed_study.md`). The final model therefore
  averages 10 seeds. Averaging reduces this but the underlying model is still sensitive to small changes in
  the training data, so day-to-day predictions near a warning cutoff can flip.
