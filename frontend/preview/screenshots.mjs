// DESIGN PREVIEW screenshots of the hero (sample numbers). npm run design-previews
// Starts the Vite dev server, opens preview/hero.html in Microsoft Edge (installed on Windows) with Playwright,
// and saves PNGs to design-previews/. It also checks that the text ends above the haze band at the bottom of the
// hero (--below), so it stays on the part of the sky whose contrast is tested. (npm run hero-checks checks more.)
import { mkdirSync } from 'node:fs';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const OUT = 'design-previews';
const SHOTS = [];
for (const aqi of [60, 150, 330]) {
  for (const device of ['phone', 'desktop']) SHOTS.push({ aqi, device, theme: 'light', lang: 'en' });
  SHOTS.push({ aqi, device: 'phone', theme: 'dark', lang: 'en' });
}
SHOTS.push({ aqi: 150, device: 'phone', theme: 'light', lang: 'hi' });
const VIEWPORT = { phone: { width: 360, height: 780 }, desktop: { width: 1440, height: 900 } };

mkdirSync(OUT, { recursive: true });
const server = await createServer({ server: { port: 5199, strictPort: true } });
await server.listen();
const browser = await chromium.launch({ channel: 'msedge' });
let failures = 0;
try {
  for (const s of SHOTS) {
    const page = await browser.newPage({ viewport: VIEWPORT[s.device], deviceScaleFactor: 2, reducedMotion: 'reduce',
      colorScheme: s.theme });
    await page.goto(`http://localhost:5199/preview/hero.html?aqi=${s.aqi}&theme=${s.theme}&lang=${s.lang}`);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(300);
    const check = await page.evaluate(() => {
      const heroEl = document.querySelector('.hero');
      const hero = heroEl.getBoundingClientRect();
      const probe = document.createElement('div');
      probe.style.cssText = 'position:absolute;height:var(--below)';
      heroEl.append(probe);
      const bandTop = hero.bottom - probe.getBoundingClientRect().height;
      probe.remove();
      const text = document.querySelector('.hero-today').getBoundingClientRect();
      const font = getComputedStyle(document.querySelector('.hero-number')).fontFamily;
      const fontOk = document.fonts.check('800 100px "Anek Devanagari Variable"', '0123456789 कल');
      return { space: bandTop - text.bottom, font, fontOk };
    });
    const name = `hero-aqi${s.aqi}-${s.device}-${s.theme}${s.lang === 'hi' ? '-hindi' : ''}.png`;
    await page.screenshot({ path: `${OUT}/${name}` });
    const inside = check.space >= 0;
    if (!inside || !check.fontOk) failures++;
    console.log(`${name.padEnd(40)} text ends ${check.space.toFixed(0)}px above the haze band ${inside ? 'OK' : 'TOO LOW'}; `
      + `font loaded: ${check.fontOk}`);
    await page.close();
  }
} finally {
  await browser.close();
  await server.close();
}
process.exit(failures ? 1 : 0);
