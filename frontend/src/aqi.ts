import { type Lang, strings } from './i18n/strings';

// CPCB AQI categories and their official colours, read from the fills in a real CPCB daily bulletin PDF
// (tests/data/bulletin_20261223.pdf, table cells). Used ONLY to show AQI meaning, always next to the text label.
export const CATEGORY_COLOUR: Record<string, string> = {
  Good: '#00B050',
  Satisfactory: '#92D050',
  Moderate: '#FFFF00',
  Poor: '#FF9900',
  'Very Poor': '#FF0000',
  Severe: '#C00000',
};

// The CPCB bands (the official category definitions, not data). The scale on the page is drawn from these.
export const CATEGORY_BANDS: { name: string; min: number; max: number }[] = [
  { name: 'Good', min: 0, max: 50 },
  { name: 'Satisfactory', min: 51, max: 100 },
  { name: 'Moderate', min: 101, max: 200 },
  { name: 'Poor', min: 201, max: 300 },
  { name: 'Very Poor', min: 301, max: 400 },
  { name: 'Severe', min: 401, max: 500 },
];
export const AQI_MAX = 500;

/** The band a whole AQI number falls in (values above 500 count as Severe). */
export function bandOf(aqi: number) {
  return CATEGORY_BANDS.find((b) => aqi <= b.max) ?? CATEGORY_BANDS[CATEGORY_BANDS.length - 1]!;
}

const IST = 'Asia/Kolkata';

// The parts of a moment as a clock in IST shows them (India has no daylight saving)
function istParts(moment: Date) {
  const parts = new Intl.DateTimeFormat('en-US', {
    year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: IST,
  }).formatToParts(moment);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? '';
  return { year: Number(get('year')), month: Number(get('month')), day: Number(get('day')), time: `${get('hour')}:${get('minute')}` };
}

function dayText(y: number, m: number, d: number, lang: Lang, withWeekday: boolean): string {
  const weekday = strings.weekdays[lang][new Date(Date.UTC(y, m - 1, d)).getUTCDay()]; // a date has one weekday everywhere
  const month = strings.months[lang][m - 1];
  return withWeekday ? `${weekday}, ${d} ${month}` : `${d} ${month}`;
}

/** A date-only string from the API (YYYY-MM-DD), e.g. "Thursday, 24 December". Names come from the translation file. */
export function formatDay(isoDate: string, lang: Lang, withWeekday = true): string {
  const [y, m, d] = isoDate.split('-').map(Number) as [number, number, number];
  return dayText(y, m, d, lang, withWeekday);
}

/** Short date for chart axes: "24 Dec" / "24 दिस॰". */
export function formatShortDay(isoDate: string, lang: Lang): string {
  const [, m, d] = isoDate.split('-').map(Number) as [number, number, number];
  return `${d} ${strings.monthsShort[lang][m - 1]}`;
}

/** A timestamp from the API, shown on an IST clock: "Wednesday, 23 December, 19:54 IST". */
export function formatDateTime(isoDateTime: string, lang: Lang): string {
  const p = istParts(new Date(isoDateTime));
  return `${dayText(p.year, p.month, p.day, lang, true)}, ${p.time} IST`;
}

/** AQI is a whole number in CPCB bulletins; the API sends one decimal. */
export const wholeAqi = (value: number) => Math.round(value);

/** A number with a plus or a real minus sign: "+8.6", "−56.7". Zero has no sign. */
export function signed(value: number, decimals = 1): string {
  const text = Math.abs(value).toFixed(decimals);
  if (Number(text) === 0) return text;
  return `${value > 0 ? '+' : '\u2212'}${text}`;
}

/** Mean absolute error and its numbers, shown with one decimal. */
export const oneDecimal = (value: number) => value.toFixed(1);
// the 2026 test averages are shown with 2 decimals, exactly as reports/phase3b_test_results.md prints them
export const twoDecimals = (value: number) => value.toFixed(2);
