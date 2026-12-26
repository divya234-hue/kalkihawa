import type { CSSProperties, ReactNode } from 'react';
import { CATEGORY_COLOUR, formatDay, wholeAqi } from '../aqi';
import { type ApiErrorKind, WAKE_LIMIT_MS } from '../api/client';
import type { Forecast } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';
import { SkyBackdrop } from '../sky/SkyBackdrop';
import { neutralSky, type Sky, skyFor, type Theme } from '../sky/sky';
import { HERO_HEADING_ID, warningDetailKey } from '../pageLogic';
import { AqiScale } from './AqiScale';

/** The sky, the top bar, and whatever goes in the text area. On wide screens `aside` sits to the right of it. */
function HeroFrame({ sky, lang, controls, busy, aside, compact, children }: {
  sky: Sky; lang: Lang; controls: ReactNode; busy?: boolean; aside?: ReactNode; compact?: boolean; children: ReactNode;
}) {
  const style = { '--ink': sky.ink, '--ink-soft': sky.inkSoft, '--sky-top': sky.top } as CSSProperties;
  return (
    // compact: a message with no number (loading, error, no forecast) does not need the tall sky
    <section className={compact ? 'hero hero-compact' : 'hero'} style={style} aria-labelledby={HERO_HEADING_ID} aria-busy={busy || undefined}
      lang={lang === 'hi' ? 'hi' : 'en'}>
      <SkyBackdrop sky={sky} />
      <div className="hero-inner">
        {controls}
        {aside ? (
          <div className="hero-body">
            <div className="hero-forecast">{children}</div>
            <aside className="hero-aside">{aside}</aside>
          </div>
        ) : <div className="hero-forecast">{children}</div>}
      </div>
    </section>
  );
}

type HeroProps = { lang: Lang; theme: Theme; controls: ReactNode; aside?: ReactNode };

/** A forecast with a number: tomorrow's (showing === 'tomorrow'), or, in the daytime before tomorrow's exists,
 *  TODAY's, made yesterday evening (showing === 'today'). Today's is always labelled as today's, with its date,
 *  and its 'today's AQI' is the bulletin it was made from, labelled with that bulletin's date. */
export function ForecastHero({ forecast, lang, theme, controls, aside }: HeroProps & { forecast: Forecast }) {
  const isToday = forecast.showing === 'today';
  const predicted = wholeAqi(forecast.predicted_aqi ?? 0);
  const today = forecast.aqi_today ?? 0;
  const day = formatDay(forecast.target_date ?? forecast.tomorrow, lang);
  const bulletin = forecast.bulletin_date ? formatDay(forecast.bulletin_date, lang, false) : '';
  const category = forecast.category ?? '';
  const level = forecast.warning?.level ?? 'none';
  const cityName = trName(strings.city, forecast.city, lang);
  const categoryName = trName(strings.category, category, lang);

  return (
    <HeroFrame sky={skyFor(predicted, theme)} lang={lang} controls={controls} aside={aside}>
      {isToday && <p className="hero-kicker">{tr(strings.todayKicker, lang)}</p>}
      <h1 id={HERO_HEADING_ID} className="hero-date" tabIndex={-1}>
        {isToday ? tr(strings.todayOn, lang)(day) : tr(strings.tomorrowOn, lang)(day)}
      </h1>
      <p className="sr-only">
        {tr(isToday ? strings.heroScreenReaderToday : strings.heroScreenReader, lang)(cityName, predicted, categoryName)}
      </p>
      <div aria-hidden="true">
        <p className="hero-number-label">{tr(strings.predictedAqiLabel, lang)}</p>
        <p className="hero-number">{predicted}</p>
      </div>
      <p className="hero-category">
        <span className="swatch" style={{ background: CATEGORY_COLOUR[category] ?? 'transparent' }} />
        <span>{categoryName}</span>
      </p>
      <AqiScale aqi={predicted} lang={lang} />
      <div className={`hero-warning hero-warning-${level}`}>
        <p className="hero-warning-name"><span>{tr(strings.warning[level], lang)}</span></p>
        <p className="hero-warning-detail">{tr(strings.warningDetail[warningDetailKey(level, predicted)], lang)}</p>
      </div>
      <p className="hero-today">
        {isToday ? tr(strings.baseLine, lang)(bulletin, today, predicted - today) : tr(strings.todayLine, lang)(today, predicted - today)}
      </p>
      {isToday && (
        <p className="hero-note">
          {forecast.status === 'missing' ? tr(strings.missing, lang)(formatDay(forecast.tomorrow, lang)) : tr(strings.tomorrowLater, lang)}
        </p>
      )}
      {forecast.is_live === false && <p className="hero-note">{tr(strings.lateNote, lang)}</p>}
    </HeroFrame>
  );
}

/** What the hero says when there is no forecast for tomorrow to show. Never a number, never an AQI sky. */
export type HeroMessageKind =
  | { kind: 'loading'; city: string }
  | { kind: 'waking'; city: string } // the free server is starting up; the page keeps trying
  | { kind: 'error'; error: ApiErrorKind; city: string; onRetry: () => void }
  | { kind: 'stale'; forecast: Forecast };

export function HeroMessage({ message, lang, theme, controls }: HeroProps & { message: HeroMessageKind }) {
  let title: string;
  const lines: string[] = [];
  let retry: (() => void) | null = null;
  const busy = message.kind === 'loading' || message.kind === 'waking';
  if (message.kind === 'loading') {
    title = tr(strings.loadingForecast, lang)(trName(strings.city, message.city, lang));
  } else if (message.kind === 'waking') {
    title = tr(strings.wakingTitle, lang);
    lines.push(tr(strings.wakingDetail, lang)(Math.round(WAKE_LIMIT_MS / 1000)));
  } else if (message.kind === 'stale') {
    const f = message.forecast;
    const tomorrow = formatDay(f.tomorrow, lang);
    title = tr(strings.staleTitle, lang);
    lines.push(f.status === 'not_yet' ? tr(strings.notYet, lang)(tomorrow) : tr(strings.missing, lang)(tomorrow));
    lines.push(tr(strings.noneToday, lang));
    lines.push(f.last_available_target_date
      ? tr(strings.latestSaved, lang)(formatDay(f.last_available_target_date, lang)) : tr(strings.noneSaved, lang));
  } else if (message.error === 'not_found') {
    title = tr(strings.unknownCityTitle, lang);
    lines.push(tr(strings.unknownCity, lang)(message.city));
  } else {
    retry = message.onRetry;
    if (message.error === 'database') title = tr(strings.dbDownTitle, lang);
    else if (message.error === 'too_many') title = tr(strings.tooManyTitle, lang);
    else title = tr(strings.apiDownTitle, lang);
    lines.push(tr(message.error === 'too_many' ? strings.tooManyDetail : strings.apiDownDetail, lang));
  }
  return (
    <HeroFrame sky={neutralSky(theme)} lang={lang} controls={controls} busy={busy} compact>
      <div className={`hero-message hero-message-${message.kind}`} role={busy ? 'status' : undefined}>
        <h1 id={HERO_HEADING_ID} className="hero-message-title" tabIndex={-1}>{title}</h1>
        {lines.map((line) => <p key={line} className="hero-message-line">{line}</p>)}
        {retry && <button type="button" className="hero-button" onClick={retry}><span>{tr(strings.retry, lang)}</span></button>}
      </div>
    </HeroFrame>
  );
}
