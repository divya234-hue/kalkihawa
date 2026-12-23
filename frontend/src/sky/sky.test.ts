import { describe, expect, it } from 'vitest';
import { contrast, luminance, MIN_CONTRAST, skyFor, textBackgrounds, worstContrast } from './sky';

describe('sky', () => {
  it('computes WCAG contrast like the specification', () => {
    expect(contrast('#000000', '#ffffff')).toBeCloseTo(21, 5);
    expect(contrast('#777777', '#ffffff')).toBeCloseTo(4.48, 2);
  });

  for (const theme of ['light', 'dark'] as const) {
    it(`keeps text readable (>= 4.5:1) at every AQI from 0 to 500, ${theme} mode`, () => {
      for (let aqi = 0; aqi <= 500; aqi++) {
        const sky = skyFor(aqi, theme);
        const backgrounds = textBackgrounds(sky);
        expect(worstContrast(sky.ink, backgrounds), `AQI ${aqi}`).toBeGreaterThanOrEqual(MIN_CONTRAST);
        expect(worstContrast(sky.inkSoft, backgrounds), `AQI ${aqi} soft text`).toBeGreaterThanOrEqual(MIN_CONTRAST);
      }
    });
  }

  it('gets hazier and dustier as AQI rises', () => {
    const [clean, moderate, poor] = [skyFor(60), skyFor(150), skyFor(330)];
    expect(clean.dustOpacity).toBe(0);
    expect(moderate.dustOpacity).toBeGreaterThan(clean.dustOpacity);
    expect(poor.dustOpacity).toBeGreaterThan(moderate.dustOpacity);
    expect(poor.hazeOpacity).toBeGreaterThan(moderate.hazeOpacity);
    expect(poor.sunOpacity).toBeLessThan(clean.sunOpacity);
    expect(luminance(poor.top)).toBeLessThan(luminance(clean.top));
  });
});
