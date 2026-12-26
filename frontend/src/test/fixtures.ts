// Test fixtures: REAL responses from the local API on the local database (the 10 predictions the job saved on
// 2026-12-23 evening, target 2026-12-24). scripts/save_frontend_fixtures.py saves them with the API clock set to:
//   2026-12-23 19:30 IST  tomorrow's forecast            forecast-*.json, overview.json
//   2026-12-24 13:00 IST  daytime: TODAY's forecast       *-daytime.json
//   2026-12-25 10:00 IST  nothing current (missed day)   *-stale.json
// Tests that need a state the saved data does not have (e.g. AQI 195) copy a real response and change one field;
// those copies are made inside the test and say so.
import type { CitiesResponse, Forecast, HealthResponse, HistoryResponse, OverviewResponse, PerformanceResponse } from '../api/types';
import cities from './fixtures/cities.json';
import delhi from './fixtures/forecast-delhi.json';
import hyderabad from './fixtures/forecast-hyderabad.json';
import delhiDaytime from './fixtures/forecast-delhi-daytime.json';
import jaipurDaytime from './fixtures/forecast-jaipur-daytime.json';
import jaipurStale from './fixtures/forecast-jaipur-stale.json';
import jaipur from './fixtures/forecast-jaipur.json';
import health from './fixtures/health.json';
import history from './fixtures/history-jaipur-30.json';
import overviewDaytime from './fixtures/overview-daytime.json';
import overviewStale from './fixtures/overview-stale.json';
import overview from './fixtures/overview.json';
import performance from './fixtures/performance.json';

const copy = <T,>(x: unknown): T => structuredClone(x) as T;

export const fx = {
  cities: () => copy<CitiesResponse>(cities),
  forecast: { Jaipur: () => copy<Forecast>(jaipur), Delhi: () => copy<Forecast>(delhi), Hyderabad: () => copy<Forecast>(hyderabad) },
  staleJaipur: () => copy<Forecast>(jaipurStale),
  daytime: { Jaipur: () => copy<Forecast>(jaipurDaytime), Delhi: () => copy<Forecast>(delhiDaytime) },
  overview: () => copy<OverviewResponse>(overview),
  overviewDaytime: () => copy<OverviewResponse>(overviewDaytime),
  overviewStale: () => copy<OverviewResponse>(overviewStale),
  historyJaipur: () => copy<HistoryResponse>(history),
  performance: () => copy<PerformanceResponse>(performance),
  health: () => copy<HealthResponse>(health),
};

/** A real forecast with only the predicted number (and the fields that follow from it) changed, for one test. */
export function withPrediction(base: Forecast, aqi: number, category: string, level: 'none' | 'Caution' | 'Alert'): Forecast {
  const f = structuredClone(base);
  f.predicted_aqi = aqi;
  f.category = category;
  if (f.warning) f.warning.level = level;
  return f;
}
