// Talking to the KalKiHawa API. The page only READS from it; every number shown comes from these responses.
// In development Vite forwards /api to the local API (vite.config.ts). In production VITE_API_BASE can point
// elsewhere; by default the API is expected on the same site under /api/v1.
import { useCallback, useEffect, useState } from 'react';

export const API_BASE: string = import.meta.env.VITE_API_BASE ?? '/api/v1';
const TIMEOUT_MS = 15_000;

// The free API host (Render) puts the server to sleep after 15 minutes without visitors, and it takes
// about a minute to start again. So while the API may be asleep, "no answer" first means "waking up":
// we keep trying for up to WAKE_LIMIT_MS before showing an error. Once the API has answered, a later
// failure within ASLEEP_AFTER_MS is a real outage and is shown at once.
export const WAKE_LIMIT_MS = 90_000;
export const WAKE_RETRY_MS = 5_000;
const ASLEEP_AFTER_MS = 14 * 60_000;
let lastAnswerAt: number | null = null; // when the API itself last answered (any HTTP answer, even a 404)

function apiMayBeAsleep(now: number): boolean {
  return lastAnswerAt === null || now - lastAnswerAt > ASLEEP_AFTER_MS;
}
/** For tests: forget that the API ever answered, as on a fresh page load. */
export function forgetApiAnswers(): void {
  lastAnswerAt = null;
}

/** Why a request failed, in words the page can explain. */
export type ApiErrorKind =
  | 'unreachable' // no answer at all (network down, server off, timeout, or a proxy saying the server is gone)
  | 'database' // the API answered 503: its database is down
  | 'not_found' // 404: e.g. an unknown city
  | 'too_many' // 429: rate limit
  | 'bad_request' // 422: a value the API refused
  | 'server'; // any other error

export class ApiError extends Error {
  kind: ApiErrorKind;
  status: number | null;
  constructor(kind: ApiErrorKind, status: number | null) {
    super(`API error: ${kind}${status ? ` (${status})` : ''}`);
    this.kind = kind;
    this.status = status;
  }
}

export function kindForStatus(status: number): ApiErrorKind {
  if (status === 404) return 'not_found';
  if (status === 422) return 'bad_request';
  if (status === 429) return 'too_many';
  if (status === 503) return 'database';
  if (status === 502 || status === 504) return 'unreachable'; // a proxy in front could not reach the API
  if (status === 500) return 'unreachable'; // the dev proxy answers 500 when the API is not running
  return 'server';
}

export async function getJson<T>(path: string, signal?: AbortSignal, timeoutMs = TIMEOUT_MS): Promise<T> {
  const timeout = AbortSignal.timeout(timeoutMs);
  const combined = signal ? AbortSignal.any([signal, timeout]) : timeout;
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { signal: combined, headers: { Accept: 'application/json' } });
  } catch (error) {
    if (signal?.aborted) throw error; // the page cancelled it (e.g. another city was chosen): not an error to show
    throw new ApiError('unreachable', null);
  }
  if (kindForStatus(response.status) !== 'unreachable') lastAnswerAt = Date.now(); // the API itself answered
  if (!response.ok) throw new ApiError(kindForStatus(response.status), response.status);
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError('server', response.status);
  }
}

export type Loadable<T> =
  | { state: 'loading'; waking?: boolean } // waking: no answer yet, the server is probably starting up
  | { state: 'error'; error: ApiError }
  | { state: 'ok'; data: T };

/** Load one API path. A new path cancels the old request. `retry` loads it again.
 *  If the API may be asleep and does not answer, it tries again every WAKE_RETRY_MS for up to WAKE_LIMIT_MS
 *  (state "loading" with waking: true), and only then reports the error. */
export function useApi<T>(path: string | null): Loadable<T> & { retry: () => void } {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ key: string; value: Loadable<T> } | null>(null);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const key = `${attempt}:${path}`; // a new path or a retry is a new request

  useEffect(() => {
    if (path === null) return;
    const controller = new AbortController();
    const started = Date.now();
    const mayBeAsleep = apiMayBeAsleep(started);
    let timer: ReturnType<typeof setTimeout> | undefined;
    const attemptOnce = () => {
      const left = WAKE_LIMIT_MS - (Date.now() - started);
      const timeout = mayBeAsleep ? Math.max(1, Math.min(TIMEOUT_MS, left)) : TIMEOUT_MS; // never past the limit
      getJson<T>(path, controller.signal, timeout).then(
        (data) => setResult({ key, value: { state: 'ok', data } }),
        (error: unknown) => {
          if (controller.signal.aborted) return;
          const apiError = error instanceof ApiError ? error : new ApiError('server', null);
          const waitedAfterNextTry = Date.now() - started + WAKE_RETRY_MS;
          if (mayBeAsleep && apiError.kind === 'unreachable' && waitedAfterNextTry < WAKE_LIMIT_MS) {
            setResult({ key, value: { state: 'loading', waking: true } });
            timer = setTimeout(attemptOnce, WAKE_RETRY_MS);
            return;
          }
          setResult({ key, value: { state: 'error', error: apiError } });
        },
      );
    };
    attemptOnce();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [path, key]);

  // a result only counts for the request that made it: while a new city or a retry loads, show "loading",
  // never the old city's data
  const value: Loadable<T> = result?.key === key ? result.value : { state: 'loading' };
  return { ...value, retry };
}

/** POST a JSON body (only the assistant uses this). Errors are reported like getJson's; no waking retries,
 *  because the page only asks after the API has already answered. */
export async function postJson<T>(path: string, body: unknown, signal?: AbortSignal, timeoutMs = 45_000): Promise<T> {
  const timeout = AbortSignal.timeout(timeoutMs);
  const combined = signal ? AbortSignal.any([signal, timeout]) : timeout;
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: 'POST', signal: combined, body: JSON.stringify(body),
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError('unreachable', null);
  }
  if (!response.ok) throw new ApiError(kindForStatus(response.status), response.status);
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError('server', response.status);
  }
}
