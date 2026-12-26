// Screenshots of the REAL page with REAL data: npm run page-screenshots   (only the daytime state: add -- daytime)
// Serves the production build (dist/) with `vite preview`, forwarding /api to the local API, and opens it in
// Microsoft Edge. Nothing is invented: every number on the screenshots comes from the local API.
//   - normal: the docker API on :8000 (real database)
//   - stale:  scripts/dev_api_shifted_clock.py on :8011 (same real database, clock moved forward to 10:00 IST
//             tomorrow, so "tomorrow" has no saved forecast yet); a note on the image says so
//   - API down: /api forwarded to a port where nothing listens; a note on the image says so
//   - daytime: dev_api_shifted_clock.py --at 2026-12-24T13:00 on :8012 (the local database has today's forecast for
//             that day, made the evening before, but none for the next day yet); a note on the image says so.
//             A missed day: --at 2026-12-25T10:00 on :8013 (neither today's nor tomorrow's forecast exists)
// The API allows a limited number of requests per minute, so page loads are paced.
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';
import { chromium } from '@playwright/test';
import { preview } from 'vite';

const OUT = 'screenshots';
const VIEWPORT = { phone: { width: 360, height: 780 }, desktop: { width: 1440, height: 900 }, wide: { width: 1920, height: 1080 } };
const PYTHON = '../.venv/Scripts/python.exe';
const REQUESTS_PER_MINUTE = 50; // stay under the API's limit (API_RATE_LIMIT_PER_MINUTE in .env)

const sent = [];
async function pace(next) {
  for (;;) {
    const now = Date.now();
    while (sent.length && now - sent[0] > 61_000) sent.shift();
    if (sent.length + next <= REQUESTS_PER_MINUTE) return;
    await sleep(1000);
  }
}

async function startPreview(port, apiTarget) {
  process.env.KALKIHAWA_API_PROXY = apiTarget;
  return preview({ preview: { port, strictPort: true, proxy: { '/api': apiTarget } }, logLevel: 'error' });
}

async function waitForApi(url) {
  let last = '';
  for (let i = 0; i < 120; i++) {
    try {
      const r = await fetch(url);
      if (r.ok) return;
      last = `HTTP ${r.status}`;
    } catch (e) { last = String(e.cause ?? e); }
    await sleep(500);
  }
  throw new Error(`API did not answer at ${url} (last: ${last})`);
}

