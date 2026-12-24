// Light or dark, following the device setting.
import { useEffect, useState } from 'react';
import type { Theme } from './sky/sky';

const QUERY = '(prefers-color-scheme: dark)';

const darkQuery = () => (typeof window.matchMedia === 'function' ? window.matchMedia(QUERY) : null);

export function useTheme(): Theme {
  const [theme, setTheme] = useState<Theme>(() => (darkQuery()?.matches ? 'dark' : 'light'));
  useEffect(() => {
    const media = darkQuery();
    if (!media) return;
    const update = () => setTheme(media.matches ? 'dark' : 'light');
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);
  return theme;
}

// Chart colours for each theme. The two series colours were checked with the data-viz palette validator
// (colour-blind separation and contrast): light #257de0 / #f47230 on #ffffff, dark #338ced / #e76624 on #141a20.
// Light-mode orange is below 3:1 on white, so the predicted line is also dashed, has a legend, and has a table view.
export const CHART = {
  light: { actual: '#257de0', predicted: '#f47230', grid: '#e3e6e9', axis: '#5a6670', surface: '#ffffff', text: '#15212b' },
  dark: { actual: '#338ced', predicted: '#e76624', grid: '#2a333c', axis: '#a3adb6', surface: '#141a20', text: '#eef0f2' },
} as const;

/** True while the window is at least `minWidth` wide (e.g. '72rem'); follows resizing. */
export function useWideScreen(minWidth: string): boolean {
  const query = `(min-width: ${minWidth})`;
  const [wide, setWide] = useState(() => typeof window !== 'undefined' && !!window.matchMedia?.(query).matches);
  useEffect(() => {
    const media = window.matchMedia?.(query);
    if (!media) return;
    const update = () => setWide(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, [query]);
  return wide;
}
