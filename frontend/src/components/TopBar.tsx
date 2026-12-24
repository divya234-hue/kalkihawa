import { type Lang, strings, tr, trName } from '../i18n/strings';

type Props = {
  cities: string[];
  city: string;
  lang: Lang;
  onCity: (city: string) => void;
  onLang: (lang: Lang) => void;
};

/** Site name, city picker and the Hindi/English switch. Native controls, so keyboards and screen readers just work. */
export function TopBar({ cities, city, lang, onCity, onLang }: Props) {
  // the URL may name a city the API does not know: keep it in the list so the picker shows the truth
  const options = cities.includes(city) ? cities : [city, ...cities];
  return (
    <header className="topbar">
      <p className="wordmark">{tr(strings.siteName, lang)}</p>
      <div className="topbar-controls">
        <label className="city-picker">
          <span className="sr-only">{tr(strings.cityLabel, lang)}</span>
          <select value={city} onChange={(e) => onCity(e.target.value)}>
            {options.map((c) => <option key={c} value={c}>{trName(strings.city, c, lang)}</option>)}
          </select>
          {/* the arrow: a plain chevron in the text colour; clicks pass through to the select */}
          <svg className="city-picker-arrow" viewBox="0 0 12 8" aria-hidden="true">
            <path d="M1.5 1.75 6 6.25l4.5-4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </label>
        <div className="lang-switch" role="group" aria-label={tr(strings.languageLabel, lang)}>
          <button type="button" lang="hi" aria-pressed={lang === 'hi'} onClick={() => onLang('hi')}><span>हिन्दी</span></button>
          <button type="button" lang="en" aria-pressed={lang === 'en'} onClick={() => onLang('en')}><span>English</span></button>
        </div>
      </div>
    </header>
  );
}