/** Load the page, wait until nothing is loading, then save a full-page shot (and, on a phone, the first screen). */
async function shoot(browser, base, { name, city, lang, device, theme = 'light', note }) {
  await pace(7);
  const page = await browser.newPage({ viewport: VIEWPORT[device], deviceScaleFactor: 2, reducedMotion: 'reduce', colorScheme: theme });
  page.on('request', (r) => { if (r.url().includes('/api/')) sent.push(Date.now()); });
  const problems = [];
  page.on('console', (m) => { if (m.type() === 'error') problems.push(m.text()); });
  page.on('pageerror', (e) => problems.push(e.message));
  await page.goto(`${base}/?city=${encodeURIComponent(city)}${lang === 'hi' ? '&lang=hi' : ''}`);
  await page.waitForFunction(() => !document.querySelector('[aria-busy="true"], [role="status"]'), null, { timeout: 20_000 });
  await page.evaluate(() => document.fonts.ready);
  if (note) {
    await page.evaluate((text) => {
      const p = document.createElement('p');
      p.textContent = text;
      p.style.cssText = 'position:fixed;z-index:99;left:0;right:0;bottom:0;margin:0;padding:.4rem .8rem;background:#fff;color:#000;'
        + 'font:600 13px/1.3 system-ui,sans-serif;border-top:3px dashed #000';
      document.body.append(p);
    }, note);
  }
  await page.waitForTimeout(300);
  const facts = await page.evaluate(() => {
    const hero = document.querySelector('.hero').getBoundingClientRect();
    const next = document.querySelector('main .section-title')?.getBoundingClientRect();
    // layout checks on the real page: all hero text ends above the haze band, and the sun's glow touches no text
    const heroEl = document.querySelector('.hero');
    const probe = document.createElement('div');
    probe.style.cssText = 'position:absolute;height:var(--below);width:1px;visibility:hidden';
    heroEl.append(probe);
    const bandTop = hero.bottom - probe.getBoundingClientRect().height;
    probe.remove();
    const sunBox = document.querySelector('.sky-sun').getBoundingClientRect();
    const sun = { x: sunBox.left + sunBox.width / 2, y: sunBox.top + sunBox.height / 2, r: sunBox.width / 2 };
    let textBottom = 0, sunGap = Infinity;
    for (const el of document.querySelectorAll('.hero-inner p, .hero-inner h1, .hero-inner h2, .hero-inner h3, .hero-inner li, '
      + '.hero-inner select, .hero-inner button, .hero-inner .scale')) {
      const r = el.getBoundingClientRect();
      if (!r.width) continue;
      textBottom = Math.max(textBottom, r.bottom);
      const dx = Math.max(r.left - sun.x, 0, sun.x - r.right), dy = Math.max(r.top - sun.y, 0, sun.y - r.bottom);
      sunGap = Math.min(sunGap, Math.hypot(dx, dy) - sun.r);
    }
    return { heroHeight: Math.round(hero.height), nextTitleTop: next ? Math.round(next.top) : null, viewport: innerHeight,
      aboveBand: Math.round(bandTop - textBottom), sunGap: Math.round(sunGap),
      reasonsBeside: !!document.querySelector('.hero-aside') };
  });
  if (device === 'phone') await page.screenshot({ path: `${OUT}/${name}-first-screen.png` });
  await page.screenshot({ path: `${OUT}/${name}.png`, fullPage: true });
  const layoutOk = facts.aboveBand >= 0 && facts.sunGap > 0;
  if (!layoutOk) layoutProblems++;
  console.log(`${name.padEnd(34)} hero ${facts.heroHeight}px, next heading at ${facts.nextTitleTop}px of ${facts.viewport}px; `
    + `text ends ${facts.aboveBand}px above the haze, sun ${facts.sunGap}px from text${facts.reasonsBeside ? ', reasons beside the forecast' : ''} `
    + (layoutOk ? 'OK' : 'LAYOUT PROBLEM')
    + (problems.length ? `  PAGE ERRORS: ${problems.join(' | ')}` : ''));
  await page.close();
}

let layoutProblems = 0;
mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ channel: 'msedge' });
const servers = [];
let shifted;
/** Start the real API with its clock set to a fixed IST time, and a preview server that forwards /api to it. */
async function startApiAt(at, apiPort, previewPort) {
  const api = spawn(PYTHON, ['../scripts/dev_api_shifted_clock.py', '--at', at, '--port', String(apiPort)], { stdio: 'inherit' });
  started.push(api);
  await waitForApi(`http://127.0.0.1:${apiPort}/api/v1/health`);
  servers.push(await startPreview(previewPort, `http://127.0.0.1:${apiPort}`));
  return `http://localhost:${previewPort}`;
}

const started = [];
const onlyDaytime = process.argv.includes('daytime');
try {
  if (!onlyDaytime) await everyOtherState();
  // 4. daytime: today's forecast, made yesterday evening (real database, API clock at 13:00 IST on 24 December)
  const day = await startApiAt('2026-12-24T13:00', 8012, 4183);
  const dayNote = 'Screenshot setup: the API clock was set to 13:00 IST on 24 December 2026 (real database), to show the daytime state.';
  for (const [device, lang, theme] of [['phone', 'en', 'light'], ['phone', 'hi', 'light'], ['desktop', 'en', 'light'], ['desktop', 'hi', 'light'],
    ['phone', 'en', 'dark'], ['desktop', 'hi', 'dark'], ['wide', 'en', 'light']]) {
    await shoot(browser, day, { name: `daytime-jaipur-${device}-${lang}${theme === 'dark' ? '-dark' : ''}`, city: 'Jaipur', lang, device, theme, note: dayNote });
  }
  await shoot(browser, day, { name: 'daytime-delhi-desktop-en', city: 'Delhi', lang: 'en', device: 'desktop', note: dayNote });
  // a missed day: no forecast for today or tomorrow, so the hero is short and shows no number
  const missed = await startApiAt('2026-12-25T10:00', 8013, 4184);
  const missedNote = 'Screenshot setup: the API clock was set to 10:00 IST on 25 December 2026 (real database): no forecast for today or tomorrow.';
  for (const [device, lang] of [['phone', 'en'], ['phone', 'hi'], ['desktop', 'en']]) {
    await shoot(browser, missed, { name: `missed-day-jaipur-${device}-${lang}`, city: 'Jaipur', lang, device, note: missedNote });
  }
} finally {
  await browser.close();
  for (const s of servers) await new Promise((resolve) => s.httpServer.close(resolve));
  shifted?.kill();
  for (const p of started) p.kill();
}

