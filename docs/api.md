# Website API (Phase 4B)

Read-only FastAPI app in `src/kalkihawa/api/`. It **only reads** saved predictions (PostgreSQL, as the
SELECT-only user `kalkihawa_api`) and the locked 2026 test (committed files in `reports/`).
It never runs the model and never calls CPCB or Open-Meteo (a test checks that XGBoost, SHAP, pandas and the
downloaders are not even imported).

| Endpoint | What it returns |
|---|---|
| `GET /api/v1/health` | API and database status, last successful job and last job. 503 if the database is down. |
| `GET /api/v1/cities` | The 10 cities from `config/cities.json` (works without the database). |
| `GET /api/v1/forecast?city=` | Tomorrow's forecast: predicted AQI, category, warning, today's AQI, today's level and top 3 reasons, target date, created time, `stale`. |
| `GET /api/v1/overview` | Tomorrow's forecast for all cities, worst first; cities without one last. |
| `GET /api/v1/history?city=&days=` | Two separate lists: `live` (database, live predictions only) and `test_2026` (committed file). `days` 1–365. |
| `GET /api/v1/performance` | Live MAE vs persistence (live predictions only), plus the locked 2026 test summary and its weaknesses. |

Interactive documentation: `/api/v1/docs`.

## Rules the code follows
- **Only tomorrow's forecast is shown as tomorrow's.** If there is none, `available` is false, `stale` is true,
  `status` is `not_yet` (before 21:00 IST) or `missing` (after), and `last_available_target_date` says what exists.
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
