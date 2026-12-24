// The hero sky: tomorrow's predicted AQI decides how hazy and dusty the sky looks.
// Pure functions only (no React), so every AQI from 0 to 500 can be tested for readable text.

export type Rgb = [number, number, number];
export type Theme = 'light' | 'dark';

export interface Sky {
  top: string; // gradient colour at the top of the hero
  middle: string; // ... where the text area ends and the haze band begins
  horizon: string; // ... at the bottom, behind the rooftops
  ink: string; // text colour chosen for this sky
  inkSoft: string; // secondary text colour (still AA on this sky)
  sunCore: string;
  sunGlow: number; // 0..1: how far the sun's light spreads (clear sky = wide)
  sunOpacity: number; // the sun fades into the smog
  dust: string; // colour of the dust grain
  dustOpacity: number; // 0 on a clean day, up to DUST_MAX on the worst
  hazeOpacity: number; // haze bands near the horizon (below the text)
  farRoofsOpacity: number; // far rooftops disappear in heavy smog
  roofs: string; // colour of the near rooftops
}

// The text sits ABOVE the haze band: the gradient runs top -> middle over the text area, and middle -> horizon
// over the band at the bottom (rooftops, haze, low sun). Its height is set in CSS (--below in index.css).
export const DUST_MAX = 0.22;
export const MIN_CONTRAST = 4.5; // WCAG AA for normal text

// Base skies at a few AQI levels (light mode). Between them, colours are mixed in proportion.
// Low: clear blue. ~150: pale, dusty-ochre veil. 300+: brown smog. Chosen by eye, then checked by contrast.
const STOPS: { aqi: number; top: string; middle: string; horizon: string }[] = [
  { aqi: 0, top: '#5d9fdc', middle: '#a3cbec', horizon: '#ddeef8' },
  { aqi: 100, top: '#8db1cb', middle: '#c3d0d2', horizon: '#e9e0c9' },
  { aqi: 200, top: '#b4a587', middle: '#d0bb92', horizon: '#e2c89a' },
  { aqi: 300, top: '#6f5e49', middle: '#806748', horizon: '#b39062' },
  { aqi: 420, top: '#4b3e33', middle: '#5b4836', horizon: '#8d7152' },
];
const NIGHT = '#0d1824'; // dark mode: the same sky, deep in the evening
const DARK_INK = '#0f1f2b';
const LIGHT_INK = '#fff7ea';