async function everyOtherState() {
  // 1. real data from the docker API
  await waitForApi('http://127.0.0.1:8000/api/v1/health');
  servers.push(await startPreview(4180, 'http://127.0.0.1:8000'));
  for (const city of ['Jaipur', 'Delhi', 'Hyderabad']) {
    for (const device of ['phone', 'desktop']) {
      for (const lang of ['en', 'hi']) {
        await shoot(browser, 'http://localhost:4180', { name: `${city.toLowerCase()}-${device}-${lang}`, city, lang, device });
      }
    }
  }
  await shoot(browser, 'http://localhost:4180', { name: 'delhi-phone-en-dark', city: 'Delhi', lang: 'en', device: 'phone', theme: 'dark' });
  await shoot(browser, 'http://localhost:4180', { name: 'hyderabad-desktop-hi-dark', city: 'Hyderabad', lang: 'hi', device: 'desktop', theme: 'dark' });
  await shoot(browser, 'http://localhost:4180', { name: 'jaipur-desktop-en-dark', city: 'Jaipur', lang: 'en', device: 'desktop', theme: 'dark' });
  await shoot(browser, 'http://localhost:4180', { name: 'jaipur-phone-hi-dark', city: 'Jaipur', lang: 'hi', device: 'phone', theme: 'dark' });
  await shoot(browser, 'http://localhost:4180', { name: 'delhi-wide-en', city: 'Delhi', lang: 'en', device: 'wide' });
  await shoot(browser, 'http://localhost:4180', { name: 'hyderabad-wide-hi-dark', city: 'Hyderabad', lang: 'hi', device: 'wide', theme: 'dark' });

  // 2. stale: the same database, API clock moved to 10:00 IST tomorrow
  const now = new Date();
  const istNow = new Date(now.getTime() + 5.5 * 3600e3);
  const tomorrow10 = Date.UTC(istNow.getUTCFullYear(), istNow.getUTCMonth(), istNow.getUTCDate() + 1, 10, 0) - 5.5 * 3600e3;
  const hours = ((tomorrow10 - now.getTime()) / 3600e3).toFixed(3);
  shifted = spawn(PYTHON, ['../scripts/dev_api_shifted_clock.py', '--hours', hours, '--port', '8011'], { stdio: 'inherit' });
  await waitForApi('http://127.0.0.1:8011/api/v1/health');
  servers.push(await startPreview(4181, 'http://127.0.0.1:8011'));
  const staleNote = 'Screenshot setup: the API clock was moved forward to 10:00 IST tomorrow (real database), to show the stale state.';
  for (const device of ['phone', 'desktop']) {
    await shoot(browser, 'http://localhost:4181', { name: `stale-jaipur-${device}-en`, city: 'Jaipur', lang: 'en', device, note: staleNote });
  }
  await shoot(browser, 'http://localhost:4181', { name: 'stale-jaipur-phone-hi', city: 'Jaipur', lang: 'hi', device: 'phone', note: staleNote });

  // 3. API down: nothing listens on this port
  servers.push(await startPreview(4182, 'http://127.0.0.1:8999'));
  const downNote = 'Screenshot setup: the API address points to a port where nothing is running, to show the API-down state.';
  for (const device of ['phone', 'desktop']) {
    await shoot(browser, 'http://localhost:4182', { name: `api-down-${device}-en`, city: 'Jaipur', lang: 'en', device, note: downNote });
  }
  await shoot(browser, 'http://localhost:4182', { name: 'api-down-phone-hi', city: 'Jaipur', lang: 'hi', device: 'phone', note: downNote });
}
console.log(layoutProblems ? `${layoutProblems} screenshot(s) with a layout problem` : 'Layout checks passed on every screenshot');
process.exitCode = layoutProblems ? 1 : 0;
