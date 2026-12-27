# Deploying KalKiHawa: free hosting options

Status: **deployed.** The website is on Cloudflare Pages at https://kalkihawa.pages.dev and the API on Render at
https://kalkihawa-api.onrender.com. The commands to rebuild and redeploy are in
[Rebuild and redeploy](#rebuild-and-redeploy). The comparison below is how the hosts were chosen. The limits below were read from each provider's own pages on 24 December 2026. Free plans change often, so
check the linked page again before signing up.

## What has to be hosted
| Part | What it is | Needs |
|---|---|---|
| Database | PostgreSQL | **Already chosen: Neon** (your project exists). Not changed here. |
| Daily job | `scripts/daily_job.py` | **Already chosen: GitHub Actions** (`.github/workflows/daily-job.yml`), started by the Cloudflare Worker in `scheduler/`, with GitHub's schedule as a backup (`docs/going_live.md`). |
| API | FastAPI in the `Dockerfile` (read-only, about 221 MB image) | A container or Python host that can reach Neon. Secret: `API_DATABASE_URL` (the SELECT-only user). Settings: `CORS_ORIGINS` = the website's address. |
| Website | `frontend/dist/` after `npm run build`: static files only | Any static host. Build setting `VITE_API_BASE` = the API's address + `/api/v1`, unless the host forwards `/api` to the API. |

Traffic is tiny: a few page views and about 6 small API calls per view, so every option below is enough for size.
The deciding points are **sleeping** (slow first answer), **card required**, and **non-commercial rules**.

## API options
| Host | Free plan (official) | Sleeps? | Card needed? | Notes for KalKiHawa |
|---|---|---|---|---|
| **Render**, free web service | 750 free instance hours per workspace per month; hours reset monthly; at the cap, free services are suspended until next month | Yes: after **15 minutes** without traffic; the next request wakes it in **about one minute** | Not stated on the pages read | Builds from the `Dockerfile`. One always-awake service would use about 720–744 h, so do not run a second free service. The first visit after a quiet spell waits about a minute: the website then says "The server is waking up" (English and Hindi) and retries every 5 s for up to 90 s before it shows "Can't reach the server" (`frontend/src/api/client.ts`). |
| **Koyeb**, free instance | One free instance per organization: 512 MB RAM, 0.1 vCPU, 2 GB SSD; regions **Frankfurt or Washington, D.C. only** | Yes: scales to zero after **1 hour** without traffic | Not stated on the pages read | Far from India (and possibly from your Neon region), so each request is slower. |
| **Google Cloud Run** | Request-based billing: first 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests free per month, per billing account | Scales to zero when idle (cold starts are short for a small image, but not measured here) | Yes: needs a Google Cloud billing account | Most generous allowance, but usage beyond it is billed at standard rates, so set a budget alert. |
| **Fly.io**, Free plan | Personal organization only; without a card a one-time $1 credit for 7 days; with a card $5 of usage each month; up to 3 Machines | Can stop idle Machines | Yes for the monthly $5 | Going over $5 moves the organization to paid and **the whole month is billed from the first cent**. Risky for a student account. |

## Website options
| Host | Free plan (official) | Notes |
|---|---|---|
| **Cloudflare Pages** | 500 builds per month, 1 concurrent build, 20-minute build timeout | Static sites; can also forward `/api` to the API with a small Worker or a redirect rule, but that is an extra part to learn. |
| **GitHub Pages** | Soft limits: 100 GB bandwidth per month, published site up to 1 GB, 10 builds per hour (not applied when you deploy with your own Actions workflow) | Lives next to the code. The site would be at `<user>.github.io/KalKiHawa/`, so Vite's `base` must be set to `/KalKiHawa/`. |
| **Netlify**, Free | 300 credits per month, hard limit; projects **pause** until the next billing cycle when used up; a production deploy costs 15 credits | 300 credits is about 20 production deploys a month before anything else, so deploy only from `main`. |
| **Vercel**, Hobby | Personal or **non-commercial use only**; 100 GB Fast Data Transfer and 1,000,000 function invocations per month; 100 deployments per day; a team over its limits can be paused | Fine for a student project; not if it ever becomes commercial. |

## Recommendation (for you to decide)
- **Simplest:** the API on **Render** (free, Docker, no new tools), and the website on **Cloudflare Pages** or **GitHub
  Pages**, with `VITE_API_BASE` pointing to the Render address. Accept the roughly one-minute wake-up after 15 quiet
  minutes and say so in the README.
- **If the wake-up is not acceptable:** Cloud Run, with a billing budget alert set to a small amount.
- Avoid Fly.io's free plan unless you watch usage closely (the whole month is billed once you pass $5).
- Choose the Neon region and the API region close together. Render and Koyeb list their regions on their pages;
  check which one is nearest your Neon project.

## Steps used for the first deploy (done)
1. Create the host account yourself. Never paste the database URL into chat or code. Put it only in the host's
   secret settings as `API_DATABASE_URL` (the SELECT-only `kalkihawa_api` user, see `docs/going_live.md`).
2. Set `CORS_ORIGINS` on the API to the website's exact address (for example `https://kalkihawa.pages.dev`).
3. Build the website with `VITE_API_BASE=https://<api-address>/api/v1`.
4. In `frontend/index.html`, `og:image` and `og:url` are full addresses on `https://kalkihawa.pages.dev`
   (link previews need a full address). If the site address ever changes, change both.
5. The README's "Live site" line has the address.
6. Check `/api/v1/health` from the website, then the stale and API-down states.

## Rebuild and redeploy
**Order: the API first, then the website.** The website reads fields the API added (for example `showing` for the
daytime state), so a new website on an old API shows the wrong state.

**1. The API (Render).** Render builds the `Dockerfile` from GitHub. After you commit and push to `main`, open the
service in the Render dashboard: if *Auto-Deploy* is on, a deploy starts by itself; if not, choose
*Manual Deploy* → *Deploy latest commit*. Wait until it says *Live*, then check (PowerShell):
```powershell
curl.exe -s "https://kalkihawa-api.onrender.com/api/v1/health"
curl.exe -s "https://kalkihawa-api.onrender.com/api/v1/forecast?city=Jaipur"
```
The first call can take about a minute if the service was asleep. The forecast answer must contain `"showing"`.

**2. The website (Cloudflare Pages).** In PowerShell, from the repo folder:
```powershell
cd frontend
npm ci
$env:VITE_API_BASE = "https://kalkihawa-api.onrender.com/api/v1"
npm run build
npx wrangler@latest pages deploy dist --project-name kalkihawa --branch main
Remove-Item Env:VITE_API_BASE
cd ..
```
- `npm run build` also makes the Hindi font subset, type-checks, and checks `dist/` has no design-preview content.
  Without `VITE_API_BASE` the site would call `/api/v1` on `pages.dev`, which does not exist.
- `--project-name kalkihawa` is the Pages project behind `kalkihawa.pages.dev`. If wrangler says the project does
  not exist, run `npx wrangler@latest pages project list` and use the name shown there.
- `--branch main` makes it the production deploy (the address above), not a preview address.
- If wrangler asks you to log in, run `npx wrangler@latest login` first.

**3. Check the live site.** Open https://kalkihawa.pages.dev in a private window. Before about 18:20 IST it should
show "Today's forecast, made yesterday evening"; after the evening run, tomorrow's forecast. In the browser's
developer tools (*Network*), the requests go to `kalkihawa-api.onrender.com`.

## Switch the assistant on and off (Render)
Set these in the Render dashboard: the `kalkihawa-api` service → *Environment* → *Environment Variables*. Saving
restarts the service. No value below is a secret except `LLM_API_KEY`. Type that one only into Render's form,
never into a file you commit or a chat.

| Setting name | Value to switch ON | Notes |
|---|---|---|
| `ASSISTANT_ENABLED` | `true` | The only on/off switch. Anything else, or not set, means off. |
| `LLM_API_KEY` | your Gemini key (secret) | Needed only when on. Without it the assistant gives standard answers only. |
| `ASSISTANT_MODEL` | `gemini-3.5-flash-lite` | Optional; this is the default. |
| `ASSISTANT_PER_VISITOR_PER_DAY` | `20` | Optional; this is the default. |
| `ASSISTANT_TOTAL_PER_DAY` | `100` | Optional; this is the default. |
| `TRUSTED_PROXY_HOPS` | `1` | How many proxies sit in front of the API. On Render it is 1 (Render's own proxy). Without it every visitor counts as one. |
| `CORS_ORIGINS` | `https://kalkihawa.pages.dev` | Already set. Must stay the website's exact address. |

**To switch it off:** set `ASSISTANT_ENABLED` to `false` (or delete it) and save. The website then hides the
"Ask about the forecast" section and the rest of the page works as before. `LLM_API_KEY` can stay or be deleted.

**Check after switching on** (PowerShell):
```powershell
curl.exe -s "https://kalkihawa-api.onrender.com/api/v1/assistant"
```
`"enabled":true` means it is on. Ask one question on the website from your phone (mobile data) and one from a laptop
(home Wi-Fi), then call it again: `visitors_today` should be 2. If it shows 1, check `TRUSTED_PROXY_HOPS`.

**How the visitor count works.** The API takes the visitor's address from the last `TRUSTED_PROXY_HOPS` entry of
the `X-Forwarded-For` header, which Render's proxy adds. A visitor who sends a fake header can add entries only to
the start, so the fake part is ignored. Uvicorn's own proxy-header handling is turned off in the `Dockerfile`
(`--no-proxy-headers`), so this one rule decides the address.

**Counts reset when Render restarts.** The daily counts are kept only in memory. A redeploy, a settings change, or
the free service going to sleep after 15 minutes without visitors starts them again from 0. So on a quiet day a
visitor can ask more than 20 questions, and the total can pass 100. Google's free-tier limit still applies: when
Gemini refuses, the visitor gets the standard answer.

## Sources (official pages)
- Render: [Do Render apps sleep or have cold starts?](https://render.com/articles/do-render-apps-sleep-or-have-cold-starts),
  [Render FAQ](https://render.com/docs/faq), [Free instance types](https://render.com/blog/free-tier),
  [Docker hosting](https://render.com/hosting/docker)
- Koyeb: [Instances](https://www.koyeb.com/docs/reference/instances), [Pricing FAQ](https://www.koyeb.com/docs/faqs/pricing)
- Google Cloud Run: [Cloud Run pricing](https://cloud.google.com/run/pricing),
  [Free Google Cloud features](https://docs.cloud.google.com/free/docs/free-cloud-features)
- Fly.io: [Free plan](https://docs.fly.io/about/free-plan), [Resource pricing](https://docs.fly.io/about/pricing)
- Cloudflare Pages: [Limits](https://developers.cloudflare.com/pages/platform/limits/)
- GitHub Pages: [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
- Netlify: [Credit-based pricing plans](https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/credit-based-pricing-plans/),
  [Pricing](https://www.netlify.com/pricing/)
- Vercel: [Hobby plan](https://vercel.com/docs/plans/hobby), [Limits](https://vercel.com/docs/limits),
  [Fair use guidelines](https://vercel.com/docs/limits/fair-use-guidelines), [Terms of Service](https://vercel.com/legal/terms)
