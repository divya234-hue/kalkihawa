// Checks that the assistant's answer font (anek-devanagari-answers.woff2) joins Hindi letters exactly like the full
// font, for text the site does not contain: AI answers can hold any Hindi word. Runs after `npm run build`.
//
// Test text, generated broadly instead of picked by hand:
//   - every consonant + halant + consonant pair (33 x 33 = 1089 conjuncts, including reph र्क and rakar क्र),
//   - each with a vowel sign (ि, ी, ु, े, ो) and with anusvara, and common three-consonant clusters,
//   - a list of common Hindi words with conjuncts, including केंद्रीय and स्वास्थ्य.
// "Joins exactly like the full font" = the same number of glyphs with the same advance widths, at several weights
// and widths. For comparison it also counts how many of these the SITE subset gets wrong (expected: many, because
// that file only holds what the site's own text needs).
import { readFileSync } from 'node:fs';
import fontverter from 'fontverter';
import * as hb from 'harfbuzzjs';

const FULL = 'node_modules/@fontsource-variable/anek-devanagari/files/anek-devanagari-devanagari-standard-normal.woff2';
const ANSWERS = 'src/fonts/generated/anek-devanagari-answers.woff2';
const SITE = 'src/fonts/generated/anek-devanagari-subset.woff2';
const SETTINGS = [[400, 100], [500, 100], [700, 100], [700, 112], [800, 75]];

const CONSONANTS = [...'कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह'];
const HALANT = '\u094D';
const SIGNS = ['', '\u093F', '\u0940', '\u0941', '\u0947', '\u094B', '\u0902'];
const CLUSTERS = ['स्त्र', 'न्त्र', 'न्द्र', 'क्ष्म', 'त्र्य', 'स्थ्य', 'ष्ट्र', 'ङ्क्ष', 'द्ध्य', 'ज्ञ', 'श्र', 'त्त्व', 'र्त्त', 'र्त्य', 'न्ध्र'];
const WORDS = ('केंद्रीय स्वास्थ्य प्रदूषण वायु गुणवत्ता सूचकांक नियंत्रण बोर्ड श्वसन संबंधी बीमारी स्थिति अस्थमा '
  + 'हृदय फेफड़ों ज़्यादा ख़राब बच्चों बुज़ुर्गों व्यक्ति प्रभावित दृष्टि उद्योग उत्पादन ट्रैफ़िक मौसम पूर्वानुमान अनुमानित '
  + 'राष्ट्रीय महत्वपूर्ण स्पष्ट प्रत्येक अत्यधिक संक्रमण विश्लेषण द्वारा क्योंकि इसलिए हिन्दी हिंदी शुद्ध विद्यालय '
  + 'कृपया डॉक्टर ध्यान स्वच्छ प्राकृतिक श्रेणी क्षेत्र ज्ञान त्योहार पत्ते वर्षा धूल धुआँ सर्दी कम्प्यूटर').split(' ');

const keep = []; // the font data must stay alive while HarfBuzz uses it
async function open(path) {
  const ttf = await fontverter.convert(readFileSync(path), 'truetype');
  keep.push(ttf);
  return new hb.Font(new hb.Face(new hb.Blob(ttf)));
}

function shape(font, text) {
  const buffer = new hb.Buffer();
  buffer.addText(text);
  buffer.guessSegmentProperties();
  hb.shape(font, buffer);
  return buffer.getGlyphPositions().map((p) => `${p.xAdvance}:${p.xOffset}:${p.yOffset}`).join(',') + '|' + buffer.getGlyphInfos().filter((g) => g.codepoint === 0).length;
}

const texts = [...WORDS, ...CLUSTERS];
for (const a of CONSONANTS) for (const b of CONSONANTS) for (const sign of SIGNS) texts.push(a + HALANT + b + sign);

// one after another: opening them at the same time gave a broken full font (every glyph .notdef)
const full = await open(FULL);
const answers = await open(ANSWERS);
const site = await open(SITE);
if (shape(full, 'क').endsWith('|1')) throw new Error('the full font did not load');
let answerWrong = 0;
let siteWrong = 0;
const examples = [];
for (const [wght, wdth] of SETTINGS) {
  for (const font of [full, answers, site]) font.setVariations([new hb.Variation('wght', wght), new hb.Variation('wdth', wdth)]);
  for (const text of texts) {
    const want = shape(full, text);
    if (shape(answers, text) !== want) {
      answerWrong += 1;
      if (examples.length < 10) examples.push(`${text} (weight ${wght}, width ${wdth})`);
    }
    if (shape(site, text) !== want) siteWrong += 1;
  }
}
const checks = texts.length * SETTINGS.length;
console.log(`check-answer-font: ${texts.length} Hindi texts x ${SETTINGS.length} weight/width settings = ${checks} checks. `
  + `Answer font differs from the full font in ${answerWrong}; the site subset differs in ${siteWrong} (expected).`);
if (answerWrong) {
  console.error(`Wrong joins in the answer font, e.g.: ${examples.join('; ')}`);
  process.exit(1);
}
