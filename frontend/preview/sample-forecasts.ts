// DESIGN PREVIEW ONLY. Sample numbers to judge how the hero looks at three AQI levels.
// These are NOT forecasts. This folder is only served by the dev server and is never part of the
// production build (vite.config.ts builds index.html only; scripts/check-dist.mjs fails the build if this
// marker ever appears in dist/).
import type { Forecast } from '../src/api/types';

export const PREVIEW_MARKER = 'KALKIHAWA_DESIGN_PREVIEW_ONLY';

const CATEGORIES: [number, string][] = [[50, 'Good'], [100, 'Satisfactory'], [200, 'Moderate'], [300, 'Poor'], [400, 'Very Poor'], [500, 'Severe']];
const TODAY_FOR: Record<number, number> = { 60: 72, 150: 207, 330: 340 };

export function sampleForecast(aqi: number): Forecast & { available: true } {
  const level = aqi > 190 ? 'Alert' : aqi > 100 ? 'Caution' : 'none';
  return {
    city: 'Jaipur', showing: 'tomorrow', available: true, stale: false, status: 'ok', message_en: PREVIEW_MARKER,
    today: '2026-12-23', tomorrow: '2026-12-24', target_date: '2026-12-24', bulletin_date: '2026-12-23', last_available_target_date: '2026-12-24',
    predicted_aqi: aqi, category: CATEGORIES.find(([max]) => aqi <= max)?.[1] ?? 'Severe',
    warning: { level, message_en: PREVIEW_MARKER, rule: PREVIEW_MARKER },
    aqi_today: TODAY_FOR[aqi] ?? aqi, explanation: null, created_at: null, is_live: null,
    weather_hours_not_day1: null, model_version: 'design-preview',
  };
}
