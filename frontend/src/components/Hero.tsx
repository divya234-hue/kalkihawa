import type { CSSProperties, ReactNode } from 'react';
import { CATEGORY_COLOUR, formatDay, wholeAqi } from '../aqi';
import type { Forecast } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';
import { SkyBackdrop } from '../sky/SkyBackdrop';
import { skyFor, type Theme } from '../sky/sky';

type Props = {
  /** Must be a forecast for TOMORROW (available === true). Other states are shown by other components. */
  forecast: Forecast & { available: true };
  lang: Lang;
  theme: Theme;
  /** City picker and language switch, drawn on the sky */
  controls: ReactNode;
};

export function Hero({ forecast, lang, theme, controls }: Props) {
  const predicted = wholeAqi(forecast.predicted_aqi ?? 0);
  const today = forecast.aqi_today ?? 0;
  const sky = skyFor(predicted, theme);
  const category = forecast.category ?? '';
  const level = forecast.warning?.level ?? 'none';
  const cityName = trName(strings.city, forecast.city, lang);
  const categoryName = trName(strings.category, category, lang);
  const style = { '--ink': sky.ink, '--ink-soft': sky.inkSoft, '--sky-top': sky.top } as CSSProperties;

  return (
    <section className="hero" style={style} aria-labelledby="hero-date" lang={lang === 'hi' ? 'hi' : 'en'}>
      <SkyBackdrop sky={sky} />
      <div className="hero-inner">
        {controls}
        <div className="hero-forecast">
          <h1 id="hero-date" className="hero-date">
            {tr(strings.tomorrowOn, lang)(formatDay(forecast.target_date ?? forecast.tomorrow, lang))}
          </h1>
          <p className="sr-only">{tr(strings.heroScreenReader, lang)(cityName, predicted, categoryName)}</p>
          <p className="hero-number" aria-hidden="true">
            <span className="hero-number-label">{tr(strings.predictedAqiLabel, lang)}</span>
            {predicted}
          </p>
          <p className="hero-category">
            <span className="swatch" style={{ background: CATEGORY_COLOUR[category] ?? 'transparent' }} />
            {categoryName}
          </p>
          <div className={`hero-warning hero-warning-${level}`}>
            <p className="hero-warning-name">{tr(strings.warning[level], lang)}</p>
            <p className="hero-warning-detail">{tr(strings.warningDetail[level], lang)}</p>
          </div>
          <p className="hero-today">{tr(strings.todayComparison, lang)(today, predicted - today)}</p>
        </div>
      </div>
    </section>
  );
}
