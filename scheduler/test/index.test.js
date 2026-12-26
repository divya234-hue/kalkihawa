// The scheduler Worker, tested with FAKE GitHub responses. Nothing is sent to GitHub. Run: node --test
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import worker, { DISPATCH_URL, dispatchDailyJob, MAX_WAIT_MS, waitBeforeRetry } from '../src/index.js';

const TOKEN = 'github_pat_FAKE_TOKEN_FOR_TESTS_0123456789';

/** A fake GitHub: answers with the given statuses in order ('network' = connection fails). */
function fakeGitHub(answers) {
  const calls = [];
  const fetchFn = async (url, request) => {
    calls.push({ url, request });
    const answer = answers[calls.length - 1];
    if (answer === 'network') throw new TypeError(`fetch failed for ${url} with ${request.headers.Authorization}`);
    const { status, headers = {} } = typeof answer === 'number' ? { status: answer } : answer;
    return new Response(status === 204 ? null : '{}', { status, headers });
  };
  return { fetchFn, calls };
}

function run(answers, now = new Date('2026-12-26T12:50:00Z')) {
  const github = fakeGitHub(answers);
  const waits = [];
  const logs = [];
  const promise = dispatchDailyJob(TOKEN, {
    fetchFn: github.fetchFn, sleep: async (ms) => { waits.push(ms); }, log: (line) => logs.push(line), now: () => now,
  });
  return { promise, github, waits, logs };
}

test('one 204: one call to the right URL, on main, with dry_run false', async () => {
  const { promise, github, waits, logs } = run([204]);
  assert.equal(await promise, 204);
  assert.equal(github.calls.length, 1);
  const { url, request } = github.calls[0];
  assert.equal(url, 'https://api.github.com/repos/divya234-hue/kalkihawa/actions/workflows/daily-job.yml/dispatches');
  assert.equal(url, DISPATCH_URL);
  assert.equal(request.method, 'POST');
  assert.deepEqual(JSON.parse(request.body), { ref: 'main', inputs: { dry_run: 'false' } });
  assert.equal(request.headers.Authorization, `Bearer ${TOKEN}`);
  assert.deepEqual(waits, []);
  assert.deepEqual(logs, ['dispatch attempt 1: status 204']);
});

test('temporary errors are retried with growing waits, then succeed', async () => {
  const { promise, github, waits, logs } = run([503, 502, 204]);
  assert.equal(await promise, 204);
  assert.equal(github.calls.length, 3);
  assert.deepEqual(waits, [2000, 4000]);
  assert.deepEqual(logs, ['dispatch attempt 1: status 503', 'dispatch attempt 2: status 502', 'dispatch attempt 3: status 204']);
});

test('a network error is retried, and its text (which could contain the token) is not logged', async () => {
  const { promise, github, logs } = run(['network', 204]);
  assert.equal(await promise, 204);
  assert.equal(github.calls.length, 2);
  assert.deepEqual(logs, ['dispatch attempt 1: network error', 'dispatch attempt 2: status 204']);
});

test('Retry-After is respected, but never more than 60 seconds', async () => {
  const short = run([{ status: 429, headers: { 'Retry-After': '7' } }, 204]);
  assert.equal(await short.promise, 204);
  assert.deepEqual(short.waits, [7000]);
  const long = run([{ status: 503, headers: { 'Retry-After': '300' } }, 204]);
  assert.equal(await long.promise, 204);
  assert.deepEqual(long.waits, [MAX_WAIT_MS]);
  assert.equal(waitBeforeRetry('not-a-number', 4000), 4000);
});

test('a permanent error (401, 403, 404, 422) is not retried, and the error shows the status code only', async () => {
  for (const status of [401, 403, 404, 422]) {
    const { promise, github, waits } = run([status, 204]);
    await assert.rejects(promise, { message: `GitHub refused the dispatch: status ${status}` });
    assert.equal(github.calls.length, 1);
    assert.deepEqual(waits, []);
  }
});

