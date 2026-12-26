// The daytime state: before tomorrow's forecast exists, the page shows TODAY's, made yesterday evening.
// Every response here is a REAL answer from the local API (src/test/fixtures.ts says at which IST clock time).
// The API decides which forecast is current; its own tests cover 00:05, 13:00, 18:25, a missed day and one
// missing city on the database. Here we check that the page labels each state correctly.
import { act, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import type { Forecast, OverviewResponse } from './api/types';
import { forgetApiAnswers } from './api/client';
import { CityList } from './components/CityList';
import { ForecastHero } from './components/Hero';
import { Reasons } from './components/Reasons';
import { fx } from './test/fixtures';

const controls = <span>controls</span>;
const SAFE_WORDS = /\bsafe\b|सुरक्षित/i;

describe('daytime hero: today\'s forecast, made yesterday evening (real answer at 13:00 IST on 24 December)', () => {
  it('English: labelled as today\'s with its date, never as tomorrow\'s', () => {
    const f = fx.daytime.Jaipur();
    expect(f.showing).toBe('today');
    const { container } = render(<ForecastHero forecast={f} lang="en" theme="light" controls={controls} />);
    expect(screen.getByText("Today's forecast, made yesterday evening")).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Today, Thursday, 24 December');
    expect(container.textContent).not.toMatch(/Tomorrow, /);
    expect(container.querySelector('.hero-number')).toHaveTextContent('150');
    // "today's AQI" is the bulletin the forecast was made from, with that bulletin's date
    expect(screen.getByText('AQI in the 23 December bulletin: 207. Today is predicted 57 lower.'))
      .toBeInTheDocument();
    expect(container.textContent).not.toContain("Today's AQI: 207");
    expect(screen.getByText("Tomorrow's forecast arrives after about 18:20 IST.")).toBeInTheDocument();
    expect(screen.getByText(/today \(forecast made yesterday evening\): predicted AQI 150/)).toHaveClass('sr-only');
    expect(container.textContent).not.toMatch(SAFE_WORDS);
  });

  it('Hindi: the same labels in Hindi', () => {
    const { container } = render(<ForecastHero forecast={fx.daytime.Jaipur()} lang="hi" theme="dark" controls={controls} />);
    expect(screen.getByText('आज का अनुमान, जो बीती शाम बना था')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('आज, गुरुवार, 24 दिसंबर');
    expect(screen.getByText(/23 दिसंबर के बुलेटिन में AQI: 207। आज 57 कम रहने का अनुमान है।/)).toBeInTheDocument();
    expect(screen.getByText('कल का अनुमान शाम लगभग 18:20 IST के बाद आएगा।')).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/कल, /);
  });

  it('after 21:00 with no forecast saved for tomorrow, today\'s still shows and says tomorrow\'s was not saved', () => {
    // copy of the real daytime answer with only `status` changed to what the API says after 21:00 (tested in the API)
    const f: Forecast = { ...fx.daytime.Jaipur(), status: 'missing' };
    render(<ForecastHero forecast={f} lang="en" theme="light" controls={controls} />);
    expect(screen.getByText('No forecast was saved for tomorrow (Friday, 25 December).')).toBeInTheDocument();
    expect(screen.queryByText("Tomorrow's forecast arrives after about 18:20 IST.")).toBeNull();
  });

  it('tomorrow\'s forecast (real answer at 19:30 IST) has no "today\'s forecast" label', () => {
    const { container } = render(<ForecastHero forecast={fx.forecast.Jaipur()} lang="en" theme="light" controls={controls} />);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Tomorrow, Thursday, 24 December');
    expect(container.querySelector('.hero-kicker')).toBeNull();
    expect(container.textContent).toContain("Today's AQI: 207");
  });
});

describe('daytime reasons: compared with the bulletin the forecast was made from', () => {
  it('English', () => {
    const { container } = render(<Reasons forecast={fx.daytime.Jaipur()} lang="en" />);
    expect(screen.getByText(/so each reason pushes today's AQI up or down compared with 23 December\./)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'The level on 23 December, on its own' })).toBeInTheDocument();
    expect(screen.getByText('AQI level on 23 December')).toBeInTheDocument();
    const reasonTexts = [...container.querySelectorAll('.reason-text')].map((e) => e.textContent ?? '');
    expect(reasonTexts).toHaveLength(4);
    expect(reasonTexts.every((t) => t.includes('compared with 23 December'))).toBe(true);
    expect(container.textContent).not.toContain('compared with today');
    expect(screen.getByText(/^Added up: 207 in the bulletin of 23 December, with a change of .*, gives the 150 predicted for today\.$/))
      .toBeInTheDocument();
  });

  it('Hindi', () => {
    const { container } = render(<Reasons forecast={fx.daytime.Jaipur()} lang="hi" />);
    expect(screen.getByRole('heading', { name: '23 दिसंबर का स्तर, अलग से' })).toBeInTheDocument();
    const reasonTexts = [...container.querySelectorAll('.reason-text')].map((e) => e.textContent ?? '');
    expect(reasonTexts.every((t) => t.includes('23 दिसंबर की तुलना में'))).toBe(true);
    expect(container.textContent).not.toContain('आज की तुलना में');
  });

  it('tomorrow\'s reasons keep comparing with today', () => {
    const { container } = render(<Reasons forecast={fx.forecast.Jaipur()} lang="en" />);
    const reasonTexts = [...container.querySelectorAll('.reason-text')].map((e) => e.textContent ?? '');
    expect(reasonTexts.every((t) => t.includes('compared with today'))).toBe(true);
  });
});

describe('daytime city list', () => {
  it('all 10 show today\'s forecast, each with its bulletin date', () => {
    const overview = fx.overviewDaytime();
    expect(overview.showing_today).toBe(10);
    const { container } = render(<CityList overview={overview} city="Jaipur" lang="en" onChoose={() => {}} />);
    expect(screen.getByText(/^Today's forecasts, made yesterday evening\. Tomorrow's arrive after about 18:20 IST\./)).toBeInTheDocument();
    const rows = [...container.querySelectorAll('.city-row')];
    expect(rows).toHaveLength(10);
    for (const row of rows) expect(row.querySelector('.city-today')?.textContent).toMatch(/^bulletin 23 Dec: \d+$/);
    expect(container.querySelector('.city-day')).toBeNull(); // the whole list is about today: no per-row label
    expect(container.textContent).not.toMatch(/\btoday \d/);
  });

  it('one city without tomorrow\'s forecast at 18:25: it comes last and is labelled today\'s forecast', () => {
    // Labels only: a copy of the real daytime answer where 9 cities are marked as showing tomorrow (the API
    // decides this from the database; tested in tests/test_api.py). No number is changed.
    const overview: OverviewResponse = fx.overviewDaytime();
    for (const item of overview.cities) if (item.city !== 'Lucknow') item.showing = 'tomorrow';
    Object.assign(overview, { showing_tomorrow: 9, showing_today: 1 });
    const { container } = render(<CityList overview={overview} city="Jaipur" lang="en" onChoose={() => {}} />);
    const rows = [...container.querySelectorAll('.city-row')];
    const last = rows[rows.length - 1]!;
    expect(last).toHaveTextContent('Lucknow');
    expect(within(last as HTMLElement).getByText("today's forecast")).toHaveClass('city-day');
    expect(last.querySelector('.city-today')).toHaveTextContent(/^bulletin 23 Dec: \d+$/);
    expect(container.querySelectorAll('.city-day')).toHaveLength(1);
    expect(screen.getByText(/^Worst first\./)).toBeInTheDocument(); // the list is about tomorrow
  });

  it('a missed day lists no numbers at all (real answer at 10:00 IST on 25 December)', () => {
    const { container } = render(<CityList overview={fx.overviewStale()} city="Jaipur" lang="en" onChoose={() => {}} />);
    expect(container.querySelector('.city-aqi')).toBeNull();
    expect(container.querySelectorAll('.city-missing')).toHaveLength(10);
  });
});

// ---------------- the whole page ----------------
type Answers = { forecast: () => unknown; overview: () => unknown };

function serve(answers: Answers) {
  vi.stubGlobal('fetch', vi.fn(async (input: string) => {
    const url = new URL(input, 'http://localhost');
    const routes: Record<string, () => unknown> = {
      '/api/v1/cities': fx.cities, '/api/v1/forecast': answers.forecast, '/api/v1/overview': answers.overview,
      '/api/v1/history': fx.historyJaipur, '/api/v1/performance': fx.performance, '/api/v1/health': fx.health,
    };
    const body = routes[url.pathname]?.();
    return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
  }));
}

beforeEach(() => {
  forgetApiAnswers();
  window.history.replaceState(null, '', '/');
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  window.matchMedia = vi.fn(() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(() => vi.unstubAllGlobals());

describe('the page in the daytime', () => {
  it('shows today\'s forecast, labelled, then tomorrow\'s as soon as it exists when the visitor comes back', async () => {
    let tomorrowExists = false;
    serve({
      forecast: () => (tomorrowExists ? fx.forecast.Jaipur() : fx.daytime.Jaipur()),
      overview: () => (tomorrowExists ? fx.overview() : fx.overviewDaytime()),
    });
    render(<App />);
    expect(await screen.findByText("Today's forecast, made yesterday evening")).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Today, Thursday, 24 December');
    expect(screen.getByRole('heading', { name: 'All 10 cities, today' })).toBeInTheDocument();
    expect(document.body.textContent).not.toContain('No forecast for tomorrow');

    // let React finish its pending effects first: the tab listener is added in an effect after the page appears
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
    tomorrowExists = true; // the 18:20 run has saved tomorrow's forecast
    // the visitor comes back to the tab (jsdom says 'prerender' unless told otherwise)
    Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true });
    document.dispatchEvent(new Event('visibilitychange'));
    await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Tomorrow, Thursday, 24 December'));
    expect(screen.queryByText("Today's forecast, made yesterday evening")).toBeNull();
    expect(await screen.findByRole('heading', { name: 'All 10 cities, tomorrow' })).toBeInTheDocument();
  });

  it('a missed day: no number anywhere, a short hero, and no old forecast', async () => {
    serve({ forecast: fx.staleJaipur, overview: fx.overviewStale });
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'No forecast for tomorrow' })).toBeInTheDocument();
    expect(document.querySelector('.hero')).toHaveClass('hero-compact');
    await waitFor(() => expect(document.querySelectorAll('.city-missing')).toHaveLength(10));
    expect(document.querySelector('.hero-number')).toBeNull();
    expect(document.querySelector('.city-aqi')).toBeNull();
  });
});
