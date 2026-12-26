import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { fx, withPrediction } from '../test/fixtures';
import { ForecastHero, HeroMessage } from './Hero';

const controls = <span>controls</span>;
const SAFE_WORDS = /\bsafe\b|सुरक्षित/i;

describe('ForecastHero with real saved forecasts', () => {
  it('Delhi (324, Very Poor, Alert above 200) in English', () => {
    const { container } = render(<ForecastHero forecast={fx.forecast.Delhi()} lang="en" theme="light" controls={controls} />);
    expect(container.querySelector('.hero-number')).toHaveTextContent('324');
    expect(container.querySelector('.hero-number-label')).toHaveTextContent('Predicted AQI');
    // the label comes before the number in the page
    const label = container.querySelector('.hero-number-label')!;
    expect(label.compareDocumentPosition(container.querySelector('.hero-number')!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Tomorrow, Thursday, 24 December');
    expect(screen.getByText('Very Poor')).toBeInTheDocument();
    expect(screen.getByText('Alert')).toBeInTheDocument();
    expect(screen.getByText('Poor or worse air is predicted: above 200.')).toBeInTheDocument();
    expect(screen.getByText("Today's AQI: 340. Tomorrow is predicted 16 lower.")).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /AQI scale from 0 to 500\. 324 is in the Very Poor band, 301 to 400\./ })).toBeInTheDocument();
  });

  it('Delhi in Hindi', () => {
    render(<ForecastHero forecast={fx.forecast.Delhi()} lang="hi" theme="dark" controls={controls} />);
    expect(screen.getByText('अनुमानित AQI')).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('कल, गुरुवार, 24 दिसंबर');
    expect(screen.getByText('बहुत ख़राब')).toBeInTheDocument();
    expect(screen.getByText('चेतावनी')).toBeInTheDocument();
    expect(screen.getByText('आज का AQI: 340। कल 16 कम रहने का अनुमान है।')).toBeInTheDocument();
  });

  it('Hyderabad (82, no warning) never says the air is safe, in either language', () => {
    for (const lang of ['en', 'hi'] as const) {
      const { container, unmount } = render(<ForecastHero forecast={fx.forecast.Hyderabad()} lang={lang} theme="light" controls={controls} />);
      expect(container.querySelector('.hero-number')).toHaveTextContent('82');
      expect(container.querySelector('.hero-warning-none')).not.toBeNull();
      expect(container.textContent).not.toMatch(SAFE_WORDS);
      unmount();
    }
    render(<ForecastHero forecast={fx.forecast.Hyderabad()} lang="en" theme="light" controls={controls} />);
    expect(screen.getByText('No warning')).toBeInTheDocument();
    expect(screen.getByText('Predicted at 100 or below. This is a forecast, and it can be wrong.')).toBeInTheDocument();
  });

  it('Jaipur (150) shows Caution', () => {
    render(<ForecastHero forecast={fx.forecast.Jaipur()} lang="en" theme="light" controls={controls} />);
    expect(screen.getByText('Caution')).toBeInTheDocument();
    expect(screen.getByText('Predicted above 100, in the Moderate band (101 to 200).')).toBeInTheDocument();
  });

  it('an Alert from 191 to 200 explains why it starts early (copy of a real forecast with AQI set to 195)', () => {
    render(<ForecastHero forecast={withPrediction(fx.forecast.Jaipur(), 195, 'Moderate', 'Alert')} lang="en" theme="light" controls={controls} />);
    expect(screen.getByText('Alert')).toBeInTheDocument();
    expect(screen.getByText(/The Alert starts early because the model often predicts high days too low\./)).toBeInTheDocument();
    expect(screen.queryByText(/Poor or worse air is predicted/)).toBeNull();
  });

  it('a forecast saved after 21:00 says it is not counted as live', () => {
    const late = fx.forecast.Jaipur();
    late.is_live = false;
    render(<ForecastHero forecast={late} lang="en" theme="light" controls={controls} />);
    expect(screen.getByText(/saved after 21:00 IST/)).toBeInTheDocument();
  });
});

