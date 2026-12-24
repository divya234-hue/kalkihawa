// DEV-ONLY layout checks of the hero, using the design-preview sample numbers. npm run hero-checks
// Opens preview/hero.html in Microsoft Edge and checks four things:
//  (a) no hard horizontal line in the sky at any AQI 0-500, light and dark, phone and desktop
//      (text and rooftop silhouettes hidden; a row whose brightness jumps far more than its neighbours = a line).
//      To prove the check works, it also runs once with a deliberately hard-edged haze strip added.
//  (b) the sun never touches the number (or any other hero text or control) at widths 320-2560,
//      English and Hindi, 1, 2 and 3 digits, light and dark.
//  (c) all hero text ends above the haze band at the bottom (--below), the only part whose contrast is not tested.
//  (d) on phones, how much of the screen the hero takes, so the next section's top can show.
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const PORT = Number(process.env.HERO_CHECKS_PORT ?? 5198);
const server = await createServer({ server: { port: PORT, strictPort: true }, logLevel: 'warn' });
await server.listen();
const browser = await chromium.launch({ channel: 'msedge' });
let failures = 0;
const fail = (msg) => { failures++; console.log(`  FAIL ${msg}`); };

async function openPreview(viewport) {
  const page = await browser.newPage({ viewport, deviceScaleFactor: 1, reducedMotion: 'reduce' });
  await page.goto(`http://localhost:${PORT}/preview/hero.html?aqi=150&banner=off`);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForSelector('.hero-number');
  return page;
}

async function setPreview(page, settings) {
  await page.evaluate(async (s) => {
    window.__setPreview(s);
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  }, settings);
}

// ---------- (a) hard lines ----------
// Row brightness profile of the hero, read from a real screenshot (decoded in the browser with a canvas).
async function rowProfile(page) {
  const png = await page.locator('.hero').screenshot({ animations: 'disabled' });
  return page.evaluate(async (b64) => {
    const img = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
    const canvas = new OffscreenCanvas(img.width, img.height);
    const ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0);
    const { data } = ctx.getImageData(0, 0, img.width, img.height);
    const rows = [];
    for (let y = 0; y < img.height; y++) {
      let sum = 0;
      for (let x = 0; x < img.width; x++) {
        const i = (y * img.width + x) * 4;
        sum += 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2];
      }
      rows.push(sum / img.width);
    }
    return rows;
  }, png.toString('base64'));
}

// The biggest jump between two neighbouring rows, compared with the typical jump around it.
// A smooth gradient or soft haze moves a little every row; a hard edge moves a lot in one row.
// The last 2 rows are left out: the hero's height can end on a fraction of a pixel, and that row is blended with
// the page below it (the end of the hero, not a line in the sky).
function worstJump(allRows) {
  const rows = allRows.slice(0, -2);
  const jumps = rows.slice(1).map((v, i) => Math.abs(v - rows[i]));
  let worst = { y: 0, jump: 0, ratio: 0 };
  for (let y = 0; y < jumps.length; y++) {
    const near = jumps.slice(Math.max(0, y - 12), y).concat(jumps.slice(y + 1, y + 13)).sort((a, b) => a - b);
    const typical = Math.max(near[Math.floor(near.length / 2)] ?? 0, 0.15);
    const ratio = jumps[y] / typical;
    if (jumps[y] > worst.jump) worst = { y: y + 1, jump: jumps[y], ratio };
  }
  return worst;
}
const isLine = (w) => w.jump >= 1.5 && w.ratio >= 5;

async function hideForLineCheck(page) {
  await page.addStyleTag({ content: '.hero-inner{visibility:hidden} svg.sky-roofs{display:none}' });
}

