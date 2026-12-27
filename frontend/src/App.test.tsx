// The whole page, with fetch answered from real saved API responses (src/test/fixtures.ts).
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';
import { forgetApiAnswers } from './api/client';
import { fx } from './test/fixtures';

type Answer = (url: URL) => unknown;
const NOT_FOUND = Symbol('404');

function serve(answer: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (input: string) => {
    const url = new URL(input, 'http://localhost');
    const body = answer(url);
    if (body instanceof Error) throw body;
    if (body === NOT_FOUND) return new Response(JSON.stringify({ detail: 'unknown city' }), { status: 404 });
    return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
  }));
}

const realApi: Answer = (url) => {
  // like the real API, the city is matched ignoring case
  const asked = (url.searchParams.get('city') ?? '').toLowerCase();
  const city = (['Jaipur', 'Delhi', 'Hyderabad'] as const).find((c) => c.toLowerCase() === asked) ?? null;
  switch (url.pathname) {
    case '/api/v1/cities': return fx.cities();
    case '/api/v1/forecast': return city && fx.forecast[city] ? fx.forecast[city]() : new Error('no fixture');
    case '/api/v1/overview': return fx.overview();
    case '/api/v1/history': return fx.historyJaipur();
    case '/api/v1/performance': return fx.performance();
    case '/api/v1/health': return fx.health();
    default: return new Error('unknown path');
  }
};

beforeEach(() => {
  forgetApiAnswers(); // every test is a fresh page load: the API may be asleep
  window.history.replaceState(null, '', '/');
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo;
  window.matchMedia = vi.fn(() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const heroNumber = () => document.querySelector('.hero-number');

describe('App', () => {
  it('starts with Jaipur, and choosing Delhi in the list updates the hero and the URL', async () => {
    serve(realApi);
    render(<App />);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    expect(screen.getByRole('combobox')).toHaveValue('Jaipur');

    const list = document.querySelector('.cities') as HTMLElement;
    await userEvent.click(within(list).getByRole('link', { name: /Delhi/ }));
    await waitFor(() => expect(heroNumber()).toHaveTextContent('324'));
    expect(window.location.search).toBe('?city=Delhi');
    expect(screen.getByRole('combobox')).toHaveValue('Delhi');
    expect(within(list).getByRole('link', { current: true })).toHaveTextContent('Delhi');
  });

  it('switching to Hindi keeps the city and puts lang in the URL', async () => {
    serve(realApi);
    render(<App />);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    await userEvent.click(screen.getByRole('button', { name: 'हिन्दी' }));
    expect(await screen.findByText('अनुमानित AQI')).toBeInTheDocument();
    expect(window.location.search).toBe('?city=Jaipur&lang=hi');
    expect(document.documentElement.lang).toBe('hi');
  });

  // Render's free server sleeps and needs about a minute to wake. Time is simulated with fake timers.
  const forecastCalls = () => (fetch as unknown as { mock: { calls: string[][] } }).mock.calls
    .filter(([u]) => String(u).includes('/forecast')).length;

  it('slow start: says the server is waking up, keeps trying, and shows the forecast when it answers', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let up = false;
    serve((url) => (up ? realApi(url) : new TypeError('Failed to fetch')));
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'The server is waking up' })).toBeInTheDocument();
    expect(screen.getByText(/keeps trying for up to 90 seconds/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull(); // nothing to do yet: it retries itself
    expect(heroNumber()).toBeNull();

    await vi.advanceTimersByTimeAsync(40_000); // 40 s: still asleep, still waking, no error yet
    expect(screen.getByRole('heading', { name: 'The server is waking up' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: "Can't reach the KalKiHawa server" })).toBeNull();
    expect(forecastCalls()).toBeGreaterThanOrEqual(8); // tried again every 5 s

    up = true; // the server has started
    await vi.advanceTimersByTimeAsync(5_000);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    expect(screen.queryByRole('heading', { name: 'The server is waking up' })).toBeNull();
  });

  it('slow start in Hindi: the waking message is in Hindi', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    window.history.replaceState(null, '', '/?city=Jaipur&lang=hi');
    serve(() => new TypeError('Failed to fetch'));
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'सर्वर चालू हो रहा है' })).toBeInTheDocument();
    expect(screen.getByText(/90 सेकंड तक कोशिश करता रहेगा/)).toBeInTheDocument();
  });

  it('real outage: keeps trying for 90 seconds, then says the server is down; retry recovers', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let down = true;
    serve((url) => (down ? new TypeError('Failed to fetch') : realApi(url)));
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'The server is waking up' })).toBeInTheDocument();
    await vi.advanceTimersByTimeAsync(80_000);
    expect(screen.getByRole('heading', { name: 'The server is waking up' })).toBeInTheDocument(); // 80 s: not yet

    await vi.advanceTimersByTimeAsync(10_000); // 90 s: give up
    expect(await screen.findByRole('heading', { name: "Can't reach the KalKiHawa server" })).toBeInTheDocument();
    const triesUntilError = forecastCalls();
    expect(triesUntilError).toBeGreaterThanOrEqual(15);
    expect(triesUntilError).toBeLessThanOrEqual(19); // every 5 s, never past 90 s
    expect(heroNumber()).toBeNull();
    expect(document.querySelector('.city-aqi')).toBeNull();
    await vi.advanceTimersByTimeAsync(30_000);
    expect(forecastCalls()).toBe(triesUntilError); // after the error it stops trying by itself

    down = false; // recovery
    await userEvent.click(screen.getAllByRole('button', { name: 'Try again' })[0]!);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
  });

  it('once the API has answered, a later outage is shown at once, without the waking wait', async () => {
    let down = false;
    serve((url) => (down ? new TypeError('Failed to fetch') : realApi(url)));
    render(<App />);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    down = true;
    const list = document.querySelector('.cities') as HTMLElement;
    await userEvent.click(within(list).getByRole('link', { name: /Delhi/ }));
    expect(await screen.findByRole('heading', { name: "Can't reach the KalKiHawa server" })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'The server is waking up' })).toBeNull();
  });

  it('stale: the real "not yet" answer never shows a number as tomorrow\'s', async () => {
    serve((url) => (url.pathname === '/api/v1/forecast' ? fx.staleJaipur() : realApi(url)));
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'No forecast for tomorrow' })).toBeInTheDocument();
    expect(heroNumber()).toBeNull();
    expect(screen.getByText('There are no reasons to show without a current forecast.')).toBeInTheDocument();
  });

  it('a city typed in another case becomes its official name, on the page and in the URL', async () => {
    window.history.replaceState(null, '', '/?city=jaipur&lang=hi');
    serve(realApi);
    render(<App />);
    await waitFor(() => expect(window.location.search).toBe('?city=Jaipur&lang=hi'));
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    expect(screen.getByRole('combobox')).toHaveValue('Jaipur');
    expect(screen.getByRole('combobox')).toHaveDisplayValue('जयपुर');
    expect(document.title).toBe('कल की हवा: जयपुर');
    expect(document.body.textContent).not.toContain('jaipur');
  });

  it('an unknown city shows a clear message and no number', async () => {
    window.history.replaceState(null, '', '/?city=Atlantis');
    serve((url) => (url.searchParams.get('city') === 'Atlantis' ? NOT_FOUND : realApi(url)));
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'City not found' })).toBeInTheDocument();
    expect(screen.getByText('There is no forecast for “Atlantis”. Choose one of the cities in the list.')).toBeInTheDocument();
    expect(heroNumber()).toBeNull();
  });
});

