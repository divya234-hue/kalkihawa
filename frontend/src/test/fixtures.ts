// Test fixtures: REAL responses saved from the local API (docker compose) on 2026-12-23,
// plus one real "no forecast for tomorrow" answer from the shifted-clock dev API (scripts/dev_api_shifted_clock.py).
// Tests that need a state the saved data does not have (e.g. AQI 195) copy a real response and change one field;
// those copies are made inside the test and say so.
import type { CitiesResponse, Forecast, HealthResponse, HistoryResponse, OverviewResponse, PerformanceResponse } from '../api/types';
import cities from './fixtures/cities.json';
import delhi from './fixtures/forecast-delhi.json';
import hyderabad from './fixtures/forecast-hyderabad.json';
import jaipurStale from './fixtures/forecast-jaipur-stale.json';
import jaipur from './fixtures/forecast-jaipur.json';
import health from './fixtures/health.json';
import history from './fixtures/history-jaipur-30.json';
import overview from './fixtures/overview.json';
import performance from './fixtures/performance.json';

const copy = <T,>(x: unknown): T => structuredClone(x) as T;

export const fx = {
  cities: () => copy<CitiesResponse>(cities),
  forecast: { Jaipur: () => copy<Forecast>(jaipur), Delhi: () => copy<Forecast>(delhi), Hyderabad: () => copy<Forecast>(hyderabad) },
  staleJaipur: () => copy<Forecast>(jaipurStale),
  overview: () => copy<OverviewResponse>(overview),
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