export function hexToRgb(hex: string): Rgb {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

export function rgbToHex([r, g, b]: Rgb): string {
  return '#' + [r, g, b].map((v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, '0')).join('');
}

export function mix(a: string, b: string, t: number): string {
  const [x, y] = [hexToRgb(a), hexToRgb(b)];
  return rgbToHex([x[0] + (y[0] - x[0]) * t, x[1] + (y[1] - x[1]) * t, x[2] + (y[2] - x[2]) * t]);
}

// WCAG relative luminance and contrast ratio
export function luminance(hex: string): number {
  const channel = (v: number) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  const [r, g, b] = hexToRgb(hex).map(channel) as Rgb;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [l1, l2] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (l1 + 0.05) / (l2 + 0.05);
}

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

function baseStops(aqi: number) {
  const a = Math.min(Math.max(aqi, 0), STOPS[STOPS.length - 1]!.aqi);
  let i = 0;
  while (i < STOPS.length - 2 && a > STOPS[i + 1]!.aqi) i++;
  const [lo, hi] = [STOPS[i]!, STOPS[i + 1]!];
  const t = (a - lo.aqi) / (hi.aqi - lo.aqi);
  return { top: mix(lo.top, hi.top, t), middle: mix(lo.middle, hi.middle, t), horizon: mix(lo.horizon, hi.horizon, t) };
}

// The colours that can sit behind the text: the gradient from top to middle, with and without the
// dust on top, and with the sun on top (its glow can reach the lowest lines of text on some screens).
type Backdrop = Pick<Sky, 'top' | 'middle' | 'dust' | 'dustOpacity'> & Partial<Pick<Sky, 'sunCore' | 'sunOpacity'>>;
export function textBackgrounds(sky: Backdrop): string[] {
  const samples: string[] = [];
  for (let s = 0; s <= 10; s++) {
    const colour = mix(sky.top, sky.middle, s / 10);
    const dusty = mix(colour, sky.dust, sky.dustOpacity);
    samples.push(colour, dusty);
    if (sky.sunCore && sky.sunOpacity) samples.push(mix(colour, sky.sunCore, sky.sunOpacity), mix(dusty, sky.sunCore, sky.sunOpacity));
  }
  return samples;
}

export const worstContrast = (ink: string, backgrounds: string[]) =>
  Math.min(...backgrounds.map((b) => contrast(ink, b)));

export function skyFor(aqi: number, theme: Theme = 'light'): Sky {
  const level = clamp01(aqi / 420); // 0 = clean, 1 = worst
  const stops = baseStops(aqi);
  const dustOpacity = DUST_MAX * clamp01((aqi - 60) / 300); // no visible dust on a clean day
  return finishSky(stops, level, dustOpacity, true, theme);
}

/** A plain, even sky for pages with NO forecast to show (loading, error, no forecast for tomorrow):
 *  no sun, no dust, a little haze. It must never hint at an AQI that is not there. */
export function neutralSky(theme: Theme = 'light'): Sky {
  return finishSky({ top: '#9aa7b1', middle: '#c3cad0', horizon: '#dde1e4' }, 0.15, 0, false, theme);
}

function finishSky(stops: { top: string; middle: string; horizon: string }, level: number, dustOpacity: number,
  withSun: boolean, theme: Theme): Sky {
  let { top, middle, horizon } = stops;
  if (theme === 'dark') {
    // evening version of the same sky; heavy smog keeps more of its brown so dark mode still tells the story
    top = mix(top, NIGHT, 0.78 - 0.3 * level);
    middle = mix(middle, NIGHT, 0.7 - 0.3 * level);
    horizon = mix(horizon, NIGHT, 0.55 - 0.2 * level);
  }
  const dust = theme === 'dark' ? mix('#b0916a', NIGHT, 0.5) : '#b8996c';

  // Pick the text colour that reads best. If neither reaches AA (mid-tone skies around AQI 250),
  // deepen the sky step by step until light text does. The sky still gets steadily darker as AQI rises.
  // Both the main and the softer text colour must pass, so the score is the worse of the two.
  const soft = (ink: string) => mix(ink, ink === DARK_INK ? stops.top : NIGHT, 0.18);
  const pick = () => {
    const bg = textBackgrounds({ top, middle, dust, dustOpacity });
    const score = (ink: string) => Math.min(worstContrast(ink, bg), worstContrast(soft(ink), bg));
    const [dark, light] = [score(DARK_INK), score(LIGHT_INK)];
    return dark >= light ? { ink: DARK_INK, score: dark } : { ink: LIGHT_INK, score: light };
  };
  let choice = pick();
  for (let step = 0; choice.score < MIN_CONTRAST && step < 40; step++) {
    if (choice.ink === LIGHT_INK) {
      top = mix(top, '#2a2017', 0.05);
      middle = mix(middle, '#2a2017', 0.05);
    } else {
      top = mix(top, '#ffffff', 0.05);
      middle = mix(middle, '#ffffff', 0.05);
    }
    choice = pick();
  }
  const inkSoft = soft(choice.ink);

  // The sun sits low, in the haze above the rooftops, away from the text. Its light may still reach the
  // lowest lines of text on some screens, so it is dimmed until both text colours still pass on top of it.
  // Clear day: a white-gold sun. Under smog (light text on a dark sky) it becomes a dull rust disc.
  const sunCore = choice.ink === LIGHT_INK && theme === 'light' ? mix('#8a4422', '#6e3a20', level) : mix('#fffbe8', '#f1c98a', level);
  let sunOpacity = !withSun ? 0 : theme === 'dark' ? 0.35 - level * 0.2 : 1 - level * 0.62;
  const passes = (op: number) => {
    const bg = textBackgrounds({ top, middle, dust, dustOpacity, sunCore, sunOpacity: op });
    return Math.min(worstContrast(choice.ink, bg), worstContrast(inkSoft, bg)) >= MIN_CONTRAST;
  };
  while (sunOpacity > 0 && !passes(sunOpacity)) sunOpacity = Math.max(0, sunOpacity - 0.02);

  return {
    top,
    middle,
    horizon,
    ink: choice.ink,
    inkSoft,
    sunCore,
    sunGlow: 1 - level * 0.85,
    sunOpacity,
    dust,
    dustOpacity,
    hazeOpacity: 0.15 + level * 0.7,
    farRoofsOpacity: 0.55 * (1 - level * 0.85),
    roofs: theme === 'dark' ? mix(horizon, '#05090d', 0.6) : mix(horizon, '#2f2a24', 0.55 - level * 0.2),
  };
}
