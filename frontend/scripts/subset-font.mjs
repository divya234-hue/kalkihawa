// Make a small Devanagari font holding only what the site's Hindi text needs. Runs automatically before
// `npm run dev`, `build`, `test` and `design-previews` (npm "pre" scripts): the text is read from the source
// files every time, so new Hindi text is never missing a letter.
//
// How (HarfBuzz, the same text shaper Chrome and Edge use):
//  1. Find every run of Devanagari in src/ and index.html (each word, e.g. "हिन्दी", "ख़राब").
//  2. Shape each word with the FULL font, at every weight and width the page uses, and record every glyph that
//     appears in ANY step of shaping: the final joined forms (न्द) and the in-between forms HarfBuzz passes
//     through on the way (half forms etc.), so the joining rules still work in the small font.
//  3. Subset the font to exactly those glyphs plus one glyph per character, keeping the shaping rules among them,
//     both variable axes (weight, width) and their variation data.
// Without step 2 HarfBuzz would keep every conjunct the characters COULD form (732 of 967 glyphs, 536 KB).
import { mkdirSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import fontverter from 'fontverter';
import * as hb from 'harfbuzzjs';

const require = createRequire(import.meta.url);
const SOURCE = 'node_modules/@fontsource-variable/anek-devanagari/files/anek-devanagari-devanagari-standard-normal.woff2';
const OUT_DIR = 'src/fonts/generated';
// Devanagari, Devanagari Extended, Vedic Extensions, plus zero-width (non-)joiner, which change how letters join
const DEVANAGARI_RUN = /(?:[\u0900-\u097F]|[\uA8E0-\uA8FF]|[\u1CD0-\u1CFF]|\u200C|\u200D)+/gu;
const ALWAYS = '\u0964\u0965\u25CC'; // । ॥ and the dotted circle HarfBuzz draws for a vowel sign on its own
// every weight and width used in src/index.css, plus the ends of both axes
const WEIGHTS = [100, 400, 500, 600, 700, 800];
const WIDTHS = [75, 90, 100, 112, 125];

function sourceFiles(dir) {
  return readdirSync(dir).flatMap((f) => {
    const path = join(dir, f);
    if (statSync(path).isDirectory()) return f === 'generated' ? [] : sourceFiles(path);
    return /\.(ts|tsx|css|html)$/.test(f) ? [path] : [];
  });
}

// ---- 1. the Hindi text ----
const files = [...sourceFiles('src'), 'index.html'];
const words = new Set();
for (const file of files) for (const run of readFileSync(file, 'utf8').match(DEVANAGARI_RUN) ?? []) words.add(run);
const characters = [...new Set([...ALWAYS, ...[...words].join('')])].sort().join('');

// ---- 2. shape every word and collect every glyph seen during shaping ----
const fullWoff2 = readFileSync(SOURCE);
const fullTtf = await fontverter.convert(fullWoff2, 'truetype');
const font = new hb.Font(new hb.Face(new hb.Blob(fullTtf)));
const glyphs = new Set([0]); // glyph 0 (.notdef) must always exist
for (const wght of WEIGHTS) {
  for (const wdth of WIDTHS) {
    font.setVariations([new hb.Variation('wght', wght), new hb.Variation('wdth', wdth)]);
    for (const text of [...words, ...ALWAYS]) {
      const buffer = new hb.Buffer();
      buffer.addText(text);
      buffer.guessSegmentProperties();
      for (const step of hb.shapeWithTrace(font, buffer, [], 0, 0)) {
        if (step.glyphs) for (const g of step.t) glyphs.add(g.g);
      }
    }
  }
}

// ---- 3. subset (HarfBuzz's subsetter, the same one subset-font uses) ----
const { instance } = await WebAssembly.instantiate(readFileSync(require.resolve('harfbuzzjs/dist/harfbuzz-subset.wasm')));
const w = instance.exports;
w._initialize();
const heap = () => new Uint8Array(w.memory.buffer);

/** Subset the full font to these characters. With `onlyGlyphs`, keep exactly those glyphs (no layout closure);
 *  without it, keep every glyph the font's joining rules can make from the characters (all conjuncts). */
function subset(chars, onlyGlyphs) {
  const fontPtr = w.malloc(fullTtf.byteLength);
  heap().set(new Uint8Array(fullTtf), fontPtr);
  const blob = w.hb_blob_create(fontPtr, fullTtf.byteLength, 2 /* writable */, 0, 0);
  const face = w.hb_face_create(blob, 0);
  w.hb_blob_destroy(blob);
  const input = w.hb_subset_input_create_or_fail();
  const features = w.hb_subset_input_set(input, 6 /* layout feature tags */);
  w.hb_set_clear(features);
  w.hb_set_invert(features); // keep all features; only glyphs are reduced
  for (const ch of chars) w.hb_set_add(w.hb_subset_input_unicode_set(input), ch.codePointAt(0));
  if (onlyGlyphs) {
    for (const g of onlyGlyphs) w.hb_set_add(w.hb_subset_input_glyph_set(input), g);
    // only our glyphs: do NOT add every glyph the rules could reach (that is what made the subset 536 KB)
    w.hb_subset_input_set_flags(input, w.hb_subset_input_get_flags(input) | 0x200 /* NO_LAYOUT_CLOSURE */);
  }
  const subsetFace = w.hb_subset_or_fail(face, input);
  w.hb_subset_input_destroy(input);
  if (!subsetFace) throw new Error('HarfBuzz could not subset the font');
  const out = w.hb_face_reference_blob(subsetFace);
  const ttf = Buffer.from(heap().subarray(w.hb_blob_get_data(out, 0), w.hb_blob_get_data(out, 0) + w.hb_blob_get_length(out)));
  w.hb_blob_destroy(out);
  w.hb_face_destroy(subsetFace);
  w.hb_face_destroy(face);
  w.free(fontPtr);
  return ttf;
}
const subsetTtf = subset(characters, glyphs);

// ---- 4. the assistant's answers: AI text can hold ANY Hindi word, so its font has every Devanagari letter and
// every joined form the font can make. The browser downloads it only when an answer with Hindi is shown.
const ANSWER_CHARS = [...Array.from({ length: 0x80 }, (_, i) => String.fromCodePoint(0x900 + i)), '\u200C', '\u200D', '\u25CC'];
const answerWoff2 = await fontverter.convert(subset(ANSWER_CHARS, null), 'woff2', 'truetype');

const subsetWoff2 = await fontverter.convert(subsetTtf, 'woff2', 'truetype');
mkdirSync(OUT_DIR, { recursive: true });
writeFileSync(join(OUT_DIR, 'anek-devanagari-subset.woff2'), subsetWoff2);
writeFileSync(join(OUT_DIR, 'anek-devanagari-answers.woff2'), answerWoff2);
writeFileSync(join(OUT_DIR, 'subset-manifest.json'), JSON.stringify({
  from: SOURCE, sourceFiles: files.length, words: [...words].sort(), characters, glyphs: glyphs.size,
}, null, 1) + '\n');
console.log(`subset-font: ${words.size} Hindi words, ${characters.length} characters, ${glyphs.size} glyphs `
  + `(at ${WEIGHTS.length * WIDTHS.length} weight/width settings); `
  + `${(fullWoff2.length / 1024).toFixed(0)} KB -> ${(subsetWoff2.length / 1024).toFixed(0)} KB; `
  + `answers font (all Devanagari, loaded only for an assistant answer): ${(answerWoff2.length / 1024).toFixed(0)} KB`);
