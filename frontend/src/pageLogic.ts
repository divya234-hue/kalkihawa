// Small rules the page uses, kept apart from the components so they are easy to test and to explain.
import { oneDecimal } from './aqi';
import type { Test2026 } from './api/performance';
import type { OverviewResponse } from './api/types';
import { type Lang, strings, tr, trName } from './i18n/strings';

export const HERO_HEADING_ID = 'hero-heading';

/** Days the predicted-vs-actual chart can show. */
export const DAY_OPTIONS = [30, 90, 365] as const;

// The API counts live accuracy as "too few to judge" below 30 city-days (MIN_LIVE_DAYS_TO_JUDGE in the API).
export const MIN_LIVE_DAYS = 30;

/** Which explanation goes under the warning badge. An Alert from 191 to 200 explains why it comes early. */
export function warningDetailKey(level: 'none' | 'Caution' | 'Alert', predicted: number) {
  if (level === 'Alert') return predicted > 200 ? 'alertPoor' : 'alertEarly';
  return level;
}

type Item = OverviewResponse['cities'][number];

/** Worst first; cities with no forecast for tomorrow go last (never ranked by an old number). */
export function worstFirst(items: Item[]): Item[] {
  return [...items].sort((a, b) => {
    if (a.available !== b.available) return a.available ? -1 : 1;
    return (b.predicted_aqi ?? 0) - (a.predicted_aqi ?? 0);
  });
}

/** The weak spots, in plain words, worked out from the test numbers (nothing typed in by hand). */
export function weaknesses(t: Test2026, lang: Lang): string[] {
  const out: string[] = [];
  for (const [city, m] of Object.entries(t.mae.per_city)) {
    if (m.model > m.persistence) {
      out.push(tr(strings.weakCity, lang)(trName(strings.city, city, lang), oneDecimal(m.model), oneDecimal(m.persistence)));
    }
  }
  const a = t.alert.all_except_delhi.model;
  out.push(tr(strings.weakAlerts, lang)(a.fp, a.tp + a.fp, a.fn, a.actual_days));
  const jumps = t.new_alert_days.model.other_9_cities;
  out.push(tr(strings.weakJumps, lang)(jumps.caught, jumps.new_days));
  const months = t.city_months_lost_to_persistence;
  out.push(tr(strings.weakMonths, lang)(months.lost, months.of));
  return out;
}
