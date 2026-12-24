// Tests of the sections below the hero, using real saved API responses (see src/test/fixtures.ts).
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { fx } from '../test/fixtures';
// the committed report of the locked 2026 test, as text (read only; final_test.py is never run)
import report from '../../../reports/phase3b_test_results.md?raw';
import { AqiScale } from './AqiScale';
import { CityList } from './CityList';
import { History } from './History';
import { Performance } from './Performance';
import { Reasons } from './Reasons';

describe("Reasons: the model's reasons", () => {
  it("keeps today's level in its own list, then the top 3, and the lines add up to the prediction", () => {
    const f = fx.forecast.Jaipur();
    const e = f.explanation!;
    const { container } = render(<Reasons forecast={f} lang="en" />);
    const todayList = container.querySelector('ul.reasons')!;
    const topList = container.querySelector('ol.reasons')!;
    expect(within(todayList as HTMLElement).getAllByRole('listitem')).toHaveLength(1);
    expect(todayList).toHaveTextContent("Today's AQI level");
    expect(topList).not.toHaveTextContent("Today's AQI level");
    expect(within(topList as HTMLElement).getAllByRole('listitem')).toHaveLength(e.top_reasons.length);
    expect(e.top_reasons.length).toBeLessThanOrEqual(3);
    // words: "pushes AQI down by 23.6 compared with today"
    expect(todayList).toHaveTextContent(`pushes AQI ${e.todays_level.direction} by ${e.todays_level.size.toFixed(1)} compared with today`);
    // the sum shown really adds up: today + change = predicted
    expect(f.aqi_today! + e.predicted_change).toBeCloseTo(f.predicted_aqi!, 0);
    expect(screen.getByText(new RegExp(`today's ${f.aqi_today}, .* gives the ${Math.round(f.predicted_aqi!)} predicted`))).toBeInTheDocument();
    // never calls them causes (only "not proven causes")
    expect(container.textContent!.replace("not proven causes", '')).not.toMatch(/cause/i);
  });

  it('in Hindi', () => {
    render(<Reasons forecast={fx.forecast.Delhi()} lang="hi" />);
    expect(screen.getByText('आज का स्तर, अलग से')).toBeInTheDocument();
    expect(screen.getAllByText(/आज की तुलना में/).length).toBeGreaterThanOrEqual(2);
  });

  it('without a forecast, says there is nothing to show', () => {
    render(<Reasons forecast={fx.staleJaipur()} lang="en" />);
    expect(screen.getByText('There are no reasons to show without a forecast for tomorrow.')).toBeInTheDocument();
  });
});

describe('CityList', () => {
  it('lists the cities worst first and marks the chosen one', () => {
    const { container } = render(<CityList overview={fx.overview()} city="Jaipur" lang="en" onChoose={() => {}} />);
    const aqis = [...container.querySelectorAll('.city-aqi')].map((n) => Number(n.textContent));
    expect(aqis).toHaveLength(10);
    expect(aqis).toEqual([...aqis].sort((a, b) => b - a));
    expect(screen.getByRole('link', { current: true })).toHaveTextContent('Jaipur (shown above)');
  });

  it('a city without a forecast goes last and says so', () => {
    const o = fx.overview();
    const delhi = o.cities.find((c) => c.city === 'Delhi')!;
    Object.assign(delhi, { available: false, predicted_aqi: null, category: null, warning_level: null, aqi_today: null }); // test-only change
    render(<CityList overview={o} city="Jaipur" lang="en" onChoose={() => {}} />);
    const rows = screen.getAllByRole('link');
    expect(rows.at(-1)).toHaveTextContent('Delhi');
    expect(rows.at(-1)).toHaveTextContent('No forecast for tomorrow');
  });

  it('clicking a city chooses it; each row is also a real link', async () => {
    const onChoose = vi.fn();
    render(<CityList overview={fx.overview()} city="Jaipur" lang="hi" onChoose={onChoose} />);
    const delhi = screen.getByRole('link', { name: /दिल्ली/ });
    expect(delhi).toHaveAttribute('href', '?city=Delhi&lang=hi');
    await userEvent.click(delhi);
    expect(onChoose).toHaveBeenCalledWith('Delhi');
  });
});

describe('History: live and 2026 test kept apart', () => {
  it('shows the live record and the test record under separate headings', () => {
    const h = fx.historyJaipur();
    expect(h.live.every((r) => r.source === 'live')).toBe(true);
    expect(h.test_2026.every((r) => r.source === 'test_2026')).toBe(true);
    const { container } = render(<History history={h} lang="en" theme="light" days={30} onDays={() => {}} />);
    const live = container.querySelector('.record-live') as HTMLElement;
    const test = container.querySelector('.record-test') as HTMLElement;
    expect(within(live).getByRole('heading', { name: 'Live record' })).toBeInTheDocument();
    expect(within(test).getByRole('heading', { name: '2026 test, not live' })).toBeInTheDocument();
    // 1 live forecast, actual not known yet: no live chart, a clear note instead
    expect(live).toHaveTextContent('Forecasts saved in this period: 1. With a known actual AQI: 0.');
    expect(live).toHaveTextContent('Waiting for the actual AQI for Thursday, 24 December.');
    expect(live.querySelector('figure')).toBeNull();
    // the test chart's table has exactly the test rows
    const table = within(test).getByRole('table');
    expect(within(table).getAllByRole('row')).toHaveLength(h.test_2026.length + 1);
  });

  it('changing the number of days calls back', async () => {
    const onDays = vi.fn();
    render(<History history={fx.historyJaipur()} lang="en" theme="dark" days={90} onDays={onDays} />);
    await userEvent.click(screen.getByRole('radio', { name: '30 days' }));
    expect(onDays).toHaveBeenCalledWith(30);
  });
});

