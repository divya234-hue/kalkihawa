import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { formatDay, formatShortDay, oneDecimal } from '../aqi';
import type { HistoryResponse } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';
import type { Theme } from '../sky/sky';
import { DAY_OPTIONS } from '../pageLogic';
import { CHART } from '../theme';

type Row = HistoryResponse['live'][number];
const MIN_LIVE_ROWS_FOR_CHART = 2; // a line needs at least two points

/** Legend drawn in HTML above the chart: a line key (solid or dashed) and the name, in text colours. */
function Legend({ lang, theme }: { lang: Lang; theme: Theme }) {
  const c = CHART[theme];
  const key = (colour: string, dashed: boolean) => (
    <svg width="28" height="10" aria-hidden="true">
      <line x1="1" y1="5" x2="27" y2="5" stroke={colour} strokeWidth="2" strokeLinecap="round" strokeDasharray={dashed ? '6 4' : undefined} />
    </svg>
  );
  return (
    <p className="legend">
      <span>{key(c.actual, false)} {tr(strings.seriesActual, lang)}</span>
      <span>{key(c.predicted, true)} {tr(strings.seriesPredicted, lang)}</span>
    </p>
  );
}

/** Predicted (dashed) and actual (solid) AQI over time, with the same numbers in a table underneath. */
export function PredActualChart({ rows, city, lang, theme }: { rows: Row[]; city: string; lang: Lang; theme: Theme }) {
  const c = CHART[theme];
  const first = rows[0];
  const last = rows[rows.length - 1];
  if (!first || !last) return <p className="muted">{tr(strings.noRows, lang)}</p>;
  const byDate = new Map(rows.map((r) => [r.target_date, r]));
  const label = tr(strings.chartLabel, lang)(trName(strings.city, city, lang), rows.length,
    formatDay(first.target_date, lang, false), formatDay(last.target_date, lang, false));
  const tick = { fill: c.axis, fontSize: 13 };
  return (
    <>
      <Legend lang={lang} theme={theme} />
      <figure className="chart" aria-label={label}>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={c.grid} />
            <XAxis dataKey="target_date" tickFormatter={(d: string) => formatShortDay(d, lang)} tick={tick}
              stroke={c.grid} tickLine={false} minTickGap={28} />
            <YAxis width={40} tick={tick} stroke={c.grid} tickLine={false} axisLine={false} allowDecimals={false}
              domain={[0, 'auto']} />
            <Tooltip isAnimationActive={false} cursor={{ stroke: c.axis, strokeWidth: 1 }}
              content={({ active, label: date }) => {
                const row = typeof date === 'string' ? byDate.get(date) : undefined;
                if (!active || !row) return null;
                return (
                  <div className="chart-tip" style={{ background: c.surface, color: c.text, borderColor: c.grid }}>
                    <strong>{formatDay(row.target_date, lang)}</strong>
                    <span>{tr(strings.seriesActual, lang)}: {row.actual_aqi ?? tr(strings.notYetKnown, lang)}</span>
                    <span>{tr(strings.seriesPredicted, lang)}: {oneDecimal(row.predicted_aqi)}</span>
                    <span>{tr(strings.persistenceName, lang)}: {row.persistence_aqi}</span>
                  </div>
                );
              }} />
            <Line type="linear" dataKey="actual_aqi" stroke={c.actual} strokeWidth={2} dot={false}
              activeDot={{ r: 4, stroke: c.surface, strokeWidth: 2 }} isAnimationActive={false} />
            <Line type="linear" dataKey="predicted_aqi" stroke={c.predicted} strokeWidth={2} strokeDasharray="6 4" dot={false}
              activeDot={{ r: 4, stroke: c.surface, strokeWidth: 2 }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </figure>
      <details className="table-toggle">
        <summary><span>{tr(strings.showTable, lang)}</span></summary>
        <div className="table-scroll">
          <table>
            <caption className="sr-only">{label}</caption>
            <thead>
              <tr>
                <th scope="col">{tr(strings.colDate, lang)}</th>
                <th scope="col">{tr(strings.seriesActual, lang)}</th>
                <th scope="col">{tr(strings.seriesPredicted, lang)}</th>
                <th scope="col">{tr(strings.persistenceName, lang)}</th>
                <th scope="col">{tr(strings.colError, lang)}</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.target_date}>
                  <th scope="row">{formatDay(r.target_date, lang)}</th>
                  <td>{r.actual_aqi ?? tr(strings.notYetKnown, lang)}</td>
                  <td>{oneDecimal(r.predicted_aqi)}</td>
                  <td>{r.persistence_aqi}</td>
                  <td>{r.actual_aqi == null ? '' : oneDecimal(Math.abs(r.predicted_aqi - r.actual_aqi))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

type Props = { history: HistoryResponse; lang: Lang; theme: Theme; days: number; onDays: (d: number) => void };

/** Two clearly separate records: LIVE (saved in advance) and the 2026 TEST (predicted afterwards). Never mixed. */
export function History({ history, lang, theme, days, onDays }: Props) {
  const known = history.live.filter((r) => r.actual_aqi != null);
  const waiting = history.live.filter((r) => r.actual_aqi == null);
  return (
    <>
      <fieldset className="days">
        <legend>{tr(strings.daysLabel, lang)}</legend>
        {DAY_OPTIONS.map((d) => (
          <label key={d}>
            <input type="radio" name="history-days" value={d} checked={days === d} onChange={() => onDays(d)} />
            <span>{tr(strings.dayOption, lang)(d)}</span>
          </label>
        ))}
      </fieldset>

      <div className="record record-live">
        <h3 className="subhead">{tr(strings.liveTitle, lang)}</h3>
        <p>{tr(strings.liveIntro, lang)}</p>
        <p>{tr(strings.liveCounts, lang)(history.live.length, known.length)}</p>
        {waiting.map((r) => <p key={r.target_date} className="muted">{tr(strings.liveWaiting, lang)(formatDay(r.target_date, lang))}</p>)}
        {known.length >= MIN_LIVE_ROWS_FOR_CHART
          ? <PredActualChart rows={known} city={history.city} lang={lang} theme={theme} />
          : <p className="muted">{tr(strings.liveChartLater, lang)}</p>}
      </div>

      <div className="record record-test">
        <h3 className="subhead">{tr(strings.testTitle, lang)}</h3>
        <p>{tr(strings.testIntro, lang)}</p>
        <PredActualChart rows={history.test_2026} city={history.city} lang={lang} theme={theme} />
      </div>
    </>
  );
}
