import { CATEGORY_COLOUR, formatShortDay, wholeAqi } from '../aqi';
import type { OverviewResponse } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';
import { listDay, worstFirst } from '../pageLogic';
import { cityHref } from '../url';
import { AqiScale } from './AqiScale';

type Props = { overview: OverviewResponse; city: string; lang: Lang; onChoose: (city: string) => void };

export function CityList({ overview, city, lang, onChoose }: Props) {
  const day = listDay(overview);
  return (
    <>
      <p className="lead">{tr(day === 'today' ? strings.citiesIntroToday : strings.citiesIntro, lang)}</p>
      <ol className="cities">
        {worstFirst(overview.cities).map((item) => {
          const name = trName(strings.city, item.city, lang);
          const chosen = item.city === city;
          const level = item.warning_level ?? 'none';
          const ok = item.available && item.predicted_aqi != null;
          // today's forecast in a list about tomorrow (e.g. a city the 18:20 run skipped) says so on its row
          const otherDay = item.showing === 'today' && day === 'tomorrow';
          const aqi = ok ? wholeAqi(item.predicted_aqi!) : null;
          return (
            <li key={item.city}>
              <a className="city-row" href={cityHref(item.city, lang)} aria-current={chosen ? 'true' : undefined}
                onClick={(e) => {
                  if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return; // new tab etc.: let the browser do it
                  e.preventDefault();
                  onChoose(item.city);
                }}>
                <span className="city-name">
                  {name}
                  {chosen && <span className="city-shown"> ({tr(strings.cityShown, lang)})</span>}
                </span>
                {ok && aqi !== null ? (
                  <>
                    <span className="city-aqi">{aqi}</span>
                    <span className="city-meta">
                      <span className="city-category">
                        <span className="swatch swatch-small" style={{ background: CATEGORY_COLOUR[item.category ?? ''] ?? 'transparent' }} />
                        {trName(strings.category, item.category ?? '', lang)}
                      </span>
                      {level !== 'none' && <span className={`city-warning city-warning-${level}`}><span>{tr(strings.warning[level], lang)}</span></span>}
                      {otherDay && <span className="city-day">{tr(strings.cityTodaysForecast, lang)}</span>}
                      {item.aqi_today != null && (
                        <span className="city-today">
                          {item.showing === 'today' && item.bulletin_date
                            ? tr(strings.cityBase, lang)(formatShortDay(item.bulletin_date, lang), item.aqi_today)
                            : tr(strings.cityToday, lang)(item.aqi_today)}
                        </span>
                      )}
                    </span>
                    <AqiScale aqi={aqi} lang={lang} size="mini" />
                  </>
                ) : (
                  <span className="city-meta city-missing">{tr(strings.cityNoForecast, lang)}</span>
                )}
              </a>
            </li>
          );
        })}
      </ol>
    </>
  );
}