async function lineCheck(device, viewport) {
  const page = await openPreview(viewport);
  await hideForLineCheck(page);
  for (const theme of (process.argv.includes('lines-control') ? [] : ['light', 'dark'])) {
    let worstOverall = { jump: 0 };
    const lines = [];
    for (let aqi = 0; aqi <= 500; aqi++) {
      await setPreview(page, { aqi, theme, lang: 'en' });
      const w = worstJump(await rowProfile(page));
      if (isLine(w)) lines.push(`AQI ${aqi}: row ${w.y}, jump ${w.jump.toFixed(2)} (${w.ratio.toFixed(1)}x its neighbours)`);
      if (w.jump > worstOverall.jump) worstOverall = { ...w, aqi };
    }
    console.log(`(a) ${device} ${theme}: 501 levels, hard lines found: ${lines.length}. Largest row jump anywhere: `
      + `${worstOverall.jump.toFixed(2)} brightness units at AQI ${worstOverall.aqi}, row ${worstOverall.y} `
      + `(${worstOverall.ratio.toFixed(1)}x its neighbours; a line needs >= 1.5 and >= 5x)`);
    lines.slice(0, 5).forEach((l) => fail(`${device} ${theme} ${l}`));
  }
  // Prove the check can see the line that was removed: put the old bug back for one screenshot. The haze strip
  // between the rooftops used to be a flat colour with a hard top edge; now it is a gradient from transparent.
  for (const theme of ['light', 'dark']) {
    await setPreview(page, { aqi: 330, theme, lang: 'en' });
    await page.evaluate(() => {
      const strip = document.querySelector('div.sky-roofs');
      const colour = strip.style.background.match(/rgba?\([^)]*\)|#[0-9a-f]{8}/gi).at(-1); // the gradient's end colour
      strip.dataset.saved = strip.style.background;
      strip.style.background = colour;
    });
    const planted = worstJump(await rowProfile(page));
    await page.evaluate(() => { const strip = document.querySelector('div.sky-roofs'); strip.style.background = strip.dataset.saved; });
    console.log(`(a) ${device} ${theme} control: with the old hard-edged haze strip put back at AQI 330, the check `
      + `${isLine(planted) ? 'FINDS' : 'MISSES'} it (jump ${planted.jump.toFixed(2)}, ${planted.ratio.toFixed(1)}x, row ${planted.y})`);
    // In dark mode the old strip was itself almost invisible (a step of about 1 to 3 brightness units, as faint as the
    // haze texture), so only the light-mode control has to pass; the dark result is printed for the record.
    if (theme === 'light' && !isLine(planted)) fail(`${device} light: the line check missed the old line`);
  }
  await page.close();
}

// ---------- (b) sun vs text, (c) text above the band ----------
const WIDTHS = [320, 360, 375, 390, 412, 480, 600, 768, 900, 1024, 1280, 1440, 1680, 1920, 2560];
const heightFor = (w) => (w < 768 ? Math.round(w * 2.1) : w >= 2560 ? 1440 : 900);
// every width at its usual height, plus short phones, where the hero uses its compact layout
const VIEWPORTS = [...WIDTHS.map((w) => ({ width: w, height: heightFor(w) })),
  { width: 320, height: 568 }, { width: 360, height: 640 }, { width: 375, height: 667 }, { width: 414, height: 736 }];
const DIGITS = [8, 60, 150, 195, 330, 500];

async function geometry(page) {
  return page.evaluate(() => {
    const hero = document.querySelector('.hero').getBoundingClientRect();
    const probe = document.createElement('div');
    probe.style.cssText = 'position:absolute;height:var(--below);width:1px;visibility:hidden';
    document.querySelector('.hero').append(probe);
    const below = probe.getBoundingClientRect().height;
    probe.remove();
    const sunBox = document.querySelector('.sky-sun').getBoundingClientRect();
    const sun = { x: sunBox.left + sunBox.width / 2, y: sunBox.top + sunBox.height / 2, r: sunBox.width / 2 };
    // the real ink boxes of the text (a Range covers just the letters, not the full-width block)
    const inkBox = (el) => { const r = document.createRange(); r.selectNodeContents(el); return r.getBoundingClientRect(); };
    const items = [];
    for (const el of document.querySelectorAll('.hero-inner p, .hero-inner h1, .hero-inner h2, .hero-inner select, '
      + '.hero-inner button, .hero-inner .scale, .hero-inner .swatch')) {
      const box = el.matches('p, h1, h2') ? inkBox(el) : el.getBoundingClientRect();
      if (box.width > 0) items.push({ name: el.className || el.tagName.toLowerCase(), box: { l: box.left, r: box.right, t: box.top, b: box.bottom } });
    }
    // gap between the sun's circle and a box (negative = overlap)
    const gap = (b) => {
      const dx = Math.max(b.l - sun.x, 0, sun.x - b.r);
      const dy = Math.max(b.t - sun.y, 0, sun.y - b.b);
      return Math.hypot(dx, dy) - sun.r;
    };
    const textBottom = Math.max(...items.map((i) => i.box.b));
    return {
      items: items.map((i) => ({ name: i.name, gap: gap(i.box) })),
      bandTop: hero.bottom - below, textBottom, heroHeight: hero.height,
    };
  });
}