describe('Performance', () => {
  it('shows the locked 2026 test numbers and the real weaknesses', () => {
    const p = fx.performance();
    const t = p.test_2026 as { mae: { avg_city_model: number; avg_city_persistence: number; per_city: Record<string, { model: number; persistence: number }> } };
    render(<Performance performance={p} lang="en" />);
    expect(screen.getByText(new RegExp(`off by ${t.mae.avg_city_model.toFixed(2)} AQI points.*${t.mae.avg_city_persistence.toFixed(2)}`))).toBeInTheDocument();
    const losers = Object.entries(t.mae.per_city).filter(([, m]) => m.model > m.persistence).map(([c]) => c);
    expect(losers.length).toBeGreaterThan(0); // the real 2026 test has at least one (Hyderabad)
    for (const city of losers) {
      expect(screen.getByRole('rowheader', { name: new RegExp(`${city}.*model is worse here`) })).toBeInTheDocument();
      expect(screen.getByText(new RegExp(`^${city}: the model's average error`))).toBeInTheDocument();
    }
  });

  it('hides live accuracy until there are enough days', () => {
    const p = fx.performance();
    render(<Performance performance={p} lang="en" />);
    expect(screen.getByText(/Live accuracy is shown once there are at least 30\./)).toBeInTheDocument();
  });

  it('a broken test block shows an error, not numbers', () => {
    const p = fx.performance();
    (p as { test_2026: unknown }).test_2026 = { rows: 'x' };
    render(<Performance performance={p} lang="en" />);
    expect(screen.getByText('This part could not be loaded.')).toBeInTheDocument();
  });
});

describe('AqiScale', () => {
  it('names the band in words and puts the marker at the right place', () => {
    const { container } = render(<AqiScale aqi={250} lang="en" />);
    expect(screen.getByRole('img')).toHaveAccessibleName('AQI scale from 0 to 500. 250 is in the Poor band, 201 to 300.');
    expect((container.querySelector('.scale-marker') as HTMLElement).style.left).toBe('50%');
    expect(container.querySelector('.scale-band-current')).not.toBeNull();
  });
});

describe('Footer', () => {
  it('credits each source with a link inside the sentence, in both languages', async () => {
    const { Footer } = await import('./Footer');
    const health = { state: 'ok' as const, data: fx.health() };
    const { container, unmount } = render(<Footer health={health} lang="en" />);
    const items = container.querySelectorAll('.credits li');
    expect(items[0]).toHaveTextContent('AQI: daily bulletins from CPCB, compiled by UrbanEmissions.info (GODL-India).');
    expect(items[1]).toHaveTextContent('Weather data by Open-Meteo.com (CC BY 4.0).');
    expect(screen.getByRole('link', { name: 'CPCB' })).toHaveAttribute('href', 'https://cpcb.gov.in/aqi_bulletin.php');
    expect(screen.getByRole('link', { name: 'Open-Meteo.com' })).toHaveAttribute('href', 'https://open-meteo.com/');
    expect(container).toHaveTextContent('Forecasts last updated: Wednesday, 23 December, 19:54 IST.');
    expect(container).toHaveTextContent('Not an official forecast and not medical advice.');
    unmount();
    render(<Footer health={health} lang="hi" />);
    expect(screen.getByRole('link', { name: 'UrbanEmissions.info' }).parentElement).toHaveTextContent('AQI: CPCB के रोज़ाना बुलेटिन, UrbanEmissions.info द्वारा संकलित (GODL-India)।');
  });
});

describe('Performance numbers match the committed 2026 report', () => {
  it('every test number shown appears in reports/phase3b_test_results.md exactly as printed there', () => {
    const { container } = render(<Performance performance={fx.performance()} lang="en" />);
    // per-city table: city, model, tomorrow = today  ->  "| City | 355 | model / persistence /"
    const rows = [...container.querySelectorAll('table')[0]!.querySelectorAll('tbody tr')];
    expect(rows).toHaveLength(10);
    for (const row of rows) {
      const city = row.querySelector('th')!.firstChild!.textContent!;
      const [model, persistence] = [...row.querySelectorAll('td')].map((td) => td.textContent);
      expect(report, city).toContain(`| ${city} | 355 | ${model} / ${persistence} /`);
    }
    // the two cells that double rounding used to get wrong
    expect(screen.getByRole('rowheader', { name: /Hyderabad/ }).parentElement).toHaveTextContent('5.4');
    expect(screen.getByRole('rowheader', { name: /Bengaluru/ }).parentElement!.querySelectorAll('td')[1]).toHaveTextContent('9.9');
    // headline numbers, 2 decimals as in the report
    expect(report).toContain('**13.16 / 15.72 /');
    expect(screen.getByText(/off by 13\.16 AQI points\. “Tomorrow = today” was off by 15\.72\./)).toBeInTheDocument();
    expect(report).toContain('MAE improvement over persistence: +2.55, 95% block-bootstrap interval [+2.07, +3.07]');
    expect(screen.getByText('That is 2.55 points better, with a 95% range of 2.07 to 3.07.')).toBeInTheDocument();
    expect(screen.getByText(/355 days in each of 10 cities/)).toBeInTheDocument();
    // the weakness sentence uses the same once-rounded numbers
    expect(screen.getByText(/Hyderabad: the model's average error \(5\.4\) is larger than that of “tomorrow = today” \(4\.7\)/)).toBeInTheDocument();
  });
});
