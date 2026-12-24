// DEV-ONLY CHECK: lists every Hindi text the site can show and loads two fonts, the FULL Devanagari font and the
// generated SUBSET. preview/font-check.mjs draws each text in one fixed box, once per font, and compares pixels.
import fullUrl from '@fontsource-variable/anek-devanagari/files/anek-devanagari-devanagari-standard-normal.woff2?url';
import latinUrl from '@fontsource-variable/anek-devanagari/files/anek-devanagari-latin-standard-normal.woff2?url';
import latinExtUrl from '@fontsource-variable/anek-devanagari/files/anek-devanagari-latin-ext-standard-normal.woff2?url';
import subsetUrl from '../src/fonts/generated/anek-devanagari-subset.woff2?url';
import siteCss from '../src/index.css?raw';
import manifest from '../src/fonts/generated/subset-manifest.json';
import { formatDay } from '../src/aqi';
import { strings } from '../src/i18n/strings';

// the weight / width pairs used in src/index.css for text that can be Hindi
export const STYLES: [number, number][] = [[400, 100], [500, 100], [600, 100], [700, 90], [700, 100], [700, 112], [800, 75]];
// letters NOT on the site: the subset must render these differently (proves the comparison can fail)
export const CONTROL = 'ज्ञ क्ष ॐ';

// sample arguments for the Hindi text functions in strings.ts, chosen by how many arguments the function takes
const SAMPLE_ARGS: Record<number, unknown[][]> = {
  1: [['गुरुवार, 24 दिसंबर']],
  2: [[207, -57], [207, 0], [207, 12]],
  3: [['जयपुर', 150, 'मध्यम']],
};

function hindiTexts(): string[] {
  const out = new Set<string>(manifest.words);
  const walk = (value: unknown) => {
    if (!value || typeof value !== 'object') return;
    if ('hi' in value) {
      const hi = (value as { hi: unknown }).hi;
      if (typeof hi === 'string') out.add(hi);
      else if (Array.isArray(hi)) hi.forEach((h) => out.add(String(h)));
      else if (typeof hi === 'function') {
        const fn = hi as (...a: unknown[]) => string;
        // the hand-picked samples for this number of arguments, plus all-number and all-word versions,
        // so every fixed Hindi word inside any function (whatever it takes) is drawn at least once
        const generic: unknown[][] = [
          Array.from({ length: fn.length }, (_, i) => [207, 12, 3, 30][i % 4]),
          Array.from({ length: fn.length }, () => 'जयपुर'),
        ];
        for (const args of [...(SAMPLE_ARGS[fn.length] ?? []), ...generic]) out.add(fn(...args));
      }
      return;
    }
    Object.values(value).forEach(walk);
  };
  walk(strings);
  for (let d = 0; d < 7; d++) out.add(formatDay(`2026-12-${20 + d}`, 'hi')); // every weekday
  for (let m = 1; m <= 12; m++) out.add(formatDay(`2026-${String(m).padStart(2, '0')}-15`, 'hi')); // every month
  return [...out].sort();
}

// The site's own @font-face rules from src/index.css: which file serves which characters (unicode-range).
// Both test families copy them exactly, so spaces, digits and commas come from the Latin file in both, as on
// the site. The only difference: "FullFont" uses the full Devanagari file where the site uses the subset.
function siteFontFaces(): { file: string; unicodeRange: string }[] {
  const faces = [...siteCss.matchAll(/src:\s*url\(([^)]+)\)[^;]*;\s*unicode-range:\s*([^;]+);/g)]
    .map((m) => ({ file: m[1]!, unicodeRange: m[2]!.trim() }));
  if (faces.length !== 3 || faces.filter((f) => f.file.includes('subset')).length !== 1) {
    throw new Error('font-check: expected 3 @font-face rules in src/index.css, one of them the subset');
  }
  return faces;
}

async function main() {
  for (const family of ['FullFont', 'SubsetFont']) {
    for (const { file, unicodeRange } of siteFontFaces()) {
      const url = file.includes('subset') ? (family === 'FullFont' ? fullUrl : subsetUrl) : file.includes('latin-ext') ? latinExtUrl : latinUrl;
      const face = new FontFace(family, `url(${url})`, { weight: '100 800', stretch: '75% 125%', unicodeRange });
      document.fonts.add(await face.load());
    }
  }
  // one box at whole-pixel coordinates; the runner only changes its text and font, so the position never differs
  const probe = document.createElement('div');
  probe.id = 'probe';
  probe.style.cssText = 'position:fixed;left:16px;top:16px;width:1200px;height:64px;line-height:64px;'
    + 'font-size:26px;white-space:nowrap;background:#fff;color:#000';
  document.getElementById('root')!.append(probe);
  (window as unknown as { fontCheck: unknown }).fontCheck = { texts: [...hindiTexts(), CONTROL], styles: STYLES, control: CONTROL };
}
void main();
