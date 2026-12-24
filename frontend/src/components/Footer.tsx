import { formatDateTime } from '../aqi';
import type { Loadable } from '../api/client';
import type { HealthResponse } from '../api/types';
import { type Lang, strings, tr } from '../i18n/strings';

export function Footer({ health, lang }: { health: Loadable<HealthResponse>; lang: Lang }) {
  const job = health.state === 'ok' ? health.data.last_successful_job : null;
  // the credit sentences come as the text around their links: [before, between, after] and [before, after]
  const [aqiBefore, aqiBetween, aqiAfter] = tr(strings.creditAqi, lang);
  const [weatherBefore, weatherAfter] = tr(strings.creditWeather, lang);
  return (
    <footer className="footer">
      <div className="section-inner">
        <h2 className="footer-title">{tr(strings.creditsTitle, lang)}</h2>
        <ul className="credits">
          <li>
            {aqiBefore}<a href="https://cpcb.gov.in/aqi_bulletin.php">CPCB</a>
            {aqiBetween}<a href="https://github.com/urbanemissionsinfo/AQI_bulletins">UrbanEmissions.info</a>
            {aqiAfter}
          </li>
          <li>
            {weatherBefore}<a href="https://open-meteo.com/">Open-Meteo.com</a>{weatherAfter}
          </li>
        </ul>
        <p>{job ? tr(strings.lastUpdated, lang)(formatDateTime(job.finished_at, lang)) : tr(strings.lastUpdatedUnknown, lang)}</p>
        {health.state === 'ok' && <p className="muted">{tr(strings.modelVersion, lang)(health.data.model_version)}</p>}
        <p className="disclaimer">{tr(strings.disclaimer, lang)}</p>
      </div>
    </footer>
  );
}
