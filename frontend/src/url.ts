// The chosen city and language live in the page address (?city=Delhi&lang=hi), so a link always opens the same view.
import type { Lang } from './i18n/strings';

export const DEFAULT_CITY = 'Jaipur';

export type Place = { city: string; lang: Lang };

export function readPlace(search: string = window.location.search): Place {
  const params = new URLSearchParams(search);
  const city = (params.get('city') ?? '').trim();
  return { city: city || DEFAULT_CITY, lang: params.get('lang') === 'hi' ? 'hi' : 'en' };
}

export function cityHref(city: string, lang: Lang): string {
  const params = new URLSearchParams({ city });
  if (lang === 'hi') params.set('lang', 'hi');
  return `?${params.toString()}`;
}

/** Put the place in the address bar. `push` adds a history entry (the back button returns to the last city). */
export function writePlace(place: Place, push: boolean): void {
  const href = cityHref(place.city, place.lang);
  if (href === window.location.search) return;
  if (push) window.history.pushState(null, '', href);
  else window.history.replaceState(null, '', href);
}

/** The official spelling of a city typed in any case ("jaipur" -> "Jaipur"), or null if it is not a supported city. */
export function officialCity(name: string, supported: string[]): string | null {
  const key = name.trim().toLowerCase();
  return supported.find((c) => c.toLowerCase() === key) ?? null;
}
