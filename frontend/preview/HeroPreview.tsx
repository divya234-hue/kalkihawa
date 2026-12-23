// DESIGN PREVIEW ONLY: the hero with sample numbers (see sample-forecasts.ts).
import { useState } from 'react';
import { Hero } from '../src/components/Hero';
import { TopBar } from '../src/components/TopBar';
import { type Lang, strings } from '../src/i18n/strings';
import type { Theme } from '../src/sky/sky';
import { sampleForecast } from './sample-forecasts';

export function HeroPreview({ aqi, theme, startLang }: { aqi: number; theme: Theme; startLang: Lang }) {
  const [lang, setLang] = useState<Lang>(startLang);
  return (
    <>
      <p className="preview-banner">Design preview, sample numbers, not a forecast. AQI {aqi}, {theme} mode.</p>
      <Hero forecast={sampleForecast(aqi)} lang={lang} theme={theme}
        controls={<TopBar cities={Object.keys(strings.city)} city="Jaipur" lang={lang} onCity={() => {}} onLang={setLang} />} />
    </>
  );
}