async function layoutChecks() {
  let checked = 0;
  let closestNumber = { gap: Infinity };
  let closestAny = { gap: Infinity };
  let closestBand = { gap: Infinity };
  for (const viewport of VIEWPORTS) {
    const width = `${viewport.width}x${viewport.height}`;
    const page = await openPreview(viewport);
    for (const lang of ['en', 'hi']) for (const theme of ['light', 'dark']) for (const aqi of DIGITS) {
      await setPreview(page, { aqi, theme, lang });
      const g = await geometry(page);
      checked++;
      const where = `${width} ${lang} ${theme} AQI ${aqi}`;
      for (const item of g.items) {
        if (item.gap <= 0) fail(`(b) sun touches ${item.name} at ${where} (gap ${item.gap.toFixed(1)}px)`);
        if (item.name === 'hero-number' && item.gap < closestNumber.gap) closestNumber = { gap: item.gap, where };
        if (item.gap < closestAny.gap) closestAny = { gap: item.gap, where, name: item.name };
      }
      const bandGap = g.bandTop - g.textBottom;
      if (bandGap < 0) fail(`(c) text goes ${(-bandGap).toFixed(1)}px into the haze band at ${where}`);
      if (bandGap < closestBand.gap) closestBand = { gap: bandGap, where };
    }
    await page.close();
  }
  console.log(`(b) ${checked} layouts (${VIEWPORTS.length} screen sizes from 320 to 2560 wide x 2 languages x 2 themes x ${DIGITS.length} AQI values).`);
  console.log(`    closest the sun's glow gets to the number: ${closestNumber.gap.toFixed(1)}px (${closestNumber.where})`);
  console.log(`    closest to any text or control: ${closestAny.gap.toFixed(1)}px, ${closestAny.name} (${closestAny.where})`);
  console.log(`(c) smallest space between the last line of text and the haze band: ${closestBand.gap.toFixed(1)}px (${closestBand.where})`);
}

// ---------- (d) phone height ----------
const PHONES = [[360, 780], [390, 844], [412, 915], [414, 736], [375, 667], [360, 640], [320, 568]];
const MUST_FIT_FROM = 667; // phones at least this tall must show the next section; shorter ones are only reported
async function phoneHeights() {
  for (const [width, height] of PHONES) {
    const page = await openPreview({ width, height });
    let tallest = { h: 0 };
    for (const lang of ['en', 'hi']) for (const aqi of DIGITS) {
      await setPreview(page, { aqi, theme: 'light', lang });
      const h = await page.evaluate(() => document.querySelector('.hero').getBoundingClientRect().height);
      if (h > tallest.h) tallest = { h, lang, aqi };
    }
    const left = height - tallest.h;
    console.log(`(d) ${width}x${height}: tallest hero ${Math.round(tallest.h)}px (${tallest.lang}, AQI ${tallest.aqi}), `
      + `${Math.round(left)}px of the next section visible ${left >= 40 ? 'OK' : 'NOT ENOUGH (want 40px)'}`);
    if (left < 40 && height >= MUST_FIT_FROM) fail(`(d) ${width}x${height}: next section not visible`);
    await page.close();
  }
}

