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

## Final 2026 test: real weaknesses (from `reports/phase3b_test_results.md` and `reports/phase3c_2026_vs_folds.md`)
The test was run once. The frozen model passed all four criteria; these are the parts where it is weak.
Nothing below was used to change the model, cutoff, features or criteria. Causes are not claimed.
- **Hyderabad: worse than "tomorrow = today".** MAE 5.4 vs persistence 4.7. It loses in 9 of 12 months of 2026
  (worst: October −2.5, November −2.3 MAE points). Hyderabad's 2026 AQI was low and steady (range 38–119,
  mean day-to-day change 4.7), and the model was 3.0 points too high on average.
- **Mumbai: barely better than persistence.** Gain +0.50 MAE (folds: +1.31); it loses in 6 of 12 months.
  In total the model loses to persistence in 23 of 120 city-months of 2026 (folds: 20 of 120).
- **Alerts outside Delhi are weak.** Precision 49%, recall 48% (TP 31, FP 32, FN 34), lower than on the folds
  (55% / 63% with fold-chosen cutoffs). It is better than persistence (42% / 42%) but still misses about half of
  real Alert days and about half of its Alerts are false. On real Alert days outside Delhi the model was on
  average 34 points too low (folds: 27).
- **New Alert days outside Delhi are mostly missed: 5 of 38 in 2026** (folds: 20 of 69). On these days AQI rose
  by +50 on average, but the model predicted a rise of only +4. Kolkata (0 of 7), Patna (0 of 6) and
  Ahmedabad (0 of 2) caught none. In Delhi it caught 15 of 24.
- **Alert results depend on a few winter months.** Outside Delhi, 60 of the 65 real Alert days in 2026 were in
  January, November and December, so the Alert numbers rest on very few weeks.
- **Patna and Ahmedabad had far fewer Alert days in 2026** (Patna 7, Ahmedabad 2) than in the 2025 folds
  (53 and 12); Patna got 1 of 7 right with 7 false alarms.

## Explanations (SHAP)
- SHAP values describe **the model's reasons** (how the model uses its inputs), not proven causes of pollution.
- The model predicts the change from today, so a high "today's AQI" usually *pushes AQI down*: the model has
  learned that very high days tend to fall back. This is correct for the model but can read oddly to users.
- The top 3 inputs are the same in all 10 seeds (`reports/phase3c_shap.md`); places 4–5 vary. Correlated inputs (for example
  wind speed and its change) can share credit in ways that are not unique.

## Live forecasts vs training forecasts (Phase 4A check, 2026-12-23)
- At 18:52–18:56 IST the Previous Runs API had true `_previous_day1` values for tomorrow's window up to T 10:00.
  For T 11:00 and T 12:00 (2 of 21 hours) it returned the latest forecast instead, in all 10 cities.
  Training always used true `_previous_day1` values, so live inputs differ slightly from training inputs.
- Measured on the 2026 rows by putting the latest forecast in those 2 hours (`reports/phase4a_weather_lead.md`):
  predictions changed by a median of 0.41 AQI (95th percentile 3.78, max 30.16), 12 of 3,550 Alert decisions
  flipped, and MAE was 13.12 instead of 13.16. This is an upper bound: past "latest" forecasts have a shorter lead
  than what the job sees at 18:00. Each live prediction records how many of its hours were not 1-day-lead values.

## Live job: outside services (seen while building Phase 4A, 2026-12-23)
- One CPCB bulletin download took about 7.5 minutes. It finished without an error, so the cause is not known
  (slow server or this computer's network). Each PDF download now has a 90-second total limit, today's
  bulletin is downloaded first, and older days come from the actuals table when they are already stored.
- In one run, weather failed for 6 of 10 cities with `NameResolutionError ... getaddrinfo failed`
  (Errno 11001): this computer could not look up the Open-Meteo server name. There was **no HTTP status code**;
  Open-Meteo did not refuse anything. The first failure took about 20 minutes before it gave up.
  The job now makes ONE weather request for all 10 cities (values checked identical to separate requests,
  `reports/phase4a_combined_weather.md`), with a 60-second total limit, and each run has a 15-minute budget.
  If the weather download fails, the cities are skipped with the reason and the next scheduled run retries.

## Website API (Phase 4B, 2026-12-23)
- **Short cache can hide a database outage for up to 60 seconds.** A finished answer is reused for
  `API_CACHE_SECONDS` (60). Seen in the real Docker run: with the database stopped, `/health` said 503 at once,
  but `/forecast?city=Jaipur` still answered 200 with the copy made a few seconds earlier. The copy is never
  older than 60 s and never crosses midnight (today's IST date is part of the cache key). Without a cached
  copy, a database outage gives 503 (tested).
- **Rate limit and cache live in one process's memory.** With several API processes each has its own count.
  Behind a proxy or load balancer, every visitor may look like the same address, so the limit would apply to
  all of them together; this must be set up when deploying (Phase 7).
- **One new database connection per request.** Simple and fine for small traffic. Neon may need a moment to
  wake from sleep, so the first request after a quiet period can be slow (connection timeout 3 s → 503).
- **`test_2026` history is the locked test, predicted afterwards from saved data.** It is shown next to the
  live record but is never mixed into it or into live accuracy.
- **Live accuracy starts at zero.** Until the daily job has run for weeks, `/performance` says "too few to judge".
- **The Alert line is 190, not 200.** A forecast of 191–200 is "Moderate" by the CPCB category and still gets
  an Alert, because the frozen cutoff was set below 200 (the model under-predicts high days). The API says this
  in every warning's `rule` text.
- **Daytime shows today's forecast, made yesterday evening (added 2026-12-26).** From midnight until tomorrow's
  forecast is saved (about 18:20 IST), the page shows today's forecast, labelled "Today's forecast, made yesterday
  evening" with its date, and "today's AQI" is the AQI of the bulletin it was based on (yesterday's), with that
  date. It is never called tomorrow's, and a forecast for an earlier day is never shown as current. While today's
  CPCB bulletin is not out, nobody knows yet how good today's forecast was.
- **The switch to tomorrow's forecast needs a page reload or a return to the tab.** The page does not poll; it asks
  again when the tab becomes visible. With the 60 s cache, the switch can show up to a minute after the job saves.
- **On a missed evening, a city can show today's forecast while others show tomorrow's.** The city list then
  marks those cities "today's forecast" and puts them after the cities with tomorrow's.


## AI assistant (`docs/assistant.md`)
- **Live bug found on 2026-12-27 (09:18 IST):** every earlier test used a 19:30 IST clock, when tomorrow's forecast
  exists. Between midnight and about 18:20 IST only TODAY's forecast exists (made yesterday evening), and the
  website shows it, but the assistant looked only for tomorrow's. So "Aaj Delhi mein bachhe bahar khel sakte hain
  kya?" got no AQI at all, while the page showed Delhi today 249 (Poor). Fixed locally (`docs/assistant.md`,
  "Today and tomorrow"); the live site still has the old assistant until it is redeployed.
