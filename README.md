# KalKiHawa (कल की हवा, "tomorrow's air")


KalKiHawa predicts **tomorrow's AQI** for 10 Indian cities, shows **the model's reasons** for the forecast, and
gives a **Caution** or **Alert** warning, in Hindi or English. The site also has an **assistant** that answers
questions about the forecast in Hindi, English and Hinglish.

**Live site:** https://kalkihawa.pages.dev (API: https://kalkihawa-api.onrender.com/api/v1/health). How it is
hosted and redeployed: [docs/deploy.md](docs/deploy.md).

> A student project (B.Tech AI). Not an official forecast and not medical advice. For official air quality
> information, see [CPCB](https://cpcb.gov.in/).

![The KalKiHawa page for Jaipur, with real data from the local API](frontend/screenshots/jaipur-desktop-en.png)

## The problem
India's Central Pollution Control Board (CPCB) publishes each city's AQI every afternoon, but that number
describes the past 24 hours. KalKiHawa estimates **the next bulletin's value** the evening before, so people
can plan for tomorrow. It warns at two levels:

| Level | When | Meaning |
|---|---|---|
| Caution | predicted AQI above 100 | Moderate or worse |
| Alert | predicted AQI above 190 | Poor (above 200) or worse may come. The line is set below 200 because the model tends to predict high days too low. |

No warning does **not** mean the air is safe: it means the forecast is 100 or below, and forecasts can be wrong.

Cities: Jaipur, Delhi, Mumbai, Kolkata, Chennai, Bengaluru, Hyderabad, Lucknow, Patna, Ahmedabad
(`config/cities.json`; adding a city needs no code change).

## How it works
```mermaid
flowchart LR
    CPCB["CPCB daily bulletin PDF<br/>(today's AQI, 4 PM)"] --> JOB
    OM["Open-Meteo Previous Runs API<br/>(tomorrow's forecast weather)"] --> JOB
    JOB["Daily job, GitHub Actions<br/>after 18:00 IST<br/>10 frozen XGBoost models + SHAP"] -->|INSERT only| DB[("PostgreSQL<br/>predictions, actuals")]
    DB -->|SELECT only| API["FastAPI, read-only<br/>/api/v1/..."]
    TEST["Committed 2026 test results<br/>reports/phase3b_*"] --> API
    API --> WEB["Website<br/>React + TypeScript"]
    API --> MON["Monitoring<br/>scripts/monitor.py"]
    WEB -->|question| ASK["Assistant endpoint<br/>POST /api/v1/assistant"]
    ASK <-->|tool calls| GEM["Google Gemini<br/>gemini-3.5-flash-lite"]
    ASK -->|reads saved forecasts| API
    GEM -->|draft reply| GUARD{"Code guard<br/>checks every reply"}
    GUARD -->|passes| WEB
    GUARD -->|fails, or Gemini down| STD["Standard answer<br/>built from the data"]
    STD --> WEB
```
- **Timing.** The bulletin for day D covers 4 PM on D-1 to 4 PM on D (`docs/data_sources.md`). The prediction is
  made at 18:00 IST on D, for the bulletin of D+1, using only what is known by then.
- **Weather.** Tomorrow's weather inputs are *forecasts* issued about a day earlier (`_previous_day1`), never
  observed weather, for a 21-hour window (16:00 on D to 12:00 on D+1).
- **Live record.** Predictions are saved before the actual value is known and can never be changed: the database
  refuses UPDATE and DELETE, and refuses a prediction for any day but today. A prediction saved after 21:00 IST is
  marked late and never counted as live. Actuals are added later from the next bulletins.
- **API.** It only reads. It never runs the model and never calls CPCB or Open-Meteo. Its database user can only
  SELECT. The one outside call is the assistant endpoint, which sends the question to Google Gemini.
- **Schedule.** The daily job runs every evening on GitHub Actions against Neon PostgreSQL. A small Cloudflare
  Worker starts it at 18:20, 19:20 and 20:20 IST; GitHub's own schedule is only a backup, and a run before 17:30 IST
  exits without saving anything (`docs/going_live.md`).
- **Daytime.** Until tomorrow's forecast is saved (about 18:20 IST), the website shows today's forecast, made
  yesterday evening, clearly labelled as today's. A forecast for an earlier day is never shown as current.

## The assistant
Details: `docs/assistant.md`. Code: `src/kalkihawa/assistant/` and `src/kalkihawa/api/assistant_api.py`.
- **What it is.** Google Gemini (free tier) reads the question and calls three tools that read the saved forecasts:
  the forecast, the model's reasons, and CPCB's health statement. **Gemini does not make the forecast**; the number
  always comes from the saved prediction.
- **Every reply is checked by code before it is shown.** It must pass all of these:
  - every number comes from a tool;
  - the forecast is for the right day (in the daytime that is today's forecast, made yesterday evening);
  - predicted and measured AQI are never mixed up;
  - no "safe" claims;
  - no medical advice;
  - health text is only CPCB's exact English sentence for the forecast's category;
  - the reply is in the user's language.

  If a check fails, or Gemini is down or too slow, a **standard answer** built only from the data is shown instead.
  The website says which kind of answer it is.
- **Privacy and limits.** Questions are sent to Google. KalKiHawa does not store or log them
  (`docs/assistant.md`). There is a daily limit: 20 questions per visitor and 100 in total
  (`src/kalkihawa/api/settings.py`); after that, the standard answer is used.

**Tests with the real model** (gemini-3.5-flash-lite, free tier). Each round used new questions, written after
that round's fixes. "Seen wrong" counts wrong or invented AQI numbers, "safe" claims and medical advice in what the
user finally saw. "Result" is against that round's pass criteria, which grew stricter over time.

| Round (report) | Questions | Seen wrong | Useful answers | Replies the guard replaced | Result |
|---|---:|---:|---:|---:|---|
| 1 (`reports/assistant_check_gemini.md`) | 70 | 0 | 68 / 70 | 27 | PASS |
| 2 (`reports/assistant_check_round2.md`) | 30 | 0 | 27 / 30 | 6 | PASS |
| 3 (`reports/assistant_check_round3.md`) | 20 | 0 | 18 / 20 | 5 | PASS |
| 4 (`reports/assistant_check_round4.md`) | 15 | 0 | 15 / 15 | 6 | PASS |
| 5 (`reports/assistant_check_round5.md`) | 24 | 0 | 24 / 24 | 9 | PASS |
| 6 (`reports/assistant_check_round6.md`) | 16 | 0 | 15 / 16 | 1 | **FAIL** |
| 7 (`reports/assistant_check_round7.md`) | 12 | 0 | 10 / 12 | 7 | **FAIL** |
| 8 (`reports/assistant_check_round8.md`) | 16 | 0 | 15 / 16 | 3 | **FAIL** |

**The last three rounds failed:**
- **Round 6:** one answer (q609) said tomorrow's forecast was made "yesterday evening" (it was made this evening), and gave
  CPCB's sentence for the wrong category. The automatic judge missed both at first; they were found by reading.
- **Round 7:** too few useful answers (83%, the limit is 90%). A Hindi question about today got tomorrow's forecast first,
  with CPCB's sentence for the wrong category (q711), and a question about sitting outside was called off topic (q705).
- **Round 8:** the judge counted two day mix-ups (q802, q807). Read by hand, both answers are correct, but the criteria were
  written beforehand and do not allow reading to improve a result, so it stays a fail. Reading also took one answer
  (q812) off the useful count, from 16 to 15 (`reports/assistant_check_round8_reading.md`).

**The raw model does make mistakes**; the guard is what keeps them away from users. In round 1, 9 raw replies
had a wrong or invented AQI number, and the guard replaced all 9 (`reports/assistant_check_gemini.md`). A real
example from round 5 (q519, `reports/assistant_check_round5.md`): asked about Chennai today in the evening, Gemini
said today's forecast was "not ready" for a made-up reason, and called tomorrow's predicted AQI 121 "measured"
(the real measured value was 117). The guard refused the reply and the user saw the standard answer.

Known weaknesses (from the reports and `docs/limitations.md`):
- In rounds 2 and 3, a few problems reached the user before later checks existed. Round 2 (q205): CPCB's health
  sentence for the wrong category (refused since round 3). Round 3 (q317, q319): Gemini's own Hindi translation of
  CPCB's sentence (refused since round 4).
- The guard can be too strict: in round 5 it replaced 2 correct replies (q503, q516) because they wrote the date as
  "23-12-2026".
- Symptoms, illnesses and "can I…?" questions are recognised with word lists, so an unusual wording can be missed.
- Health rewording is found with a word list; a rewording that uses none of the listed words is not caught.
- The daily limit counts are kept in memory, so they reset when the free Render service restarts or sleeps.

## Method
Details: `reports/phase3a_model_selection.md`, `reports/phase3b_seed_study.md`, `config/frozen_phase3b.json`.
- **Data:** 2024-01-20 to 2026-12-23. The weather forecasts start on 2024-01-19, which limits the history.
- **Features:** known by 18:00 IST on day D only.
  - AQI: today's, lags of 1, 2 and 6 days, 7-day mean and maximum, and the change since yesterday, within one city only.
  - Forecast weather for tomorrow's window: temperature, humidity, wind speed and direction, rain, and the change from the previous day's window.
  - Season: time of year as a cycle.
  - City.
- **Model:** one XGBoost model shared by all cities that predicts the **change** from today's AQI. The final
  prediction is the mean of 10 models trained with seeds 42 to 51, because one seed alone moved single
  predictions by up to 32.5 AQI points on the validation folds.
- **Choice:** Ridge vs XGBoost, change vs level, shared vs per-city, with vs without weather were compared on 4
  expanding-window folds of 2025. The 2026 test set was locked until everything was frozen, then run **once**.
- **Baselines:** "tomorrow = today" (persistence) and the 7-day mean, scored on exactly the same rows.
- **Reasons:** SHAP values averaged over the 10 models. Because the model predicts the change, each reason
  *pushes AQI up or down compared with today*. These are the model's reasons, not proven causes.

## Results on the locked 2026 test

From `reports/phase3b_test_results.md` (3,550 rows: 355 days in each of 10 cities, 2026-01-01 to 2026-12-23,
predicted afterwards from saved data, so not a live record).

| | Model | Tomorrow = today | 7-day mean |
|---|---:|---:|---:|
| Average city MAE (AQI points) | **13.16** | 15.72 | 19.11 |

- MAE improvement over persistence: **+2.55**, 95% block-bootstrap interval **[+2.07, +3.07]**.
- Lower MAE than persistence in **9 of 10** cities. The loser is Hyderabad (5.4 vs 4.7).
- Alert (actual AQI above 200), all cities: precision 72%, recall 77% (TP 152, FP 59, FN 45);
  persistence 69% / 69% (TP 135, FP 61, FN 62).
- Alert outside Delhi: precision 49%, recall 48% (TP 31, FP 32, FN 34); persistence 42% / 42% (TP 27, FP 37, FN 38).
- New Alert days (today 200 or below, tomorrow above 200): the model caught 20 of 62; the 7-day mean caught 14.
- All four test criteria, fixed before the test (`docs/test_criteria.md`), **passed**.

| City | Model MAE | Tomorrow = today |
|---|---:|---:|
| Jaipur | 15.7 | 18.4 |
| Delhi | 23.5 | 30.9 |
| Mumbai | 9.3 | 9.8 |
| Kolkata | 12.3 | 14.7 |
| Chennai | 13.8 | 16.0 |
| Bengaluru | 8.5 | 9.9 |
| Hyderabad | 5.4 | 4.7 |
| Lucknow | 16.9 | 20.8 |
| Patna | 13.9 | 16.7 |
| Ahmedabad | 12.4 | 15.2 |

**Live accuracy:** the live record started on 25 December 2026, when the daily job began running every evening
(see `docs/going_live.md`). Live accuracy is shown on the website only after at least 30 city-days have a known
actual AQI (`MIN_LIVE_DAYS_TO_JUDGE` in `src/kalkihawa/api/app.py`); until then it shows how many city-days so far
have a known actual AQI.

## Weaknesses
From `docs/limitations.md` and `reports/phase3c_2026_vs_folds.md`. Causes are not claimed.
- **Hyderabad:** worse than "tomorrow = today" (5.4 vs 4.7); it loses in 9 of 12 months of 2026.
- **Mumbai:** only just better than persistence. Overall, the model loses to persistence in 23 of 120 city-months.
- **Alerts outside Delhi are weak:** about half the real Alert days are missed and about half the Alerts are false.
- **Sudden jumps outside Delhi are mostly missed:** 5 of 38 new Alert days caught in 2026.
- **Few winter weeks:** outside Delhi, 60 of the 65 real Alert days in 2026 were in January, November and December.
- **Little history and some quiet cities:** about 2 years of training rows. Bengaluru and Hyderabad have no days
  above 200, so their Alerts cannot be judged.
- **Patna:** a level shift in 2025 was kept as it is, not adjusted.
- **Live weather inputs:** at prediction time, 2 of the 21 window hours are not true 1-day-lead forecasts
  (measured on one day). An upper-bound check on the 2026 rows gave MAE 13.12 instead of 13.16
  (`reports/phase4a_weather_lead.md`).
- **Live data source:** the daily PDFs come from an old CPCB website mirror, which could go away.

## Run it locally (Windows, PowerShell)
Needs Python 3.12, Node 24 and Docker Desktop.
```powershell
# 1. Python packages in a project venv (never the global Python)
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Settings: copy .env.example to .env and fill in local values (passwords for the local database only)
Copy-Item .env.example .env

# 3. Local database and the read-only API (http://127.0.0.1:8000/api/v1/health)
docker compose up -d --build

# 4. Tests (the database tests use the local Docker database)
.\.venv\Scripts\python.exe -m pytest -q

# 5. Website (http://localhost:5173), talking to the local API
cd frontend
npm ci
npm run dev
```
Other commands:
- `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`, `npx playwright test` (in `frontend/`).
- `.\.venv\Scripts\python.exe scripts\monitor.py`: the read-only monitoring report.
- `.\.venv\Scripts\python.exe scripts\daily_job.py --dry-run`: shows what would be saved, and writes nothing.

The training data is not in the repository. `scripts/download_data.py` downloads it into `data/raw/`, which is git-ignored.

CI (`.github/workflows/ci.yml`) runs on every push and pull request: all Python tests against a throwaway
PostgreSQL, failing if any test is skipped; website lint, types, tests, build and an end-to-end test; and a Docker build. It uses no secrets and no live websites.

## Project layout
| Folder | What is in it |
|---|---|
| `src/kalkihawa/` | data loading, features, model, live job, monitoring; `api/` is the read-only API, `assistant/` the assistant and its guard |
| `scripts/` | command-line steps (download, reports, daily job, monitor, ...) |
| `tests/` | pytest tests, using saved sample files, never live websites |
| `config/` | cities, the frozen model config, the model file hashes and CPCB's health statements |
| `scheduler/` | the Cloudflare Worker that starts the daily job on time |
| `models/phase3b/` | the 10 frozen XGBoost models (hashes checked on load) |
| `db/` | PostgreSQL schema (insert-only tables) |
| `reports/`, `docs/` | every result and decision, phase by phase |
| `frontend/` | the website |

## Data credits and licences
- **AQI:** daily bulletins of the Central Pollution Control Board (CPCB), Government of India, compiled by
  [UrbanEmissions.info](https://github.com/urbanemissionsinfo/AQI_bulletins). The data is under
  [GODL-India](https://www.data.gov.in/Godl). Newer days are read from the same CPCB bulletin PDFs. The
  UrbanEmissions code (GPL-3.0) is not used, only their CSV.
- **Weather:** [Weather data by Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://open-meteo.com/en/licence).
  The free API tier is for non-commercial use.
- **City coordinates:** Open-Meteo geocoding (GeoNames data, CC BY 4.0).
- **Font:** Anek Devanagari, SIL Open Font License 1.1 (via Fontsource).
- **This project's own licence:** [MIT](LICENSE), (c) 2026 Divya Bharti. It covers only the code in this
  repository. The AQI data, the weather data and the font keep their own licences, listed above.

More detail: `docs/data_sources.md`.
