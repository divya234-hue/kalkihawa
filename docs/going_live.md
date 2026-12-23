# Going live: checklist (Phase 4A)

Never paste a connection string or password into a chat, an issue, a commit or a log.
Everything secret goes in `.env` on your computer and in GitHub Secrets.

## Variable names
| Name | Where | What |
|---|---|---|
| `DATABASE_ADMIN_URL` | `.env` on your computer only | Neon **owner** connection (role `neondb_owner`). Only `scripts/db_setup.py` uses it. Never in GitHub. |
| `KALKIHAWA_JOB_PASSWORD` | `.env` on your computer only | Password that `db_setup.py` gives the limited user `kalkihawa_job`. |
| `KALKIHAWA_API_PASSWORD` | `.env` on your computer only | Password that `db_setup.py` gives the read-only API user `kalkihawa_api` (Phase 4B). `db_setup.py` now needs it too. |
| `API_DATABASE_URL` | `.env` (local API) and later the API host's settings | Connection as the **read-only** user `kalkihawa_api`. Only the API uses it. Not a GitHub Secret. |
| `DATABASE_URL` | `.env` (for local runs) **and** GitHub Secret `DATABASE_URL` | Connection as the **limited** user `kalkihawa_job`. The daily job uses only this. |
| `TEST_DATABASE_URL` | `.env` | Local Docker test database (must end in `_test`; pytest wipes it). Never Neon. |
| `LOCAL_PG_PASSWORD` | `.env` | Local Docker password only. |

GitHub needs exactly **one** secret: `DATABASE_URL`.

## Steps
1. **Commit and push** this phase (you do this). Check in the Actions tab that "Daily job" exists.
2. **Local tests pass**: `docker compose up -d`, then `.\.venv\Scripts\python.exe -m pytest -q` (no skipped database tests).
3. **Neon owner URL in `.env`**: in the Neon console, open your project, click *Connect*, choose the role
   `neondb_owner`, turn **off** "Connection pooling" (use the direct connection), copy the string and paste it
   **into `.env`** as `DATABASE_ADMIN_URL=...`. It already contains `sslmode=require`.
4. **Job password in `.env`**: make one and write it straight into `.env` (it is not shown on screen):
   ```powershell
   .\.venv\Scripts\python.exe -c "import secrets; open('.env','a').write('\nKALKIHAWA_JOB_PASSWORD=' + secrets.token_urlsafe(24) + '\n')"
   ```
   If `.env` already has a `KALKIHAWA_JOB_PASSWORD` line (the local one), delete the old line first.
   Do the same for the API user (Phase 4B), because `db_setup.py` now creates both users:
   ```powershell
   .\.venv\Scripts\python.exe -c "import secrets; open('.env','a').write('\nKALKIHAWA_API_PASSWORD=' + secrets.token_urlsafe(24) + '\n')"
   ```
5. **Create the tables and the limited job user on Neon** (from your computer):
   ```powershell
   .\.venv\Scripts\python.exe scripts\db_setup.py
   ```
   Check the output: host is your Neon host, every table shows `kalkihawa_job may: INSERT, SELECT` and `kalkihawa_api may: SELECT`.
6. **Job URL**: copy your `DATABASE_ADMIN_URL`, change only the user and password part to
   `kalkihawa_job:<the KALKIHAWA_JOB_PASSWORD value>`, and save it in `.env` as `DATABASE_URL=...`.
7. **Check the job user's limits on Neon** (it must fail to delete):
   ```powershell
   .\.venv\Scripts\python.exe -c "import os,psycopg; from dotenv import load_dotenv; load_dotenv(); c=psycopg.connect(os.environ['DATABASE_URL']); c.execute('DELETE FROM predictions')"
   ```
   Expected: `permission denied for table predictions`.
8. **GitHub Secret**: repository *Settings → Secrets and variables → Actions → New repository secret*,
   name `DATABASE_URL`, value = the same job URL. (Not the owner URL.)
9. **Dry run in Actions**: Actions → Daily job → Run workflow, leave "Dry run" ticked. Expect
   `"status": "ok"` and 10 `would insert into predictions` lines.
10. **One real manual run** between 18:00 and 21:00 IST: Run workflow with "Dry run" unticked. Then on your
    computer: `.\.venv\Scripts\python.exe scripts\db_setup.py --check` should show 10 predictions.
    Run it once more: still 10 (no duplicates).
11. **Switch on the schedule**: in `.github/workflows/daily-job.yml` remove the `#` in front of the four
    `schedule:` / `cron:` lines, commit, push.
12. **Failure emails**: GitHub → your profile → Settings → Notifications → Actions → "Only notify for failed
    workflows" with Email on. (Scheduled runs notify the person who last changed the cron lines.)
13. **Next morning**: the 18:15 run's actuals for yesterday appear (`--check` shows actuals growing by 10 a day).
    After a few days, `SELECT * FROM live_accuracy` shows live MAE next to persistence MAE.

## If something goes wrong
- A city keeps being skipped: `SELECT city, reason, created_at FROM skipped ORDER BY id DESC LIMIT 20;`
- Change of password: update `KALKIHAWA_JOB_PASSWORD` in `.env`, run `db_setup.py` again, then update
  `DATABASE_URL` in `.env` and in GitHub Secrets.
- Stop the job: put the `#` back in front of the schedule lines (or disable the workflow in the Actions tab).
- Notes: the rules (insert-only, database clock, no backfilling) are triggers owned by `neondb_owner`. The job
  user cannot remove them; the owner could, so keep the owner URL off GitHub.
