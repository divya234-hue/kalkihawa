// The API's OpenAPI schema leaves `test_2026` open (it is the committed summary of the locked 2026 test).
// This file describes the parts the page uses and CHECKS them when they arrive: if anything is missing or not a
// number, the section shows an error instead of guessing.

export type Counts = { tp: number; fp: number; fn: number; actual_days: number; precision: number; recall: number };
export type Test2026 = {
  test_target_dates: [string, string];
  rows: number;
  days_per_city: number;
  cities: number;
  alert_cutoff_model: number;
  alert_cutoff_persistence: number;
  mae: {
    avg_city_model: number;
    avg_city_persistence: number;
    improvement: number;
    improvement_95_interval: [number, number];
    per_city: Record<string, { model: number; persistence: number }>;
  };
  alert: Record<'all_cities' | 'all_except_delhi', { model: Counts; persistence: Counts }>;
  new_alert_days: { model: { other_9_cities: { new_days: number; caught: number } } };
  city_months_lost_to_persistence: { lost: number; of: number };
};

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const isDate = (v: unknown) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);

function isCounts(v: unknown): v is Counts {
  return isObj(v) && ['tp', 'fp', 'fn', 'actual_days', 'precision', 'recall'].every((k) => isNum(v[k]));
}

/** The checked test summary, or null if its shape is not what the page needs. */
export function readTest2026(raw: unknown): Test2026 | null {
  if (!isObj(raw)) return null;
  const { test_target_dates: dates, mae, alert, new_alert_days: jumps, city_months_lost_to_persistence: months } = raw;
  if (!Array.isArray(dates) || dates.length !== 2 || !dates.every(isDate)) return null;
  if (!isNum(raw.rows) || !isNum(raw.days_per_city) || !isNum(raw.cities) || !isNum(raw.alert_cutoff_model) || !isNum(raw.alert_cutoff_persistence)) return null;
  if (!isObj(mae) || !isNum(mae.avg_city_model) || !isNum(mae.avg_city_persistence) || !isNum(mae.improvement)) return null;
  const interval = mae.improvement_95_interval;
  if (!Array.isArray(interval) || interval.length !== 2 || !interval.every(isNum)) return null;
  if (!isObj(mae.per_city) || !Object.values(mae.per_city).every((c) => isObj(c) && isNum(c.model) && isNum(c.persistence))) return null;
  if (!isObj(alert)) return null;
  for (const scope of ['all_cities', 'all_except_delhi']) {
    const s = alert[scope];
    if (!isObj(s) || !isCounts(s.model) || !isCounts(s.persistence)) return null;
  }
  const other = isObj(jumps) && isObj(jumps.model) ? jumps.model.other_9_cities : undefined;
  if (!isObj(other) || !isNum(other.new_days) || !isNum(other.caught)) return null;
  if (!isObj(months) || !isNum(months.lost) || !isNum(months.of)) return null;
  return raw as unknown as Test2026;
}
