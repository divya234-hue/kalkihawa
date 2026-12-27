import { useEffect, useId, useRef, useState } from 'react';
import { ApiError, type ApiErrorKind, postJson } from '../api/client';
import type { AssistantAnswer, AssistantStatus } from '../api/types';
import { type Lang, strings, tr, trName } from '../i18n/strings';

type State =
  | { kind: 'idle' }
  | { kind: 'loading'; question: string }
  | { kind: 'answer'; question: string; answer: AssistantAnswer }
  | { kind: 'error'; question: string; error: ApiErrorKind };

/** "Ask about the forecast". Shown only when the API says the assistant is on. Every answer comes from the API,
 *  and says whether the AI wrote it (checked by the API's guard) or it is the standard answer. */
/** day: the day of the forecast the page shows. In the daytime that is today's, so the examples ask about today. */
export function Assistant({ status, city, lang, day = 'tomorrow' }:
  { status: AssistantStatus; city: string; lang: Lang; day?: 'today' | 'tomorrow' }) {
  const [question, setQuestion] = useState('');
  const [state, setState] = useState<State>({ kind: 'idle' });
  const controller = useRef<AbortController | null>(null);
  const inputId = useId();
  const countId = useId();
  const max = status.max_question_chars;
  const provider = status.provider ?? '';
  useEffect(() => () => controller.current?.abort(), []); // leaving the page cancels a question still on its way

  const ask = (text: string) => {
    const q = text.trim();
    if (!q) {
      setState({ kind: 'error', question: '', error: 'bad_request' });
      return;
    }
    controller.current?.abort();
    const c = new AbortController();
    controller.current = c;
    setState({ kind: 'loading', question: q });
    postJson<AssistantAnswer>('/assistant', { question: q }, c.signal).then(
      (answer) => setState({ kind: 'answer', question: q, answer }),
      (error: unknown) => {
        if (c.signal.aborted) return;
        setState({ kind: 'error', question: q, error: error instanceof ApiError ? error.kind : 'server' });
      },
    );
  };

  const loading = state.kind === 'loading';
  return (
    <div className="ask">
      <p>{tr(strings.askIntro, lang)(provider)}</p>
      <form className="ask-form" onSubmit={(e) => { e.preventDefault(); ask(question); }}>
        <label htmlFor={inputId} className="ask-label">{tr(strings.askLabel, lang)}</label>
        <div className="ask-row">
          <input id={inputId} className="ask-input" type="text" value={question} maxLength={max} autoComplete="off"
            aria-describedby={countId} onChange={(e) => setQuestion(e.target.value)} />
          <button type="submit" className="ask-button" disabled={loading}>{tr(strings.askButton, lang)}</button>
        </div>
        <p id={countId} className="ask-count muted">{tr(strings.askCount, lang)(question.length, max)}</p>
      </form>
      <p className="ask-examples-label">{tr(strings.askExamplesLabel, lang)}</p>
      <ul className="ask-examples">
        {tr(day === 'today' ? strings.askExamplesToday : strings.askExamples, lang)(trName(strings.city, city, lang)).map((example) => (
          <li key={example}>
            <button type="button" className="text-button" disabled={loading}
              onClick={() => { setQuestion(example); ask(example); }}>{example}</button>
          </li>
        ))}
      </ul>
      <div className="ask-result" aria-live="polite">
        {state.kind === 'loading' && <p className="muted" role="status">{tr(strings.askLoading, lang)}</p>}
        {state.kind === 'error' && <p className="section-error">{errorText(state.error, lang)}</p>}
        {state.kind === 'answer' && <Answer state={state} lang={lang} />}
      </div>
    </div>
  );
}

function Answer({ state, lang }: { state: Extract<State, { kind: 'answer' }>; lang: Lang }) {
  const a = state.answer;
  const fromAi = a.source === 'ai';
  const why = a.why === 'guard' ? strings.askWhyGuard : a.why === 'llm_failed' ? strings.askWhyFailed
    : a.why === 'limit' ? strings.askWhyLimit : null;
  return (
    <div className="ask-answer">
      <p className="ask-asked muted">{tr(strings.askQuestionWas, lang)} {state.question}</p>
      <p className={`ask-source ${fromAi ? 'ask-source-ai' : 'ask-source-standard'}`}>
        {fromAi ? tr(strings.askFromAi, lang)(a.provider ?? '') : tr(strings.askStandard, lang)}
      </p>
      {why && <p className="ask-why muted">{tr(why, lang)}</p>}
      {/* the answer's own language (Hindi, English or Hinglish) follows the question, not the page */}
      <p className="ask-text" lang={a.language === 'hi' ? 'hi' : 'en'}>{a.answer}</p>
    </div>
  );
}


function errorText(kind: ApiErrorKind, lang: Lang): string {
  if (kind === 'too_many') return tr(strings.askErrorTooMany, lang);
  if (kind === 'bad_request') return tr(strings.askErrorBad, lang);
  if (kind === 'not_found') return tr(strings.askErrorOff, lang);
  return tr(strings.askError, lang);
}
