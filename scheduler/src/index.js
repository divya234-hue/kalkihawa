// KalKiHawa scheduler: a Cloudflare Worker that starts the daily GitHub job on time.
//
// Why: GitHub's own schedule can start hours late (a 20:30 IST run once started at 01:49 IST the next day).
// Cloudflare Cron Triggers (wrangler.toml) fire at 18:20, 19:20 and 20:20 IST. Each one asks GitHub to run
// .github/workflows/daily-job.yml on main with dry_run = false (the workflow_dispatch API).
//
// Safety:
// - The token comes only from the Worker secret GITHUB_TOKEN. It is never logged: logs show status codes only.
// - There is NO web endpoint: this Worker has only a `scheduled` handler (no `fetch`), and wrangler.toml turns
//   off the workers.dev address and preview URLs and has no routes. Nobody on the web can trigger it.
// - Temporary GitHub errors (429, 5xx, network) are retried with growing waits; Retry-After is respected.

export const REPO = 'divya234-hue/kalkihawa';
export const WORKFLOW = 'daily-job.yml';
export const DISPATCH_URL = `https://api.github.com/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`;
export const TEMPORARY = new Set([429, 500, 502, 503, 504]);
export const WAITS_MS = [2_000, 4_000, 8_000]; // waits before attempts 2, 3 and 4
export const MAX_WAIT_MS = 60_000; // never wait longer than this, whatever Retry-After says
export const RENEW_WARNING_DAYS = 14;

const realSleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Ask GitHub to start the daily job. Returns GitHub's status code; throws (status code only) if it never accepts. */
export async function dispatchDailyJob(token, { fetchFn = fetch, sleep = realSleep, log = console.log, now = () => new Date() } = {}) {
  if (!token) throw new Error('the GITHUB_TOKEN secret is not set');
  const request = {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'kalkihawa-scheduler',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ ref: 'main', inputs: { dry_run: 'false' } }),
  };
  const attempts = WAITS_MS.length + 1;
  for (let attempt = 1; attempt <= attempts; attempt++) {
    let status = null;
    let retryAfter = null;
    try {
      const response = await fetchFn(DISPATCH_URL, request);
      status = response.status;
      retryAfter = response.headers.get('retry-after');
      warnIfTokenExpiresSoon(response.headers.get('github-authentication-token-expiration'), now(), log);
      log(`dispatch attempt ${attempt}: status ${status}`);
    } catch {
      log(`dispatch attempt ${attempt}: network error`); // the error text is not logged
    }
    if (status !== null && status >= 200 && status < 300) return status; // 204 (or 200): GitHub queued the run
    if (status !== null && !TEMPORARY.has(status)) throw new Error(`GitHub refused the dispatch: status ${status}`);
    if (attempt < attempts) await sleep(waitBeforeRetry(retryAfter, WAITS_MS[attempt - 1]));
  }
  throw new Error(`GitHub did not accept the dispatch after ${attempts} attempts`);
}

/** Retry-After in seconds, if GitHub sent one; otherwise our own growing wait. Never more than MAX_WAIT_MS. */
export function waitBeforeRetry(retryAfter, ownWaitMs) {
  const seconds = Number(retryAfter);
  const wait = retryAfter !== null && Number.isFinite(seconds) && seconds >= 0 ? seconds * 1000 : ownWaitMs;
  return Math.min(wait, MAX_WAIT_MS);
}

/** GitHub says when a fine-grained token expires (e.g. "2027-03-26 12:00:00 UTC"). Warn two weeks before. */
export function warnIfTokenExpiresSoon(header, now, log) {
  if (!header) return;
  const expires = new Date(header.replace(' UTC', 'Z').replace(' ', 'T'));
  if (Number.isNaN(expires.getTime())) return;
  const daysLeft = Math.floor((expires.getTime() - now.getTime()) / 86_400_000);
  if (daysLeft <= RENEW_WARNING_DAYS) {
    log(`RENEW THE GITHUB TOKEN: it expires on ${expires.toISOString().slice(0, 10)} (${daysLeft} days left)`);
  }
}

export default {
  // Called by Cloudflare at each Cron Trigger. A thrown error marks the invocation as failed in the dashboard.
  async scheduled(controller, env) {
    console.log(`cron "${controller.cron}" fired`);
    await dispatchDailyJob(env.GITHUB_TOKEN);
  },
};
