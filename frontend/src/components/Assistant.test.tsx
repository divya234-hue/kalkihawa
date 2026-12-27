// "Ask about the forecast": every state, both languages, keyboard use, and that the page hides it when the API
// says it is off or the request fails. The answers below have the shape the API returns (tests/test_assistant_api.py);
// their numbers are copied from the real saved Jaipur forecast (fixtures/forecast-jaipur.json: 150).
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { AssistantAnswer, AssistantStatus } from '../api/types';
import { Assistant } from './Assistant';

const ON: AssistantStatus = { enabled: true, max_question_chars: 300, visitors_today: 0, questions_today: 0, provider: 'Google Gemini', note: 'on' };
const AI: AssistantAnswer = { answer: 'Tomorrow in Jaipur the predicted AQI is 150.', source: 'ai', why: 'ai', language: 'en', provider: 'Google Gemini' };
const GUARD: AssistantAnswer = { answer: 'Jaipur, tomorrow (2026-12-24): predicted AQI 150, Moderate.', source: 'standard', why: 'guard', language: 'en', provider: null };

function answerWith(status: number, body: unknown, seen: unknown[] = []) {
  vi.stubGlobal('fetch', vi.fn(async (_url: string, init: RequestInit) => {
    seen.push(JSON.parse(String(init.body)));
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
  }));
  return seen;
}

afterEach(() => vi.unstubAllGlobals());

describe('Assistant', () => {
  it('says who writes the answers, warns about personal data and medical advice', () => {
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    expect(screen.getByText(/written by Google Gemini, an AI service/)).toBeInTheDocument();
    expect(screen.getByText(/do not type personal information/)).toBeInTheDocument();
    expect(screen.getByText(/This is not medical advice/)).toBeInTheDocument();
  });

  it('asks with the keyboard: type, press Enter, then shows the AI answer marked as AI', async () => {
    const seen = answerWith(200, AI);
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.type(screen.getByLabelText('Your question'), 'Jaipur AQI tomorrow?{Enter}');
    expect(await screen.findByText('Tomorrow in Jaipur the predicted AQI is 150.')).toBeInTheDocument();
    expect(screen.getByText('Answer from the AI (Google Gemini), checked by code')).toBeInTheDocument();
    expect(seen).toEqual([{ question: 'Jaipur AQI tomorrow?' }]);
  });

  it('shows a loading state while waiting, and disables asking twice', async () => {
    let finish: (r: Response) => void = () => {};
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>((resolve) => { finish = resolve; })));
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.click(screen.getByRole('button', { name: 'What will the AQI be in Jaipur tomorrow?' }));
    expect(screen.getByRole('status')).toHaveTextContent('Getting an answer');
    expect(screen.getByRole('button', { name: 'Ask' })).toBeDisabled();
    finish(new Response(JSON.stringify(AI), { status: 200 }));
    expect(await screen.findByText(AI.answer)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ask' })).toBeEnabled();
  });

  it('marks a standard answer and says why the AI reply was not shown', async () => {
    answerWith(200, GUARD);
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.type(screen.getByLabelText('Your question'), 'Jaipur?{Enter}');
    expect(await screen.findByText('Standard answer, built from the forecast data')).toBeInTheDocument();
    expect(screen.getByText(/did not pass the checks/)).toBeInTheDocument();
    expect(screen.queryByText(/Answer from the AI/)).not.toBeInTheDocument();
  });

  it.each([
    [{ ...GUARD, why: 'limit' }, /question limit has been reached/],
    [{ ...GUARD, why: 'llm_failed' }, /could not answer just now/],
  ])('explains a standard answer because of %#', async (body, text) => {
    answerWith(200, body);
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.type(screen.getByLabelText('Your question'), 'Jaipur?{Enter}');
    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it.each([
    [429, /Too many questions/], [404, /just been switched off/], [503, /No answer could be loaded/],
  ])('shows a plain error for HTTP %i', async (status, text) => {
    answerWith(status, { detail: 'x' });
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.type(screen.getByLabelText('Your question'), 'Jaipur?{Enter}');
    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it('shows a plain error when the API cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('network'); }));
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.type(screen.getByLabelText('Your question'), 'Jaipur?{Enter}');
    expect(await screen.findByText(/No answer could be loaded/)).toBeInTheDocument();
  });

  it('does not send an empty question', async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    render(<Assistant status={ON} city="Jaipur" lang="en" />);
    await userEvent.type(screen.getByLabelText('Your question'), '   {Enter}');
    expect(screen.getByText('Please type a question first.')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('limits the question to the length the API allows', async () => {
    render(<Assistant status={{ ...ON, max_question_chars: 12 }} city="Jaipur" lang="en" />);
    const input = screen.getByLabelText('Your question');
    expect(input).toHaveAttribute('maxLength', '12');
    await userEvent.type(input, 'abc');
    expect(screen.getByText('3 of 12 characters')).toBeInTheDocument();
  });

  it('works in Hindi, with Hindi examples for the chosen city', async () => {
    const seen = answerWith(200, { ...AI, answer: 'कल जयपुर का अनुमानित AQI 150 है।', language: 'hi' });
    render(<Assistant status={ON} city="Jaipur" lang="hi" />);
    expect(screen.getByText(/Google Gemini नाम की AI सेवा/)).toBeInTheDocument();
    expect(screen.getByText(/यह डॉक्टरी सलाह नहीं है/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'कल जयपुर में AQI कितना रहेगा?' }));
    const answer = await screen.findByText('कल जयपुर का अनुमानित AQI 150 है।');
    expect(answer).toHaveAttribute('lang', 'hi');
    expect(screen.getByText('AI (Google Gemini) का जवाब, कोड से जाँचा हुआ')).toBeInTheDocument();
    await waitFor(() => expect(seen).toEqual([{ question: 'कल जयपुर में AQI कितना रहेगा?' }]));
  });

  it('in the daytime the examples ask about today, never tomorrow, in both languages', () => {
    const { unmount } = render(<Assistant status={ON} city="Delhi" lang="en" day="today" />);
    const en = screen.getAllByRole('button').map((b) => b.textContent ?? '').filter((t) => t.includes('Delhi'));
    expect(en).toEqual(['What is the AQI forecast for Delhi today?', "Why is Delhi's forecast for today like this?",
      'Can children play outside in Delhi today?']);
    expect(en.join(' ')).not.toMatch(/tomorrow/i);
    unmount();
    render(<Assistant status={ON} city="Delhi" lang="hi" day="today" />);
    const hi = screen.getAllByRole('button').map((b) => b.textContent ?? '').filter((t) => t.includes('दिल्ली'));
    expect(hi).toHaveLength(3);
    expect(hi.every((t) => t.includes('आज') && !t.includes('कल'))).toBe(true);
  });

  it('in the evening the examples ask about tomorrow', () => {
    render(<Assistant status={ON} city="Delhi" lang="en" day="tomorrow" />);
    expect(screen.getByRole('button', { name: 'What will the AQI be in Delhi tomorrow?' })).toBeTruthy();
  });

  it('never writes "safe" itself, in either language', () => {
    for (const lang of ['en', 'hi'] as const) {
      const { container, unmount } = render(<Assistant status={ON} city="Jaipur" lang={lang} />);
      expect(container.textContent).not.toMatch(/\bsafe\b|सुरक्षित/i);
      unmount();
    }
  });
});