describe('App with the assistant', () => {
  const withAssistant = (status: unknown): Answer => (url) =>
    url.pathname === '/api/v1/assistant' ? status : realApi(url);

  it('shows "Ask about the forecast" only when the API says the assistant is on', async () => {
    serve(withAssistant({ enabled: true, max_question_chars: 300, visitors_today: 0, questions_today: 0, provider: 'Google Gemini', note: 'on' }));
    render(<App />);
    expect(await screen.findByRole('heading', { name: 'Ask about the forecast' })).toBeInTheDocument();
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
  });

  it('in the daytime its example questions ask about today, as the page shows today\'s forecast', async () => {
    const on = { enabled: true, max_question_chars: 300, visitors_today: 0, questions_today: 0, provider: 'Google Gemini', note: 'on' };
    serve((url) => {
      if (url.pathname === '/api/v1/assistant') return on;
      if (url.pathname === '/api/v1/forecast') return fx.daytime.Jaipur();
      return realApi(url);
    });
    render(<App />);
    expect(await screen.findByRole('button', { name: 'What is the AQI forecast for Jaipur today?' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'What will the AQI be in Jaipur tomorrow?' })).not.toBeInTheDocument();
  });

  it('hides it when the assistant is off, and the rest of the page is unchanged', async () => {
    serve(withAssistant({ enabled: false, max_question_chars: 300, visitors_today: 0, questions_today: 0, provider: null, note: 'off' }));
    render(<App />);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    await screen.findByRole('heading', { name: 'How good is it?' });
    expect(screen.queryByRole('heading', { name: 'Ask about the forecast' })).not.toBeInTheDocument();
  });

  it('hides it when the assistant request fails, and the rest of the page still works', async () => {
    serve((url) => (url.pathname === '/api/v1/assistant' ? NOT_FOUND : realApi(url)));
    render(<App />);
    await waitFor(() => expect(heroNumber()).toHaveTextContent('150'));
    await screen.findByRole('heading', { name: 'How good is it?' });
    expect(screen.queryByRole('heading', { name: 'Ask about the forecast' })).not.toBeInTheDocument();
    expect(screen.queryByText(/could not be loaded/)).not.toBeInTheDocument();
  });
});