// ---------- (e) text centred in the controls and badges ----------
// The "body" of a word: Latin from the top of the capitals to the baseline; Devanagari from the headline
// (the row with the most ink) to the baseline. Its centre should sit at the centre of the box inside the border.
async function centring() {
  let worst = { off: 0 };
  for (const lang of ['en', 'hi']) for (const aqi of [150, 330]) {
    const page = await openPreview({ width: 420, height: 900 });
    await setPreview(page, { aqi, theme: 'light', lang });
    for (const selector of ['.city-picker select', '.lang-switch button:nth-child(1)', '.lang-switch button:nth-child(2)', '.hero-warning-name']) {
      const el = page.locator(selector);
      // swap the word for a probe in the same script, measure, then put the word back
      const info = await el.evaluate((node) => {
        const isSelect = node.tagName === 'SELECT';
        const textNode = isSelect ? null : document.createTreeWalker(node, NodeFilter.SHOW_TEXT).nextNode();
        const original = isSelect ? node.selectedOptions[0].text : textNode.data;
        const probe = /[\u0900-\u097F]/.test(original) ? 'ककक' : 'HHHH';
        if (isSelect) node.selectedOptions[0].text = probe; else textNode.data = probe;
        const box = node.getBoundingClientRect();
        const cs = getComputedStyle(node);
        let x0, x1;
        if (isSelect) {
          x0 = parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft);
          const ctx = new OffscreenCanvas(1, 1).getContext('2d');
          ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
          x1 = x0 + ctx.measureText(probe).width;
        } else {
          const r = document.createRange(); r.selectNodeContents(textNode); const t = r.getBoundingClientRect();
          x0 = t.left - box.left; x1 = t.right - box.left;
        }
        window.__restore = () => { if (isSelect) node.selectedOptions[0].text = original; else textNode.data = original; };
        return { original, x0: x0 + 1, x1: x1 - 1, width: box.width, height: box.height, color: cs.color,
          top: parseFloat(cs.borderTopWidth), bottom: box.height - parseFloat(cs.borderBottomWidth) };
      });
      const png = await el.screenshot({ scale: 'device' });
      await page.evaluate(() => window.__restore());
      const ink = await page.evaluate(async ({ b64, color, fx0, fx1, top, bottom, height }) => {
        const img = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
        const c = new OffscreenCanvas(img.width, img.height); const ctx = c.getContext('2d'); ctx.drawImage(img, 0, 0);
        const { data } = ctx.getImageData(0, 0, img.width, img.height);
        const [r, g, b] = color.match(/\d+/g).map(Number);
        const px = img.height / height;
        const x0 = Math.floor(img.width * fx0), x1 = Math.ceil(img.width * fx1);
        let first = -1, last = -1;
        for (let y = 0; y < img.height; y++) {
          if (y / px <= top + 3 || y / px >= bottom - 3) continue; // skip the border and any inset ring
          let n = 0;
          for (let x = x0; x < x1; x++) { const i = (y * img.width + x) * 4; if (Math.abs(data[i] - r) + Math.abs(data[i + 1] - g) + Math.abs(data[i + 2] - b) < 90) n++; }
          if (n > (x1 - x0) * 0.04) { if (first < 0) first = y; last = y; }
        }
        return { top: first / px, bottom: (last + 1) / px };
      }, { b64: png.toString('base64'), color: info.color, fx0: info.x0 / info.width, fx1: info.x1 / info.width,
        top: info.top, bottom: info.bottom, height: info.height });
      const off = (ink.top + ink.bottom) / 2 - (info.top + info.bottom) / 2;
      if (Math.abs(off) > Math.abs(worst.off)) worst = { off, what: `${info.original} (${lang})` };
      console.log(`(e) ${lang} AQI ${aqi} "${info.original}": text centre ${off >= 0 ? off.toFixed(1) + 'px below' : (-off).toFixed(1) + 'px above'} the box centre`);
      if (Math.abs(off) > 1) fail(`(e) "${info.original}" is ${off.toFixed(1)}px off centre`);
    }
    await page.close();
  }
  console.log(`(e) largest: ${Math.abs(worst.off).toFixed(1)}px, ${worst.what} (limit 1px)`);
}


// Which parts to run: all by default, or e.g. `npm run hero-checks -- phones`
const parts = process.argv.slice(2);
const run = (name) => parts.length === 0 || parts.includes(name);
try {
  if (run('lines') || run('lines-control')) {
    await lineCheck('phone', { width: 360, height: 780 });
    await lineCheck('desktop', { width: 1440, height: 900 });
    await lineCheck('short phone', { width: 375, height: 667 });
  }
  if (run('layout')) await layoutChecks();
  if (run('phones')) await phoneHeights();
  if (run('centring')) await centring();
} finally {
  await browser.close();
  await server.close();
}
console.log(failures ? `${failures} problem(s) found` : 'All hero checks passed');
process.exitCode = failures ? 1 : 0;
