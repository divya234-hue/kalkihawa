// DEV ONLY. Screenshots of "Ask about the forecast" with the assistant switched ON LOCALLY and REAL answers:
//   node preview/assistant-screenshots.mjs
// Starts scripts/dev_api_shifted_clock.py (the real local database, clock at 2026-12-23 19:30 IST, when the saved
// forecasts are for tomorrow) with ASSISTANT_ENABLED=true just for this process, serves dist/ with vite preview, asks
// real questions (Google Gemini, free tier; the key is read from .env by the API and never printed here), and saves
// the section on a phone and a desktop. Then one shot of the page with the assistant OFF, for comparison.
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';
import { chromium } from '@playwright/test';
import { preview } from 'vite';

const OUT = 'screenshots';
const PYTHON = '../.venv/Scripts/python.exe';
const SHOTS = [
  { name: 'ask-jaipur-phone-en', device: { width: 360, height: 780 }, lang: 'en', theme: 'light', city: 'Jaipur', example: 0 },
  { name: 'ask-delhi-phone-hi', device: { width: 360, height: 780 }, lang: 'hi', theme: 'light', city: 'Delhi', example: 2 },
  { name: 'ask-hyderabad-desktop-en', device: { width: 1440, height: 900 }, lang: 'en', theme: 'light', city: 'Hyderabad', example: 1 },
  { name: 'ask-jaipur-desktop-hi-dark', device: { width: 1440, height: 900 }, lang: 'hi', theme: 'dark', city: 'Jaipur', example: 0 },
];

function startApi(port, enabled) {
  const env = { ...process.env, ASSISTANT_ENABLED: enabled ? 'true' : 'false' };
  const api = spawn(PYTHON, ['../scripts/dev_api_shifted_clock.py', '--at', '2026-12-23T19:30', '--port', String(port)],
    { env, stdio: ['ignore', 'inherit', 'inherit'] });
  return api;
}

async function waitFor(url) {
  for (let i = 0; i < 120; i++) {
    try { if ((await fetch(url)).ok) return; } catch { /* not up yet */ }
    await sleep(500);
  }
  throw new Error(`no answer from ${url}`);
}

mkdirSync(OUT, { recursive: true });
const api = startApi(8031, true);
const apiOff = startApi(8032, false);
const browser = await chromium.launch({ channel: 'msedge' });
try {
  await waitFor('http://127.0.0.1:8031/api/v1/health');
  await waitFor('http://127.0.0.1:8032/api/v1/health');
  const server = await preview({ preview: { port: 4181, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8031' } }, logLevel: 'error' });
  for (const shot of SHOTS) {
    const page = await browser.newPage({ viewport: shot.device, deviceScaleFactor: 2, reducedMotion: 'reduce', colorScheme: shot.theme });
    await page.goto(`http://localhost:4181/?city=${shot.city}${shot.lang === 'hi' ? '&lang=hi' : ''}`);
    const section = page.locator('section[aria-labelledby="ask-title"]');
    await section.waitFor({ timeout: 30_000 });
    await section.locator('.ask-examples button').nth(shot.example).click();
    await section.locator('.ask-answer').waitFor({ timeout: 60_000 });
    await page.evaluate(() => document.fonts.ready);
    const source = await section.locator('.ask-source').textContent();
    await section.screenshot({ path: `${OUT}/${shot.name}.png` });
    console.log(`${shot.name}: ${source}`);
    await page.close();
    await sleep(12_000); // stay well inside the free-tier rate limit
  }
  await server.close();
  const off = await preview({ preview: { port: 4182, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8032' } }, logLevel: 'error' });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
  await page.goto('http://localhost:4182/?city=Jaipur');
  await page.locator('#performance-title').waitFor({ timeout: 30_000 });
  await page.waitForFunction(() => !document.querySelector('[role="status"]'), null, { timeout: 30_000 });
  const shown = await page.locator('#ask-title').count();
  await page.screenshot({ path: `${OUT}/ask-off-desktop-en.png`, fullPage: true });
  console.log(`assistant off: "Ask about the forecast" sections on the page = ${shown}`);
  await page.close();
  await off.close();
} finally {
  await browser.close();
  api.kill();
  apiOff.kill();
}
