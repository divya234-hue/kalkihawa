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
  return (
    <header className="topbar">
      <p className="wordmark">{tr(strings.siteName, lang)}</p>
      <div className="topbar-controls">
        <label className="city-picker">
          <span className="sr-only">{tr(strings.cityLabel, lang)}</span>
          <select value={city} onChange={(e) => onCity(e.target.value)}>
            {cities.map((c) => <option key={c} value={c}>{trName(strings.city, c, lang)}</option>)}
          </select>
        </label>
        <div className="lang-switch" role="group" aria-label={tr(strings.languageLabel, lang)}>
          <button type="button" lang="hi" aria-pressed={lang === 'hi'} onClick={() => onLang('hi')}>हिन्दी</button>
          <button type="button" lang="en" aria-pressed={lang === 'en'} onClick={() => onLang('en')}>English</button>
        </div>
      </div>
    </header>
  );
}
