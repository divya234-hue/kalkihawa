# Website API (Phase 4B)

Read-only FastAPI app in `src/kalkihawa/api/`. It **only reads** saved predictions (PostgreSQL, as the
SELECT-only user `kalkihawa_api`) and the locked 2026 test (committed files in `reports/`).
It never runs the model and never calls CPCB or Open-Meteo (a test checks that XGBoost, SHAP, pandas and the
downloaders are not even imported).

| Endpoint | What it returns |
|---|---|
| `GET /api/v1/health` | API and database status, last successful job and last job. 503 if the database is down. |
| `GET /api/v1/cities` | The 10 cities from `config/cities.json` (works without the database). |
| `GET /api/v1/forecast?city=` | The current forecast (tomorrow's, or before it exists today's): predicted AQI, category, warning, the bulletin AQI it started from, today's level and top 3 reasons, target date, created time, `showing`, `stale`. |
| `GET /api/v1/overview` | The current forecast for all cities: tomorrow's first, then cities still showing today's, then cities with none; worst first in each group. Counts `showing_tomorrow`, `showing_today`, `showing_none`. |
| `GET /api/v1/history?city=&days=` | Two separate lists: `live` (database, live predictions only) and `test_2026` (committed file). `days` 1–365. |
| `GET /api/v1/performance` | Live MAE vs persistence (live predictions only), plus the locked 2026 test summary and its weaknesses. |
| `GET /api/v1/monitoring` | Read-only monitoring of the live record: live MAE vs persistence (all time and last 30 days), error per city, missed city-days with the logged reason, late runs and late predictions, and the share of weather hours that were not 1-day-lead values. "too few to judge" under 30 city-days. It only warns; nothing is retrained or changed. The same report prints with `scripts\monitor.py` (`--json` for JSON). |

Interactive documentation: `/api/v1/docs`.

## Rules the code follows
- **Only tomorrow's forecast is shown as tomorrow's.** `status` is always about tomorrow: `ok`, `not_yet` (none yet,
  before 21:00 IST) or `missing` (none, after 21:00 IST).
- **Daytime: today's forecast, labelled as today's.** `showing` says which forecast the answer holds:
  - `tomorrow`: tomorrow's forecast exists (normally from about 18:20 IST).
  - `today`: no forecast for tomorrow yet, but one for today, made yesterday evening. `target_date` is today,
    `today` is today's IST date, and `bulletin_date` (yesterday) is the bulletin it was based on, so `aqi_today` is
    that bulletin's AQI, and the reasons say "compared with <bulletin date>". `message` says so in plain words and
    when tomorrow's forecast arrives. `stale` is false: it is the newest forecast for a day that has not ended.
  - `none`: neither exists. `available` is false, `stale` is true, `last_available_target_date` says what exists.
    A forecast whose target date is before today is **never** returned as current.
  The page asks again when the tab becomes visible, so it switches to tomorrow's forecast once it is saved.
- **No warning is never called "safe".** The text says the forecast is at or below 100 and can be wrong.
- **Reasons are structured** (`group`, `kind`, `direction`, `size`) so the page can show Hindi or English.
  Today's level is a separate field (`todays_level`), never one of the top 3. They are the model's reasons,
  worded as "pushes AQI up/down compared with today", not proven causes.
  `model_base + todays_level + top_reasons + other_reasons_total = predicted_change` (signed).
- **Errors:** unknown city 404, bad input 422, database down 503, anything else 500 `{"detail": "internal error"}`.
  No internal messages, addresses or passwords in responses or logs.
- **CORS** from `CORS_ORIGINS`, GET only. **Cache** `API_CACHE_SECONDS` (Cache-Control header and a short
  in-memory copy). **Rate limit** `API_RATE_LIMIT_PER_MINUTE` per client (429 with Retry-After).
  **Logs:** one JSON line per request (time, method, path, status, ms), no IP address.

## Run it
```powershell
# the read-only user (once; needs KALKIHAWA_API_PASSWORD in .env)
.\.venv\Scripts\python.exe scripts\db_setup.py
# either directly ...
.\.venv\Scripts\uvicorn.exe kalkihawa.api.app:create_app --factory --port 8000 --app-dir src --no-access-log
# ... or in Docker (non-root user, read-only file system), together with the database
docker compose up -d --build
```
The 2026 test files are made once with `scripts\export_test_predictions.py`, which checks every number
against `reports/phase3b_test_results.md` before writing.

## Monitoring (Phase 4 night work, Part C)
`scripts\monitor.py` and `/api/v1/monitoring` use the same function, `kalkihawa.monitoring.monitoring_report`.
- **Live accuracy** counts only live predictions (saved before 21:00 IST) whose actual AQI is known. The average is
  over cities, like the 2026 test report. Under 30 city-days the verdict is "too few to judge" and no accuracy
  warning is given.
- **Missed city-days**: for every bulletin date with a job run (today left out, its runs may still be going),
  each city without a live prediction, with the reason from the `skipped` table, "only a late prediction",
  or "no prediction and no logged reason".
- **Late**: job runs that finished at or after 21:00 IST, and predictions the database marked `is_live = false`.
- **Weather lead**: hours of tomorrow's 21-hour window that were not true 1-day-lead forecasts. The normal (2 of 21)
  was measured on one day in Phase 4A step 1; a prediction above it gives a warning.
- Warnings are text only. Exit code 0 with warnings; 2 if the database cannot be reached.