describe('HeroMessage: no number is ever shown', () => {
  it('missed day: the real answer (25 Dec, nothing for today or tomorrow) shows no number and no old forecast', () => {
    const { container } = render(<HeroMessage message={{ kind: 'stale', forecast: fx.staleJaipur() }} lang="en" theme="light" controls={controls} />);
    expect(screen.getByRole('heading', { name: 'No forecast for tomorrow' })).toBeInTheDocument();
    expect(screen.getByText(/no forecast for tomorrow \(Saturday, 26 December\) yet\. It is made after about 18:20 IST/)).toBeInTheDocument();
    expect(screen.getByText('There is no forecast for today either.')).toBeInTheDocument();
    expect(screen.getByText('The latest saved forecast is for Thursday, 24 December. It is not shown here, because it is older than today.')).toBeInTheDocument();
    expect(container.querySelector('.hero')).toHaveClass('hero-compact'); // a short sky: there is no number to show
    expect(container.querySelector('.hero-number')).toBeNull();
    expect(container.querySelector('.scale')).toBeNull();
  });

  it('stale in Hindi', () => {
    render(<HeroMessage message={{ kind: 'stale', forecast: fx.staleJaipur() }} lang="hi" theme="dark" controls={controls} />);
    expect(screen.getByRole('heading', { name: 'कल का अनुमान नहीं है' })).toBeInTheDocument();
    expect(screen.getByText(/शनिवार, 26 दिसंबर/)).toBeInTheDocument();
    expect(screen.getByText('आज का अनुमान भी नहीं है।')).toBeInTheDocument();
  });

  it('loading is announced', () => {
    render(<HeroMessage message={{ kind: 'loading', city: 'Jaipur' }} lang="en" theme="light" controls={controls} />);
    expect(screen.getByRole('status')).toHaveTextContent('Loading the forecast for Jaipur');
  });

  it('waking up is announced in both languages, with no number and no retry button', () => {
    for (const [lang, title, detail] of [
      ['en', 'The server is waking up', /takes about a minute to start\. This page keeps trying for up to 90 seconds\./],
      ['hi', 'सर्वर चालू हो रहा है', /लगभग एक मिनट लगता है। यह पेज 90 सेकंड तक कोशिश करता रहेगा।/],
    ] as const) {
      const { container, unmount } = render(<HeroMessage message={{ kind: 'waking', city: 'Jaipur' }} lang={lang} theme="dark" controls={controls} />);
      expect(screen.getByRole('status')).toHaveTextContent(title);
      expect(screen.getByText(detail)).toBeInTheDocument();
      expect(container.querySelector('.hero-number')).toBeNull();
      expect(screen.queryByRole('button')).toBeNull();
      expect(container.textContent).not.toMatch(SAFE_WORDS);
      unmount();
    }
  });

  it('API down offers a retry that works', async () => {
    const onRetry = vi.fn();
    const { container } = render(<HeroMessage message={{ kind: 'error', error: 'unreachable', city: 'Jaipur', onRetry }} lang="en" theme="light" controls={controls} />);
    expect(screen.getByRole('heading', { name: "Can't reach the KalKiHawa server" })).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/\d{2,}/); // no AQI-like number anywhere
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it('database down and unknown city have their own messages', () => {
    const { unmount } = render(<HeroMessage message={{ kind: 'error', error: 'database', city: 'Jaipur', onRetry: () => {} }} lang="en" theme="light" controls={controls} />);
    expect(screen.getByRole('heading', { name: 'The forecast database is not answering' })).toBeInTheDocument();
    unmount();
    render(<HeroMessage message={{ kind: 'error', error: 'not_found', city: 'Atlantis', onRetry: () => {} }} lang="hi" theme="light" controls={controls} />);
    expect(screen.getByRole('heading', { name: 'शहर नहीं मिला' })).toBeInTheDocument();
    expect(screen.getByText(/“Atlantis” के लिए कोई अनुमान नहीं है/)).toBeInTheDocument();
  });
});
