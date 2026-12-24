// Makes public/og-image.png (1200 x 630, the picture shown when the site is shared) and public/apple-touch-icon.png
// (180 x 180) in Microsoft Edge. They show the name and what the site does, never a forecast number: a picture
// cannot stay up to date, and the site shows no numbers that do not come from the API.  npm run social-image
import { readFileSync } from 'node:fs';
import { chromium } from '@playwright/test';

const font = (file) => readFileSync(`node_modules/@fontsource-variable/anek-devanagari/files/${file}`).toString('base64');
const icon = readFileSync('public/favicon.svg', 'utf8');
const fonts = `
@font-face { font-family: Anek; font-weight: 100 800; font-stretch: 75% 125%;
  src: url(data:font/woff2;base64,${font('anek-devanagari-latin-standard-normal.woff2')}) format('woff2-variations'); unicode-range: U+0000-00FF; }
@font-face { font-family: Anek; font-weight: 100 800; font-stretch: 75% 125%;
  src: url(data:font/woff2;base64,${font('anek-devanagari-devanagari-standard-normal.woff2')}) format('woff2-variations'); unicode-range: U+0900-097F, U+200C-200D; }`;

const card = `<!doctype html><html><head><style>${fonts}
body { margin: 0; width: 1200px; height: 630px; font-family: Anek; overflow: hidden; position: relative; color: #15212b;
  background: linear-gradient(180deg, #8fa3b1 0%, #c9c0a8 62%, #dcc8a0 100%); }
.sun { position: absolute; right: 150px; bottom: 60px; width: 260px; height: 260px; border-radius: 50%;
  background: radial-gradient(circle closest-side, #f8ecd0 0 40%, #f8ecd0cc 52%, #f8ecd033 75%, transparent 100%); }
.roofs { position: absolute; left: 0; right: 0; bottom: 0; height: 150px; }
.text { position: absolute; left: 80px; top: 80px; right: 80px; }
h1 { margin: 0; font-size: 104px; font-weight: 800; font-stretch: 80%; line-height: 1; }
.hi { margin: 18px 0 0; font-size: 56px; font-weight: 700; }
.what { margin: 30px 0 0; font-size: 36px; font-weight: 500; max-width: 820px; line-height: 1.25; }
</style></head><body>
<div class="sun"></div>
<svg class="roofs" viewBox="0 0 1200 150" preserveAspectRatio="none"><path fill="#2b3440"
 d="M0 80h60v-30h70v40h90v-60h80v50h60v-25h110v45h70v-70h90v55h80v-30h100v40h70v-55h90v35h80v-20h150V150H0z"/></svg>
<div class="text">
  <h1>KalKiHawa</h1>
  <p class="hi">कल की हवा</p>
  <p class="what">Tomorrow's air quality (AQI) for 10 Indian cities, with the model's reasons. In English and Hindi.</p>
</div></body></html>`;

const browser = await chromium.launch({ channel: 'msedge' });
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
await page.setContent(card);
await page.evaluate(() => document.fonts.ready);
await page.screenshot({ path: 'public/og-image.png' });
const small = await browser.newPage({ viewport: { width: 180, height: 180 } });
await small.setContent(`<body style="margin:0">${icon.replace('<svg ', '<svg width="180" height="180" ')}</body>`);
await small.screenshot({ path: 'public/apple-touch-icon.png', omitBackground: true });
await browser.close();
console.log('wrote public/og-image.png (1200x630) and public/apple-touch-icon.png (180x180)');
