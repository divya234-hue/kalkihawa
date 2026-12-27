import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { useApi } from './api/client';
import type { AssistantStatus, CitiesResponse, Forecast, HealthResponse, HistoryResponse, OverviewResponse, PerformanceResponse } from './api/types';
import { Assistant } from './components/Assistant';
import { CityList } from './components/CityList';
import { Footer } from './components/Footer';
import { ForecastHero, HeroMessage } from './components/Hero';
import { Performance } from './components/Performance';
import { Reasons } from './components/Reasons';
import { Section, WhenLoaded } from './components/Section';
import { TopBar } from './components/TopBar';
import { type Lang, strings, tr, trName } from './i18n/strings';
import { HERO_HEADING_ID, listDay } from './pageLogic';
import { useTheme, useWideScreen } from './theme';
import { officialCity, type Place, readPlace, writePlace } from './url';

// The chart library is large, so the history section is downloaded only when the page shows it.
const History = lazy(() => import('./components/History').then((m) => ({ default: m.History })));

const DEFAULT_DAYS = 90;
const WIDE_LAYOUT = '72rem';
const REASONS_HEADING_ID = 'reasons-heading';

/** The whole page. It only reads from the API; while something is loading or failed, it says so. */
export default function App() {
  const [place, setPlace] = useState<Place>(() => readPlace());
  const [days, setDays] = useState<number>(DEFAULT_DAYS);
  const theme = useTheme();
  // on wide screens the model's reasons sit beside the forecast, in the hero's empty right half
  const wide = useWideScreen(WIDE_LAYOUT);
  const focusHero = useRef(false);
  const cities = useApi<CitiesResponse>('/cities');
  // a city typed in another case (?city=jaipur) is shown with its official name, and the address bar follows
  const official = cities.state === 'ok' ? officialCity(place.city, cities.data.cities.map((c) => c.name)) : null;
  const city = official ?? place.city;
  const { lang } = place;
  const q = encodeURIComponent(city);

  const forecast = useApi<Forecast>(`/forecast?city=${q}`);
  const overview = useApi<OverviewResponse>('/overview');
  const history = useApi<HistoryResponse>(`/history?city=${q}&days=${days}`);
  const performance = useApi<PerformanceResponse>('/performance');
  const health = useApi<HealthResponse>('/health');
  // the assistant section appears only when the API says it is switched on; if this request fails, it stays hidden
  const assistant = useApi<AssistantStatus>('/assistant');

  // In the daytime the page shows today's forecast (or none). When the visitor comes back to the tab, look again,
  // so tomorrow's forecast replaces it as soon as it exists (after about 18:20 IST).
  const waitingForTomorrow = forecast.state === 'ok' && forecast.data.showing !== 'tomorrow';
  const { retry: retryForecast } = forecast;
  const { retry: retryOverview } = overview;
  useEffect(() => {
    if (!waitingForTomorrow) return;
    const lookAgain = () => {
      if (document.visibilityState !== 'visible') return;
      retryForecast();
      retryOverview();
    };
    document.addEventListener('visibilitychange', lookAgain);
    return () => document.removeEventListener('visibilitychange', lookAgain);
  }, [waitingForTomorrow, retryForecast, retryOverview]);

  // keep the address bar, the page language and the tab title in step with what is shown
  useEffect(() => writePlace({ city, lang }, false), [city, lang]);
  useEffect(() => {
    const back = () => setPlace(readPlace());
    window.addEventListener('popstate', back);
    return () => window.removeEventListener('popstate', back);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = `${tr(strings.siteName, lang)}: ${trName(strings.city, city, lang)}`;
  }, [lang, city]);

  const choose = useCallback((next: string, fromList: boolean) => {
    const updated = { city: next, lang: place.lang };
    writePlace(updated, true);
    setPlace(updated);
    if (fromList) {
      const smooth = !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      window.scrollTo({ top: 0, behavior: smooth ? 'smooth' : 'auto' });
      focusHero.current = true; // after the new city renders, move keyboard focus to its heading
    }
  }, [place.lang]);
  const chooseLang = useCallback((next: Lang) => setPlace((p) => ({ ...p, lang: next })), []);

  useEffect(() => {
    if (focusHero.current && forecast.state !== 'loading') {
      focusHero.current = false;
      document.getElementById(HERO_HEADING_ID)?.focus({ preventScroll: true });
    }
  }, [forecast.state, city]);

  const retryAll = () => [cities, forecast, overview, history, performance, health].forEach((r) => r.retry());
  const cityNames = cities.state === 'ok' ? cities.data.cities.map((c) => c.name) : [];
  const controls = <TopBar cities={cityNames} city={city} lang={lang} onCity={(c) => choose(c, false)} onLang={chooseLang} />;
  const heroProps = { lang, theme, controls };
  const cityName = trName(strings.city, city, lang);

  let hero;
  if (forecast.state === 'loading') {
    hero = <HeroMessage {...heroProps} message={{ kind: forecast.waking ? 'waking' : 'loading', city }} />;
  }
  else if (forecast.state === 'error') {
    hero = <HeroMessage {...heroProps} message={{ kind: 'error', error: forecast.error.kind, city, onRetry: retryAll }} />;
  } else if (!forecast.data.available) hero = <HeroMessage {...heroProps} message={{ kind: 'stale', forecast: forecast.data }} />;
  else {
    const aside = wide ? (
      <section aria-labelledby={REASONS_HEADING_ID}>
        <h2 id={REASONS_HEADING_ID} className="hero-aside-title">{tr(strings.reasonsTitle, lang)}</h2>
        <Reasons forecast={forecast.data} lang={lang} />
      </section>
    ) : undefined;
    hero = <ForecastHero {...heroProps} forecast={forecast.data} aside={aside} />;
  }
  // the reasons get their own section below the hero unless they are already shown beside the forecast
  const reasonsInHero = wide && forecast.state === 'ok' && forecast.data.available;

  return (
    <div className={`page page-${theme}`}>
      {hero}
      <main>
        {!reasonsInHero && (
          <Section id="reasons" title={tr(strings.reasonsTitle, lang)}>
            <WhenLoaded data={forecast} lang={lang}>
              {(f) => (f.available ? <Reasons forecast={f} lang={lang} /> : <p className="muted">{tr(strings.noReasons, lang)}</p>)}
            </WhenLoaded>
          </Section>
        )}
        <Section id="cities"
          title={overview.state === 'ok'
            ? tr(listDay(overview.data) === 'today' ? strings.citiesTitleToday : strings.citiesTitle, lang)(overview.data.cities.length)
            : tr(strings.citiesTitleNoCount, lang)}>
          <WhenLoaded data={overview} lang={lang}>
            {(o) => <CityList overview={o} city={city} lang={lang} onChoose={(c) => choose(c, true)} />}
          </WhenLoaded>
        </Section>
        {assistant.state === 'ok' && assistant.data.enabled && (
          <Section id="ask" title={tr(strings.askTitle, lang)}>
            <Assistant status={assistant.data} city={city} lang={lang}
              day={forecast.state === 'ok' && forecast.data.showing === 'tomorrow' ? 'tomorrow' : 'today'} />
          </Section>
        )}
        <Section id="history" title={tr(strings.historyTitle, lang)(cityName)}>
          <WhenLoaded data={history} lang={lang}>
            {(h) => (
              <Suspense fallback={<p className="muted" role="status">{tr(strings.loading, lang)}</p>}>
                <History history={h} lang={lang} theme={theme} days={days} onDays={setDays} />
              </Suspense>
            )}
          </WhenLoaded>
        </Section>
        <Section id="performance" title={tr(strings.perfTitle, lang)}>
          <WhenLoaded data={performance} lang={lang}>
            {(p) => <Performance performance={p} lang={lang} />}
          </WhenLoaded>
        </Section>
      </main>
      <Footer health={health} lang={lang} />
    </div>
  );
}
