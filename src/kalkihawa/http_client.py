"""Downloads with a TOTAL time limit and careful retries. Every download in the project goes through get().

- Retried (temporary): no connection (DNS failure, refused, reset, dropped mid-file), a timeout, HTTP 429 and 5xx.
- Not retried: other HTTP errors such as 404 (bulletin not published yet) - raised at once.
- Waits grow: 2 s, 4 s, 8 s. If the server sends Retry-After (seconds or a date), that wait is used instead.
- total_seconds limits everything together: all tries, all waits and reading the body. A server that sends
  the file very slowly is stopped when the limit is reached (DownloadTimeout).
"""
import email.utils
import time
from datetime import datetime, timezone

import requests
import urllib3

from kalkihawa.config import USER_AGENT

TEMPORARY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 4              # first try + 3 retries
BASE_WAIT = 2             # seconds; doubles each retry
CHUNK = 64 * 1024

_session = requests.Session()
_session.headers["User-Agent"] = USER_AGENT


class DownloadTimeout(RuntimeError):
    """The total time limit for one download was reached."""


def retry_after_seconds(response, now: datetime = None):
    """Seconds the server asks us to wait (Retry-After header), or None."""
    value = response.headers.get("Retry-After")
    if not value:
        return None
    if value.strip().isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    now = now or datetime.now(timezone.utc)
    return max(0.0, (when - now).total_seconds())


def _read_some(raw) -> bytes:
    """Whatever has arrived (up to CHUNK bytes), without waiting for a full chunk.
    Each read waits at most the read timeout, so the time limit is checked often even for a slow trickle."""
    if hasattr(raw, "read1"):
        try:
            return raw.read1(CHUNK, decode_content=True)  # urllib3: also unpacks gzip
        except TypeError:
            return raw.read1(CHUNK)
    return raw.read(CHUNK)


def _read_body(response, deadline: float, clock) -> bytes:
    """Read the body piece by piece, stopping if the total time limit passes."""
    chunks = []
    while True:
        chunk = _read_some(response.raw)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)
        if clock() > deadline:
            response.close()
            raise DownloadTimeout(f"body still arriving when the time limit was reached ({sum(map(len, chunks))} bytes read)")


def get(url: str, params: dict = None, timeout: float = 30, total_seconds: float = 120,
        session=None, sleep=time.sleep, clock=time.monotonic) -> requests.Response:
    """GET with retries for temporary problems and one total time limit. Raises when it gives up.
    `session`, `sleep` and `clock` can be replaced in tests."""
    session = session or _session
    deadline = clock() + total_seconds
    for attempt in range(1, ATTEMPTS + 1):
        remaining = deadline - clock()
        if remaining <= 0:
            raise DownloadTimeout(f"no time left for try {attempt} ({total_seconds:.0f} s limit) for {url}")
        wait = BASE_WAIT * 2 ** (attempt - 1)
        try:
            response = session.get(url, params=params, stream=True,
                                   timeout=(min(10, remaining), min(timeout, remaining)))
            if response.status_code in TEMPORARY_STATUS:
                asked = retry_after_seconds(response)
                wait = asked if asked is not None else wait
                problem = requests.HTTPError(f"HTTP {response.status_code} {response.reason} from {url}"
                                             + (f" (Retry-After {asked:.0f} s)" if asked is not None else ""),
                                             response=response)
                response.close()
            else:
                response.raise_for_status()  # 404 and other permanent errors: no retry
                response._content = _read_body(response, deadline, clock)
                return response
        except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError,
                urllib3.exceptions.HTTPError) as error:  # urllib3: read timeout / dropped while reading the body
            problem = error
        if attempt == ATTEMPTS:
            raise problem
        if clock() + wait >= deadline:
            raise DownloadTimeout(f"gave up after try {attempt}: waiting {wait:.0f} s would pass the "
                                  f"{total_seconds:.0f} s limit. Last problem: {problem}") from problem
        sleep(wait)
