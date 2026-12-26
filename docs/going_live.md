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
13. **Next morning**: the first evening run's actuals for yesterday appear (`--check` shows actuals growing by 10 a day).
    After a few days, `SELECT * FROM live_accuracy` shows live MAE next to persistence MAE.

## If something goes wrong
- A city keeps being skipped: `SELECT city, reason, created_at FROM skipped ORDER BY id DESC LIMIT 20;`
- Change of password: update `KALKIHAWA_JOB_PASSWORD` in `.env`, run `db_setup.py` again, then update
  `DATABASE_URL` in `.env` and in GitHub Secrets.
- Stop the job: disable the "Daily job" workflow in the Actions tab (this also stops the Worker's runs,
  because GitHub refuses to start a disabled workflow), or put the `#` back in front of the schedule lines
  and remove the Worker's Cron Triggers.
- Notes: the rules (insert-only, database clock, no backfilling) are triggers owned by `neondb_owner`. The job
  user cannot remove them; the owner could, so keep the owner URL off GitHub.

## Scheduler: who starts the daily job (since 2026-12-26)

**What happened.** On 2026-12-25 GitHub started the 20:30 IST scheduled run at **01:49 IST the next day**. The job
looked for that day's bulletin, which did not exist yet, and failed. GitHub's schedule cannot be trusted for the
18:00–21:00 IST window, so:

1. **The job checks the IST time itself** (`kalkihawa/live_job.py: run_window`).
   - A real run that starts **before 17:30 IST** logs `outside_run_window`, writes nothing (it does not even
     connect to the database) and exits 0, so it is not a failure. Manual **dry runs work at any time**.
   - A run at or after **20:15 IST** is the day's **final run**: a city still without a prediction then fails the
     job and GitHub emails you. It no longer matters which schedule line fired.
2. **A Cloudflare Worker starts the job on time** (`scheduler/`). Cron Triggers at **18:20, 19:20 and 20:20 IST**
   (12:50, 13:50, 14:50 UTC) call GitHub's `workflow_dispatch` API for `daily-job.yml` on `main` with
   `dry_run = false`. Temporary errors are retried; logs show status codes only, never the token. The Worker has
   no web address: only a `scheduled` handler, `workers_dev = false`, `preview_urls = false`, no routes.
3. **GitHub's own schedule is only a backup**, at 18:37, 19:37 and 20:37 IST (13:07, 14:07, 15:07 UTC), away from
   the start of the hour when GitHub is busiest. Two runs at once are safe: one holds the run lock and the other
   does nothing, and predictions are insert-only.
4. **The 20:45 IST alert** comes from Healthchecks.io (free), which does not depend on GitHub or Cloudflare. After a
   real run with all 10 predictions saved, the workflow pings a secret URL. If no ping has arrived by 20:45 IST,
   Healthchecks.io emails you, even if no run started at all.

### Setup steps (you do these; kept here for renewing the token or setting it up again)
**A. Fine-grained GitHub token for the Worker**
1. GitHub → your picture → *Settings* → *Developer settings* → *Personal access tokens* → *Fine-grained tokens* →
   *Generate new token*.
2. Name `kalkihawa-scheduler`. **Expiration**: a date (for example 90 days; GitHub allows at most one year).
   Put a reminder in your calendar one week before that date. The Worker also logs
   `RENEW THE GITHUB TOKEN` in its last 14 days.
3. **Repository access** → *Only select repositories* → `divya234-hue/kalkihawa` only.
4. **Permissions** → *Repository permissions* → **Actions: Read and write**. Leave everything else at *No access*
   (GitHub adds *Metadata: Read-only* by itself; that is required and fine).
5. *Generate token*. Do not paste it anywhere except the command in step B3, and close the page afterwards.

**B. Deploy the Worker** (free Cloudflare account; in PowerShell, from the repo folder)
1. `cd scheduler`, then `node --test` (12 tests with fake GitHub responses).
2. `npx wrangler@latest login` (opens the browser).
3. `npx wrangler@latest secret put GITHUB_TOKEN` and paste the token **into that prompt** (it is not shown).
   If wrangler first asks to create the Worker, say yes.
4. `npx wrangler@latest deploy`. Check the output lists the three schedules and **no** URL.
5. Next evening: Cloudflare dashboard → Workers → `kalkihawa-scheduler` → Logs: expect
   `dispatch attempt 1: status 204`, and in GitHub Actions a "Daily job" run started by `workflow_dispatch`.

**C. The 20:45 IST alert (Healthchecks.io)**
1. Sign up at healthchecks.io (Hobbyist plan, free) with your email address; email alerts go there.
2. *Add Check* → name `kalkihawa-daily`. Schedule: **Cron**, expression `0 12 * * *`, time zone **UTC**
   (12:00 UTC = 17:30 IST). Grace time **3 hours 15 minutes**, so it alerts at 15:15 UTC = **20:45 IST**.
3. Copy the check's ping URL. GitHub → repository *Settings* → *Secrets and variables* → *Actions* → *New
   repository secret*: name `HEALTHCHECK_PING_URL`, value the ping URL.
4. Until that secret exists the workflow prints `HEALTHCHECK_PING_URL not set: no ping` and nothing else changes.
5. Healthchecks' docs do not spell out exactly how the grace time works with a cron schedule, so check it once:
   the day after setting it up, the check should be green after the evening run, and its "expected" time in
   the dashboard should be 20:45 IST.
