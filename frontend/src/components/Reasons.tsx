import { signed, wholeAqi } from '../aqi';
import type { Forecast, Reason } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';

const ARROW = { up: '↑', down: '↓', none: '·' } as const;

/** One reason: its name, a bar growing up (right) or down (left) from "today", and the words. */
function ReasonRow({ reason, largest, lang }: { reason: Reason; largest: number; lang: Lang }) {
  const width = largest > 0 ? (reason.size / largest) * 50 : 0; // half the track is the most a bar can take
  return (
    <li className="reason">
      <span className="reason-name">{trName(strings.reasonGroup, reason.group, lang)}</span>
      <span className="reason-track" aria-hidden="true">
        <span className={`reason-bar reason-bar-${reason.direction}`} style={{ width: `${width}%` }} />
      </span>
      <span className="reason-text">
        <span className="reason-arrow" aria-hidden="true">{ARROW[reason.direction]}</span>{' '}
        {tr(strings.push[reason.direction], lang)(reason.size.toFixed(1))}
      </span>
    </li>
  );
}

/** "The model's reasons": today's level on its own, then the 3 biggest other reasons, then how they add up. */
export function Reasons({ forecast, lang }: { forecast: Forecast; lang: Lang }) {
  const e = forecast.explanation;
  if (!e || forecast.predicted_aqi == null || forecast.aqi_today == null) {
    return <p className="muted">{tr(strings.noReasons, lang)}</p>;
  }
  const rest = e.other_reasons_total + e.model_base; // everything not listed, so the lines add up exactly
  const largest = Math.max(e.todays_level.size, ...e.top_reasons.map((r) => r.size));
  return (
    <>
      <p className="lead">{tr(strings.reasonsIntro, lang)}</p>
      <h3 className="subhead">{tr(strings.todaysLevelTitle, lang)}</h3>
      <ul className="reasons">
        <ReasonRow reason={e.todays_level} largest={largest} lang={lang} />
      </ul>
      <h3 className="subhead">{tr(strings.topReasonsTitle, lang)}</h3>
      <ol className="reasons">
        {e.top_reasons.map((r) => <ReasonRow key={r.group} reason={r} largest={largest} lang={lang} />)}
      </ol>
      <p className="reasons-rest">{tr(strings.otherReasons, lang)(signed(rest))}</p>
      <p className="reasons-sum">
        {tr(strings.addsUp, lang)(forecast.aqi_today, signed(e.predicted_change), wholeAqi(forecast.predicted_aqi))}
      </p>
    </>
  );
}