- **Live bug found on 2026-12-28 (18:45 IST):** once today's CPCB bulletin was saved, "आज लखनऊ का AQI कितना है?"
  still got today's old forecast 166 (Moderate) and yesterday's measured 162, while today's measured AQI was 227
  (Poor). The answer made the air look better than it was. Fixed locally (`docs/assistant.md`, "Today already
  measured"); the live site still has the old assistant until it is redeployed.
- Once today is measured, yesterday's measured AQI is not given even when the user asks for it.
- The local database holds forecasts for one day only (2026-12-24). The evening case "both days and today's
  bulletin saved" is tested on real data read from the live public API (`tests/data/assistant_forecasts_round6.json`);
  in that data only Lucknow has a measured category worse than its forecast one.
- **Rounds 6, 7 and 8 of the assistant check failed.** The mistakes of rounds 6 and 7 are fixed. In round 8 the judge
  counted two day mix-ups that are correct answers when read by hand (`reports/assistant_check_round8_reading.md`); the
  judge is not fixed yet. A real weak point from round 8: in the daytime Gemini may say today's current forecast "had
  been" X, as if it were out of date (q812). The guard does not check this.
- Symptoms and "can I / going outside" questions are found with word lists, so an unusual wording can be missed, and a
  question such as "Can I book a hotel in Delhi?" counts as on topic because it asks whether someone can do something.
- In round 6 a broken network made one assistant question wait 945 s (urllib's timeout does not cover the DNS
  lookup). Fixed: each Gemini request now has a hard time limit (20 s in the API). The 25 s limit for the whole
  question is still only checked between LLM turns, so a request that starts just before it can end after it, and
  retries after a 429 or 5xx error add to that.
- The number guard checks that every number came from a tool, and (rule 5) that the predicted and measured
  numbers are each labelled with the right day and kind. One sentence holding both numbers is not checked for
  which word belongs to which number.
- Hindi health guidance shows CPCB's English sentence: no official Hindi wording has been verified.
- City, day and language detection in the fixed answers use simple word lists; unusual spellings may be missed.
  Some can-I questions ("take my baby out", "साइकिल से दफ़्तर जाना ठीक रहेगा?") are not recognised, so the fixed
  answer leaves out the "cannot decide" sentence (it still gives the number, category and CPCB's sentence).
- In Hindi, "कल" means both yesterday and tomorrow. The assistant uses it only for tomorrow, and "बीती शाम" for
  "yesterday evening"; a reply that puts "कल" next to today's forecast is refused.


## Daily job timing (2026-12-26)
- **GitHub started a scheduled run 5 hours late.** The 20:30 IST run of 2026-12-25 started at 01:49 IST on
  2026-12-26 (5 h 19 min late), treated 2026-12-26 as today, got a 404 for that bulletin, skipped all 10 cities
  and failed. It predicted nothing; its 10 "skipped" rows and one "incomplete" job run stay in the database. Since then a real run before 17:30 IST
  does nothing and exits 0, and the "final run" is decided from the IST time (from 20:15), not from the cron line.
- **Three outside services must work in the evening.** The Cloudflare Worker (18:20, 19:20, 20:20 IST) starts the
  job; GitHub must then actually run it; GitHub's own schedule (18:37, 19:37, 20:37 IST) is a backup. If both
  fail, no prediction is made that day. Predictions are never backfilled, so that day stays missing.
- **The 20:45 IST alert depends on Healthchecks.io** and a secret ping URL. Until that is set up, a day where no
  run started at all sends no email.
- **The Worker's GitHub token expires.** A fine-grained token has an expiry date; after it, every dispatch fails
  with status 401 and only GitHub's late-prone backup schedule is left. The Worker logs a warning in the last 14 days.
- **A late backup run can still be the only run.** A run between 21:00 and 23:59 IST is saved but marked late
  (not live), and is excluded from live accuracy.
