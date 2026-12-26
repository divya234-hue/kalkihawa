# Phase 4A: daily live pipeline (Step 2 plan, not built yet)

Model version `phase3b` is frozen: model files are loaded with `final_model.load_model_version("phase3b")`,
which checks the SHA-256 of all 11 files in `models/phase3b/` against `config/model_phase3b.json`.

## Daily job (GitHub Actions, scheduled)
- Runs at 18:15, 19:15 and 20:30 IST (12:45, 13:45, 15:00 UTC). GitHub can delay or drop scheduled runs,
  so later runs retry whatever is still missing. Every run is safe to repeat.
  **Changed on 2026-12-26** (GitHub started a run at 01:49 IST): a Cloudflare Worker now starts the job at
  18:20, 19:20 and 20:20 IST, GitHub's schedule is a backup, and the job decides from the IST time. See
  `docs/going_live.md`, section "Scheduler".
- D = today in IST, T = D + 1. The job only ever predicts T. It never predicts a past date, so a prediction can
  never be backfilled as live.
- A prediction created after 21:00 IST on D is saved with `is_live = false` and is excluded from live accuracy.
- Per city: read D's bulletin, check, fetch the forecast, build features, predict, explain, insert.
  One city failing (or being skipped) does not stop the others.
- The same run also stores D's bulletin values as the ACTUALS for target date D.
- Exit code 1 (so GitHub emails a failure) on any unexpected error, or if the LAST run of the day still has a
  city without a prediction. A not-yet-published bulletin at 18:15 is logged, not a failure.
- Timeouts and retries: `kalkihawa/http_client.py` (3 retries with backoff on 429/5xx, never on 404).
- Structured logs: one JSON line per event (`run_id, city, target_date, step, status, reason, duration_ms`).
- Secrets: `DATABASE_URL` only in `.env` locally and in GitHub Secrets in Actions.

## No prediction (logged reason, never a guess) when
- The PDF is HTML or missing, or its date is not D (wrong-date bulletin: all cities skipped).
- A city is missing or appears twice in the bulletin, or its AQI is outside 0–500.
- Fewer than 21 forecast hours for T's window, or for D's window (used by the change features).
- An AQI history feature that training also required is missing (same rules as training: today's AQI must exist).

## Tables (PostgreSQL)
```
job_runs         run_id (uuid PK), github_run_id, started_at, finished_at, status, cities_ok, cities_skipped
predictions      id PK, run_id FK, city, target_date, model_version, bulletin_date,
                 predicted_aqi, predicted_change, aqi_today, persistence_aqi, warning_level ('none'|'Caution'|'Alert'),
                 shap_base, shap_values (jsonb: feature -> value), features (jsonb, the exact model inputs),
                 weather_hours_not_day1 (int, hours equal to the latest forecast),
                 sources (jsonb: PDF URL + PDF sha256, Open-Meteo URL, fetched_at),
                 created_at (timestamptz, set by the database), is_live (bool)
                 UNIQUE (city, target_date, model_version)
actuals          city, date, aqi, category, stations, source, pdf_sha256, fetched_at   PRIMARY KEY (city, date)
skipped          id PK, run_id FK, city, target_date, reason, created_at
```
- Insert-only: inserts use `ON CONFLICT DO NOTHING`, so running twice makes no duplicates. A database trigger
  rejects any UPDATE or DELETE on `predictions` and `actuals`; the job's database user has INSERT/SELECT only.
- If a later bulletin disagrees with a stored actual, it is logged in `skipped`, never overwritten.
- Live accuracy = a view joining `predictions WHERE is_live` with `actuals`: live MAE next to persistence MAE.
- Warning level uses the frozen rules: Alert if predicted > 190, Caution if predicted > 100.

## Free PostgreSQL options (checked 2026-12-23; free tiers change, check before signing up)
| Service | Free plan (as published) | Notes for this project |
|---|---|---|
| Neon | 1 GB storage per project, 100 CU-hours/month, idle compute sleeps after 5 min | Recommended: no pausing of the project, wakes on the next query |
| Supabase | 0.5 GB database, 2 active projects | Pauses after about a week of low activity (the daily job keeps it active) |
| Aiven | 1 GB storage, 1 CPU, 20 connections, 1 free PostgreSQL service | No time limit; not meant for production |
Expected size: about 3,650 prediction rows per year with SHAP values, a few MB.

## Docker
- `docker-compose.yml` with PostgreSQL 16 for local development and tests; the same SQL schema file is used everywhere.
- Tests run against that local database (and a PostgreSQL service container in CI), never the real one.

## Tests (saved sample files only, no live websites)
- `tests/data/`: a real bulletin PDF (2026-12-23), an HTML "not a PDF" answer, a wrong-date PDF, and saved
  Open-Meteo JSON answers (complete, one hour missing, hours equal to latest).
- Running the job twice inserts nothing new; UPDATE/DELETE on predictions fails; one failing city still lets the
  other nine through; a run after 21:00 IST is stored with is_live = false; a past target date is refused.

## As built (Step 2), differences from the plan above
- PostgreSQL 17 (Neon's default) instead of 16, locally via `docker-compose.yml`.
- Insert-only is enforced by **statement-level** triggers, so even an UPDATE/DELETE/TRUNCATE that would touch
  no rows is refused. The job user also has no UPDATE/DELETE rights.
- The database also refuses a prediction whose bulletin date is not today in IST, and sets `created_at` and
  `is_live` itself from `public.kalkihawa_now()`, which only the owner can change (tests replace it).
- A later bulletin that disagrees with a stored actual goes to its own table `actual_conflicts`.
- Older bulletins (D-6 .. D-1) are read from the `actuals` table when all cities are there, so a normal run
  downloads one PDF; missing days are downloaded and stored. `scripts/fetch_actuals.py` fills gaps on purpose.
- Dry run: `scripts/daily_job.py --dry-run` prints every row it would insert and never connects to a database.
- Going live: `docs/going_live.md`.

## Reliability fixes (before going live)
- `http_client.get`: one total time limit per download (all tries, waits and the body). Retries only
  temporary problems (no connection, timeout, dropped mid-file, HTTP 429 and 5xx) with waits of 2, 4, 8 s,
  or what the server's Retry-After asks. 404 is never retried. Limits: PDF 90 s, weather 60 s.
- One Open-Meteo request for all cities; each answer must be within 0.25° of its own city or it is refused.
- Run budget 15 minutes (`MAX_RUN_SECONDS`); the GitHub job is stopped at 25 minutes (`timeout-minutes`).
- No overlap: GitHub `concurrency` queues runs, and each run takes a PostgreSQL advisory lock first. A second
  run finds the lock taken and does nothing. The lock ends with the connection, so a killed run never blocks
  the next one; rows it already saved are complete (one transaction each) and the next run does the rest.
