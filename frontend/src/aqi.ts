import { strings } from './i18n/strings';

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

const IST = 'Asia/Kolkata';

/** A date-only string from the API (YYYY-MM-DD), shown in IST in the chosen language. */
export function formatDay(isoDate: string, lang: 'en' | 'hi'): string {
  const [y, m, d] = isoDate.split('-').map(Number) as [number, number, number];
  // 06:30 UTC is noon in IST, so the day can never shift
  const moment = new Date(Date.UTC(y, m - 1, d, 6, 30));
  if (lang === 'en') {
    return new Intl.DateTimeFormat('en-IN', { weekday: 'long', day: 'numeric', month: 'long', timeZone: IST }).format(moment);
  }
  // Hindi: weekday and month names from the translation file; the day itself still worked out in IST
  const part = (type: 'day' | 'month') =>
    Number(new Intl.DateTimeFormat('en-US', { [type]: 'numeric', timeZone: IST } as Intl.DateTimeFormatOptions)
      .formatToParts(moment).find((p) => p.type === type)?.value);
  const weekdayIndex = new Date(Date.UTC(y, m - 1, d)).getUTCDay(); // a calendar date has one weekday everywhere
  return `${strings.weekdays.hi[weekdayIndex]}, ${part('day')} ${strings.months.hi[part('month') - 1]}`;
}

/** AQI is a whole number in CPCB bulletins; the API sends one decimal. */
export const wholeAqi = (value: number) => Math.round(value);
