import { formatDay, oneDecimal, twoDecimals } from '../aqi';
import { readTest2026 } from '../api/performance';
import type { PerformanceResponse } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';
import { MIN_LIVE_DAYS, weaknesses } from '../pageLogic';

export function Performance({ performance, lang }: { performance: PerformanceResponse; lang: Lang }) {
  const t = readTest2026(performance.test_2026);
  const live = performance.live;
  if (!t) return <p className="muted">{tr(strings.sectionError, lang)}</p>;
  const [from, to] = t.test_target_dates;
  const [low, high] = t.mae.improvement_95_interval;
  const ofText = tr(strings.ofText, lang);
  const scopes = [['all_cities', strings.scopeAll], ['all_except_delhi', strings.scopeExDelhi]] as const;

  return (
    <>
      <p>{tr(strings.testPeriod, lang)(formatDay(from, lang, false), formatDay(to, lang, false), t.days_per_city, t.cities)}</p>
      <p className="lead">{tr(strings.maeHeadline, lang)(twoDecimals(t.mae.avg_city_model), twoDecimals(t.mae.avg_city_persistence))}</p>
      <p>{tr(strings.maeImprovement, lang)(twoDecimals(t.mae.improvement), twoDecimals(low), twoDecimals(high))}</p>

      {/* on wide screens the error table and the Alert results sit side by side */}
      <div className="perf-pair">
      <div>
      <h3 className="subhead">{tr(strings.perCityTitle, lang)}</h3>
      <div className="table-scroll">
        <table className="numbers">
          <thead>
            <tr>
              <th scope="col">{tr(strings.colCity, lang)}</th>
              <th scope="col">{tr(strings.colModel, lang)}</th>
              <th scope="col">{tr(strings.persistenceName, lang)}</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(t.mae.per_city).map(([city, m]) => {
              const loses = m.model > m.persistence;
              return (
                <tr key={city} className={loses ? 'row-loses' : undefined}>
                  <th scope="row">
                    {trName(strings.city, city, lang)}
                    {loses && <span className="row-note">{tr(strings.cityLoses, lang)}</span>}
                  </th>
                  <td>{oneDecimal(m.model)}</td>
                  <td>{oneDecimal(m.persistence)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      </div>
      <div>
      <h3 className="subhead">{tr(strings.alertsTitle, lang)}</h3>
      <p>{tr(strings.alertsIntro, lang)(t.alert_cutoff_model, t.alert_cutoff_persistence)}</p>
      <div className="table-scroll">
        {/* one block per group of cities: a full-width title row, then one row per method */}
        <table className="numbers alerts-table">
          <thead>
            <tr>
              <th scope="col">{tr(strings.colMethod, lang)}</th>
              <th scope="col">{tr(strings.colCaught, lang)}</th>
              <th scope="col">{tr(strings.colFalse, lang)}</th>
            </tr>
          </thead>
          {scopes.map(([key, scopeName]) => (
            <tbody key={key}>
              <tr className="group-row">
                <th scope="colgroup" colSpan={3}>{tr(scopeName, lang)}</th>
              </tr>
              {(['model', 'persistence'] as const).map((method) => {
                const c = t.alert[key][method];
                return (
                  <tr key={method}>
                    <th scope="row">{tr(method === 'model' ? strings.colModel : strings.persistenceName, lang)}</th>
                    <td>{ofText(c.tp, c.actual_days)}</td>
                    <td>{ofText(c.fp, c.tp + c.fp)}</td>
                  </tr>
                );
              })}
            </tbody>
          ))}
        </table>
      </div>

      </div>
      </div>

      <h3 className="subhead">{tr(strings.liveAccTitle, lang)}</h3>
      {live.days >= MIN_LIVE_DAYS && live.avg_city_model_mae != null && live.avg_city_persistence_mae != null
        ? <p>{tr(strings.liveResult, lang)(live.days, oneDecimal(live.avg_city_model_mae), oneDecimal(live.avg_city_persistence_mae))}</p>
        : <p>{tr(strings.liveTooFew, lang)(live.days, MIN_LIVE_DAYS)}</p>}

      <h3 className="subhead">{tr(strings.weakTitle, lang)}</h3>
      <ul className="weak">
        {weaknesses(t, lang).map((w) => <li key={w}>{w}</li>)}
      </ul>
    </>
  );
}
