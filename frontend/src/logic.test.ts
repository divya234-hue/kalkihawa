import { describe, expect, it } from 'vitest';
import { kindForStatus } from './api/client';
import { readTest2026 } from './api/performance';
import { pendingHindi, strings } from './i18n/strings';
import { warningDetailKey, worstFirst } from './pageLogic';
import { fx } from './test/fixtures';
import { cityHref, readPlace } from './url';

describe('API errors', () => {
  it('maps each status to what the page should say', () => {
    expect(kindForStatus(404)).toBe('not_found');
    expect(kindForStatus(422)).toBe('bad_request');
    expect(kindForStatus(429)).toBe('too_many');
    expect(kindForStatus(503)).toBe('database');
    expect(kindForStatus(502)).toBe('unreachable');
    expect(kindForStatus(500)).toBe('unreachable');
    expect(kindForStatus(418)).toBe('server');
  });
});

describe('readTest2026', () => {
  it('accepts the real /performance test block', () => {
    const t = readTest2026(fx.performance().test_2026);
    expect(t).not.toBeNull();
    expect(t!.cities).toBe(10);
  });
  it('rejects anything with a missing or wrong-typed field', () => {
    expect(readTest2026(null)).toBeNull();
    expect(readTest2026({})).toBeNull();
    const broken = structuredClone(fx.performance().test_2026) as { mae: { avg_city_model: unknown } };
    broken.mae.avg_city_model = '14.2';
    expect(readTest2026(broken)).toBeNull();
  });
});

describe('warning wording', () => {
  it('chooses the explanation from the level and the number', () => {
    expect(warningDetailKey('Alert', 324.4)).toBe('alertPoor');
    expect(warningDetailKey('Alert', 200.4)).toBe('alertPoor');
    expect(warningDetailKey('Alert', 195)).toBe('alertEarly');
    expect(warningDetailKey('Caution', 150)).toBe('Caution');
    expect(warningDetailKey('none', 82)).toBe('none');
  });
});

describe('worstFirst', () => {
  it('sorts by predicted AQI, cities without a forecast last', () => {
    const o = fx.overview();
    o.cities[0] = { ...o.cities[0]!, available: false, predicted_aqi: null };
    const sorted = worstFirst(o.cities);
    expect(sorted.at(-1)!.city).toBe(o.cities[0]!.city);
    const values = sorted.slice(0, -1).map((c) => c.predicted_aqi!);
    expect(values).toEqual([...values].sort((a, b) => b - a));
  });
});

describe('URL', () => {
  it('defaults to Jaipur in English and keeps city and language', () => {
    expect(readPlace('')).toEqual({ city: 'Jaipur', lang: 'en' });
    expect(readPlace('?city=Delhi&lang=hi')).toEqual({ city: 'Delhi', lang: 'hi' });
    expect(readPlace('?lang=xx')).toEqual({ city: 'Jaipur', lang: 'en' });
    expect(cityHref('Delhi', 'en')).toBe('?city=Delhi');
  });
});

describe('translation file', () => {
  const allEntries = (value: unknown, path = ''): { path: string; en: unknown; hi: unknown }[] => {
    if (value && typeof value === 'object' && 'hiReview' in value) {
      const e = value as unknown as { en: unknown; hi: unknown };
      return [{ path, en: e.en, hi: e.hi }];
    }
    if (value && typeof value === 'object') return Object.entries(value).flatMap(([k, v]) => allEntries(v, path ? `${path}.${k}` : k));
    return [];
  };
  const asText = (x: unknown): string => {
    if (typeof x === 'function') return String(x(...Array.from({ length: x.length }, () => '1')));
    if (Array.isArray(x)) return x.join(' ');
    return String(x);
  };

  it('every entry has English and Hindi of the same kind', () => {
    const entries = allEntries(strings);
    expect(entries.length).toBeGreaterThan(100);
    for (const e of entries) {
      expect(typeof e.hi, e.path).toBe(typeof e.en);
      expect(asText(e.hi).trim().length, e.path).toBeGreaterThan(0);
      if (Array.isArray(e.en)) expect((e.hi as unknown[]).length, e.path).toBe(e.en.length);
    }
  });

  it('no text says the air is safe', () => {
    for (const e of allEntries(strings)) {
      expect(asText(e.en), e.path).not.toMatch(/\bsafe\b/i);
      expect(asText(e.hi), e.path).not.toMatch(/सुरक्षित/);
    }
  });

  it('Hindi strings waiting for review are listed', () => {
    expect(pendingHindi()).toContain('warningDetail.alertEarly');
  });
});
