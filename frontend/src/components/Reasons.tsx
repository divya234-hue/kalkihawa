import { formatDay, signed, wholeAqi } from '../aqi';
import type { Forecast, Reason } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';

const ARROW = { up: '↑', down: '↓', none: '·' } as const;

/** One reason: its name, a bar growing up (right) or down (left) from the starting day, and the words.
 *  compareWith is what it is compared with: "today", or the bulletin date for today's forecast. */
function ReasonRow({ reason, largest, lang, compareWith, name }: { reason: Reason; largest: number; lang: Lang; compareWith: string; name?: string }) {
  const width = largest > 0 ? (reason.size / largest) * 50 : 0; // half the track is the most a bar can take
  return (
    <li className="reason">
      <span className="reason-name">{name ?? trName(strings.reasonGroup, reason.group, lang)}</span>
      <span className="reason-track" aria-hidden="true">
        <span className={`reason-bar reason-bar-${reason.direction}`} style={{ width: `${width}%` }} />
      </span>
      <span className="reason-text">
        <span className="reason-arrow" aria-hidden="true">{ARROW[reason.direction]}</span>{' '}
        {tr(strings.push[reason.direction], lang)(reason.size.toFixed(1), compareWith)}
      </span>
    </li>
  );
}

/** "The model's reasons": the starting level on its own, then the 3 biggest other reasons, then how they add up.
 *  For tomorrow's forecast the start is today; for today's forecast (made yesterday evening) it is the bulletin
 *  it was made from, named by its date. */
export function Reasons({ forecast, lang }: { forecast: Forecast; lang: Lang }) {
  const e = forecast.explanation;
  if (!e || forecast.predicted_aqi == null || forecast.aqi_today == null) {
    return <p className="muted">{tr(strings.noReasons, lang)}</p>;
  }
  const rest = e.other_reasons_total + e.model_base; // everything not listed, so the lines add up exactly
  const largest = Math.max(e.todays_level.size, ...e.top_reasons.map((r) => r.size));
  const isToday = forecast.showing === 'today' && forecast.bulletin_date != null;
  const base = isToday ? formatDay(forecast.bulletin_date!, lang, false) : '';
  const compareWith = isToday ? base : tr(strings.todayWord, lang);
  return (
    <>
      <p className="lead">{isToday ? tr(strings.reasonsIntroToday, lang)(base) : tr(strings.reasonsIntro, lang)}</p>
      <h3 className="subhead">{isToday ? tr(strings.baseLevelTitle, lang)(base) : tr(strings.todaysLevelTitle, lang)}</h3>
      <ul className="reasons">
        <ReasonRow reason={e.todays_level} largest={largest} lang={lang} compareWith={compareWith}
          name={isToday ? tr(strings.baseLevelGroup, lang)(base) : undefined} />
      </ul>
      <h3 className="subhead">{tr(strings.topReasonsTitle, lang)}</h3>
      <ol className="reasons">
        {e.top_reasons.map((r) => <ReasonRow key={r.group} reason={r} largest={largest} lang={lang} compareWith={compareWith} />)}
      </ol>
      <p className="reasons-rest">{tr(strings.otherReasons, lang)(signed(rest))}</p>
      <p className="reasons-sum">
        {isToday
          ? tr(strings.addsUpToday, lang)(base, forecast.aqi_today, signed(e.predicted_change), wholeAqi(forecast.predicted_aqi))
          : tr(strings.addsUp, lang)(forecast.aqi_today, signed(e.predicted_change), wholeAqi(forecast.predicted_aqi))}
      </p>
    </>
  );
}
