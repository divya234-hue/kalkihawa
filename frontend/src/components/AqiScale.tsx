import { AQI_MAX, bandOf, CATEGORY_BANDS, CATEGORY_COLOUR } from '../aqi';
import { type Lang, strings, tr, trName } from '../i18n/strings';

type Props = { aqi: number; lang: Lang; size?: 'hero' | 'mini' };

/**
 * A slim 0-500 scale with the six CPCB bands and a marker at the AQI.
 * Readable without colour: the band limits are written under it (hero size), the marker is a shape, and the
 * band the AQI falls in has a thicker outline. Screen readers get one sentence instead of the drawing.
 */
export function AqiScale({ aqi, lang, size = 'hero' }: Props) {
  const band = bandOf(aqi);
  const position = (Math.min(Math.max(aqi, 0), AQI_MAX) / AQI_MAX) * 100;
  const label = tr(strings.scaleLabel, lang)(aqi, trName(strings.category, band.name, lang), band.min, band.max);
  return (
    <div className={`scale scale-${size}`} role="img" aria-label={label}>
      <div className="scale-bar">
        {CATEGORY_BANDS.map((b, i) => {
          const width = ((b.max - (CATEGORY_BANDS[i - 1]?.max ?? 0)) / AQI_MAX) * 100;
          return (
            <span key={b.name} className={`scale-band${b === band ? ' scale-band-current' : ''}`}
              // the small scales in the city list colour only the band the city is in; the others are plain grey
              style={{ width: `${width}%`, background: size === 'mini' && b !== band ? undefined : CATEGORY_COLOUR[b.name] }} />
          );
        })}
        <span className="scale-marker" style={{ left: `${position}%` }} />
      </div>
      {size === 'hero' && (
        <div className="scale-ticks">
          {[0, ...CATEGORY_BANDS.map((b) => b.max)].map((t) => (
            <span key={t} style={{ left: `${(t / AQI_MAX) * 100}%` }}>{t}</span>
          ))}
        </div>
      )}
    </div>
  );
}
