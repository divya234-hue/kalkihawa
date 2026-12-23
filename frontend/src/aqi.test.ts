import { describe, expect, it } from 'vitest';
import { formatDay } from './aqi';

describe('formatDay (dates in IST)', () => {
  it('formats in English and in Hindi from the translation file', () => {
    expect(formatDay('2026-12-24', 'en')).toBe('Thursday, 24 December');
    expect(formatDay('2026-12-24', 'hi')).toBe('गुरुवार, 24 दिसंबर');
    expect(formatDay('2027-01-01', 'hi')).toBe('शुक्रवार, 1 जनवरी');
  });
});
