// npm run font-check: compares the full Devanagari font with the generated subset in Microsoft Edge, pixel by pixel.
// Each text is drawn in ONE fixed box (see font-check.ts): screenshot with the full font, swap only the font,
// screenshot again. Same box, same text, same weight and width, so any pixel difference comes from the font.
import { mkdirSync } from 'node:fs';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const server = await createServer({ server: { port: 5198, strictPort: true }, logLevel: 'error' });
await server.listen();
const browser = await chromium.launch({ channel: 'msedge' });
let failed = 0;
try {
  const page = await browser.newPage({ viewport: { width: 1300, height: 400 } });
  await page.goto('http://localhost:5198/preview/font-check.html');
  await page.waitForFunction(() => window.fontCheck);
  await page.evaluate(() => document.fonts.ready);
  const { texts, styles, control } = await page.evaluate(() => window.fontCheck);
  const probe = page.locator('#probe');
  const draw = async (text, family, weight, width) => {
    await page.evaluate(([text, family, weight, width]) => {
      const box = document.getElementById('probe');
      box.textContent = text;
      Object.assign(box.style, { fontFamily: family, fontWeight: String(weight), fontStretch: `${width}%` });
    }, [text, family, weight, width]);
    return probe.screenshot();
  };
  console.log(`${texts.length - 1} Hindi texts (+1 control row) x ${styles.length} weight/width styles`);
  for (const [weight, width] of styles) {
    const different = [];
    for (const text of texts) {
      const full = await draw(text, 'FullFont', weight, width);
      const subset = await draw(text, 'SubsetFont', weight, width);
      if (Buffer.compare(full, subset) !== 0) different.push(text);
    }
    const realDiffs = different.filter((t) => t !== control);
    const controlCaught = different.includes(control);
    if (realDiffs.length || !controlCaught) failed++;
    console.log(`weight ${weight}, width ${String(width).padStart(3)}%: ${texts.length - 1 - realDiffs.length}/${texts.length - 1} identical`
      + (realDiffs.length ? `  DIFFERENT: ${realDiffs.join(' | ')}` : '')
      + `; control row ${controlCaught ? 'differs, as it must' : 'DID NOT DIFFER (check is broken)'}`);
  }
  // a picture for a human: the two words asked about, large; full font on top, subset below
  mkdirSync('design-previews', { recursive: true });
  await page.setViewportSize({ width: 1300, height: 420 });
  await page.evaluate(() => {
    const box = document.createElement('div');
    box.id = 'joined';
    box.style.cssText = 'position:fixed;inset:0;background:#fff;padding:24px;font:16px system-ui;z-index:9';
    for (const family of ['FullFont', 'SubsetFont']) {
      const label = document.createElement('div');
      label.textContent = family === 'FullFont' ? 'Full font (709 KB)' : 'Subset (generated)';
      const line = document.createElement('div');
      line.textContent = 'ख़राब   हिन्दी   बहुत ख़राब';
      line.style.cssText = `font-family:${family};font-weight:700;font-size:96px;line-height:1.35`;
      box.append(label, line);
    }
    document.body.append(box);
  });
  await page.locator('#joined').screenshot({ path: 'design-previews/font-check-joined-letters.png' });
} finally {
  await browser.close();
  await server.close();
}
process.exit(failed ? 1 : 0);