test('GitHub down for good: 4 attempts, then a failure (so Cloudflare marks the cron run as failed)', async () => {
  const { promise, github, waits } = run([500, 500, 500, 500, 204]);
  await assert.rejects(promise, { message: 'GitHub did not accept the dispatch after 4 attempts' });
  assert.equal(github.calls.length, 4);
  assert.deepEqual(waits, [2000, 4000, 8000]);
});

test('the token never appears in any log line or error message', async () => {
  const cases = [[204], ['network', 503, 204], [401], [500, 500, 500, 500]];
  for (const answers of cases) {
    const { promise, logs } = run(answers);
    const message = await promise.then(() => '', (error) => error.message);
    for (const text of [...logs, message]) assert.ok(!text.includes(TOKEN) && !text.includes('github_pat'), text);
  }
});

test('a missing secret fails clearly, without calling GitHub', async () => {
  const github = fakeGitHub([204]);
  await assert.rejects(dispatchDailyJob('', { fetchFn: github.fetchFn, log: () => {} }), { message: 'the GITHUB_TOKEN secret is not set' });
  assert.equal(github.calls.length, 0);
});

test('a token that expires within 14 days gives a renew warning (date only); a later one gives none', async () => {
  const soon = run([{ status: 204, headers: { 'github-authentication-token-expiration': '2027-01-05 12:00:00 UTC' } }]);
  await soon.promise;
  assert.ok(soon.logs.includes('RENEW THE GITHUB TOKEN: it expires on 2027-01-05 (9 days left)'), soon.logs.join('\n'));
  const later = run([{ status: 204, headers: { 'github-authentication-token-expiration': '2027-06-01 12:00:00 UTC' } }]);
  await later.promise;
  assert.deepEqual(later.logs, ['dispatch attempt 1: status 204']);
});

test('the Cron Triggers are 18:20, 19:20 and 20:20 IST, given in UTC', () => {
  const toml = readFileSync(new URL('../wrangler.toml', import.meta.url), 'utf8');
  const crons = JSON.parse(toml.match(/^crons = (\[.*\])$/m)[1]);
  const ist = crons.map((cron) => {
    const [minute, hour, ...rest] = cron.split(' ');
    assert.deepEqual(rest, ['*', '*', '*']); // every day
    const total = Number(hour) * 60 + Number(minute) + 330; // UTC + 5:30
    return `${String(Math.floor(total / 60) % 24).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
  });
  assert.deepEqual(ist, ['18:20', '19:20', '20:20']);
});

test('no public web endpoint: no fetch handler, no workers.dev, no preview URLs, no routes', () => {
  assert.deepEqual(Object.keys(worker), ['scheduled']);
  const toml = readFileSync(new URL('../wrangler.toml', import.meta.url), 'utf8');
  assert.match(toml, /^workers_dev = false$/m);
  assert.match(toml, /^preview_urls = false$/m);
  assert.doesNotMatch(toml, /^\s*routes?\s*=|^\s*\[\[?routes?\]?\]|^\s*route\s*=/m);
  assert.doesNotMatch(toml, /github_pat|ghp_|GITHUB_TOKEN\s*=/); // the token is a secret, never in the file
});

test('scheduled(): a cron firing dispatches the job with the GITHUB_TOKEN secret', async () => {
  const github = fakeGitHub([204]);
  const realFetch = globalThis.fetch;
  const realLog = console.log;
  const logs = [];
  globalThis.fetch = github.fetchFn;
  console.log = (line) => logs.push(line);
  try {
    await worker.scheduled({ cron: '50 12 * * *' }, { GITHUB_TOKEN: TOKEN });
  } finally {
    globalThis.fetch = realFetch;
    console.log = realLog;
  }
  assert.equal(github.calls.length, 1);
  assert.equal(github.calls[0].request.headers.Authorization, `Bearer ${TOKEN}`);
  assert.deepEqual(logs, ['cron "50 12 * * *" fired', 'dispatch attempt 1: status 204']);
});
