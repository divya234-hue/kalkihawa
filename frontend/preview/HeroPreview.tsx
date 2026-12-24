// DESIGN PREVIEW ONLY: the hero with sample numbers (see sample-forecasts.ts).
import { useEffect, useState } from 'react';
import { ForecastHero } from '../src/components/Hero';
import { TopBar } from '../src/components/TopBar';
import { type Lang, strings } from '../src/i18n/strings';
import type { Theme } from '../src/sky/sky';
import { sampleForecast } from './sample-forecasts';

export function HeroPreview({ aqi, theme, startLang }: { aqi: number; theme: Theme; startLang: Lang }) {
  const [lang, setLang] = useState<Lang>(startLang);
  return (
    <>
      <p className="preview-banner">Design preview, sample numbers, not a forecast. AQI {aqi}, {theme} mode.</p>
      <ForecastHero forecast={sampleForecast(aqi)} lang={lang} theme={theme}
        controls={<TopBar cities={Object.keys(strings.city)} city="Jaipur" lang={lang} onCity={() => {}} onLang={setLang} />} />
    </>
  );
}

type Settings = { aqi: number; theme: Theme; lang: Lang };
declare global { interface Window { __setPreview?: (s: Settings) => void } }

/** The preview page: starts from the URL; preview/hero-checks.mjs switches it with window.__setPreview. */
export function PreviewRoot({ start }: { start: Settings }) {
  const [s, setS] = useState<Settings>(start);
  useEffect(() => { window.__setPreview = setS; }, []);
  return <HeroPreview key={s.lang} aqi={s.aqi} theme={s.theme} startLang={s.lang} />;
}
