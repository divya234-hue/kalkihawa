"""Slow, refused and failing downloads, time limits, and runs that overlap or stop half-way.

Nothing here uses the real websites:
- fake responses with a fake clock (exact waits, no real waiting)
- a tiny HTTP server on this computer (127.0.0.1) that is slow or answers 503, and a closed port
- the daily job with fake sources and the local Docker database
"""
import io
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
import requests
from requests.structures import CaseInsensitiveDict

from kalkihawa import http_client, weather_data
from kalkihawa.http_client import DownloadTimeout, retry_after_seconds
from kalkihawa.live_db import RUN_LOCK_KEY, PostgresStore, connect

from test_live_job import CITIES, CUTOFF, D, FakeSources, at, count, db, job, models, needs_db  # noqa: F401


# ---------------- fakes for http_client.get ----------------
class FakeClock:
    def __init__(self):
        self.now, self.sleeps = 0.0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class SlowBody(io.RawIOBase):
    """A body that 'takes' `seconds_per_chunk` of fake time for every chunk read."""

    def __init__(self, clock, chunks, seconds_per_chunk):
        self.clock, self.left, self.seconds = clock, chunks, seconds_per_chunk

    def readable(self):
        return True

    def readinto(self, buffer):
        if self.left == 0:
            return 0
        self.left -= 1
        self.clock.now += self.seconds
        buffer[:1024] = b"x" * 1024
        return 1024


def response(status, body=b"ok", headers=None, raw=None):
    r = requests.Response()
    r.status_code, r.reason, r.url = status, {200: "OK", 404: "Not Found", 429: "Too Many Requests",
                                              503: "Service Unavailable"}.get(status, ""), "https://example.org/x"
    r.headers = CaseInsensitiveDict(headers or {})
    r.raw = raw or io.BytesIO(body)
    return r


class FakeSession:
    """Answers with the given responses (or raises the given errors) one after another."""

    def __init__(self, answers, clock=None, seconds_per_call=0):
        self.answers, self.calls, self.clock, self.seconds = list(answers), [], clock, seconds_per_call

    def get(self, url, params=None, stream=None, timeout=None):
        self.calls.append(timeout)
        if self.clock:
            self.clock.now += self.seconds
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def get(session, clock, total_seconds=120):
    return http_client.get("https://example.org/x", session=session, sleep=clock.sleep, clock=clock,
                           total_seconds=total_seconds)


def test_temporary_error_is_retried_with_growing_waits():
    clock = FakeClock()
    session = FakeSession([response(503), response(502), response(500), response(200, b"pdf")])
    assert get(session, clock).content == b"pdf"
    assert clock.sleeps == [2, 4, 8]


def test_retry_after_in_seconds_is_respected():
    clock = FakeClock()
    session = FakeSession([response(429, headers={"Retry-After": "7"}), response(200)])
    get(session, clock)
    assert clock.sleeps == [7]


def test_retry_after_as_a_date_is_respected():
    now = datetime(2026, 12, 23, 13, 0, 0, tzinfo=timezone.utc)
    later = response(503, headers={"Retry-After": format_datetime(now + timedelta(seconds=30), usegmt=True)})
    assert retry_after_seconds(later, now=now) == 30


def test_retry_after_longer_than_the_time_left_gives_up_at_once():
    clock = FakeClock()
    session = FakeSession([response(429, headers={"Retry-After": "300"}), response(200)])
    with pytest.raises(DownloadTimeout, match="waiting 300 s would pass the 120 s limit.*HTTP 429"):
        get(session, clock)
    assert clock.sleeps == [] and len(session.answers) == 1  # never waited, never asked again


def test_not_published_404_is_not_retried():
    clock = FakeClock()
    session = FakeSession([response(404), response(200)])
    with pytest.raises(requests.HTTPError, match="404"):
        get(session, clock)
    assert clock.sleeps == [] and len(session.calls) == 1


def test_refused_or_unresolvable_connection_is_retried_then_raised():
    clock = FakeClock()
    dns = requests.ConnectionError("Failed to resolve 'previous-runs-api.open-meteo.com' (getaddrinfo failed)")
    session = FakeSession([dns, dns, dns, dns])
    with pytest.raises(requests.ConnectionError, match="getaddrinfo failed"):
        get(session, clock)
    assert clock.sleeps == [2, 4, 8] and len(session.calls) == 4


def test_slow_body_is_stopped_at_the_total_limit():
    clock = FakeClock()
    slow = response(200, raw=SlowBody(clock, chunks=1000, seconds_per_chunk=1.0))  # 1000 s if left alone
    with pytest.raises(DownloadTimeout, match="body still arriving"):
        get(FakeSession([slow]), clock, total_seconds=90)
    assert clock.now <= 92  # stopped at about 90 s, not 1000 s


def test_slow_tries_share_one_total_limit():
    clock = FakeClock()
    session = FakeSession([requests.Timeout("read timed out")] * 4, clock=clock, seconds_per_call=30)
    with pytest.raises(DownloadTimeout):
        get(session, clock, total_seconds=60)
    assert clock.now <= 62 and len(session.calls) == 2  # 30 s + 2 s wait + 30 s: no third try
    assert all(read <= 60 for _, read in session.calls)  # each try's own timeout never exceeds the time left


# ---------------- real sockets on this computer ----------------
class Handler(BaseHTTPRequestHandler):
    flaky_calls = 0

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/slow":  # promises 1 MB, sends 1 KB every 0.2 s
            self.send_response(200)
            self.send_header("Content-Length", str(1_000_000))
            self.end_headers()
            try:
                for _ in range(1000):
                    self.wfile.write(b"x" * 1024)
                    self.wfile.flush()
                    time.sleep(0.2)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
        elif self.path == "/stall":  # starts the file, then stops sending
            self.send_response(200)
            self.send_header("Content-Length", "1000")
            self.end_headers()
            self.wfile.write(b"x" * 10)
            self.wfile.flush()
            time.sleep(6)
        elif self.path == "/flaky":  # 503 with Retry-After: 1 the first time, then the file
            Handler.flaky_calls += 1
            if Handler.flaky_calls == 1:
                self.send_response(503)
                self.send_header("Retry-After", "1")
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self.send_response(200)
                self.send_header("Content-Length", "8")
                self.end_headers()
                self.wfile.write(b"%PDF-1.7")


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_real_slow_server_is_cut_off(server):
    started = time.monotonic()
    with pytest.raises(DownloadTimeout):
        http_client.get(f"{server}/slow", total_seconds=2, timeout=1, session=requests.Session())
    assert time.monotonic() - started < 4


def test_real_server_that_stops_sending_is_retried_within_the_limit(server):
    started = time.monotonic()
    with pytest.raises((DownloadTimeout, requests.ConnectionError)):
        http_client.get(f"{server}/stall", total_seconds=4, timeout=1, session=requests.Session())
    assert time.monotonic() - started < 6


def test_real_503_with_retry_after_then_success(server):
    started = time.monotonic()
    r = http_client.get(f"{server}/flaky", total_seconds=10, session=requests.Session())
    assert r.content == b"%PDF-1.7" and Handler.flaky_calls == 2
    assert 0.9 <= time.monotonic() - started < 5  # it waited the 1 s the server asked for


def test_real_refused_connection_is_retried_then_raised():
    with socket.socket() as s:  # find a port with nothing listening on it
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    waits = []
    with pytest.raises(requests.ConnectionError):
        http_client.get(f"http://127.0.0.1:{port}/x", total_seconds=60, session=requests.Session(), sleep=waits.append)
    assert waits == [2, 4, 8]


# ---------------- one request for all cities ----------------
class FakeAnswer:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def one_location(lat, lon, value):
    hourly = {"time": ["2026-12-24T10:00"]}
    for v in weather_data.WEATHER_VARIABLES:
        hourly[v + weather_data.WEATHER_LEAD] = [value]
        hourly[v] = [value + 1]
    return {"latitude": lat, "longitude": lon, "hourly": hourly}


def test_one_request_for_all_cities_keeps_each_city_apart(monkeypatch):
    cities = CITIES[:3]
    answers = [one_location(c["latitude"] + 0.05, c["longitude"] - 0.05, float(i)) for i, c in enumerate(cities)]
    answers[2] = one_location(0.0, 0.0, 99.0)  # the third answer is for the wrong place
    seen = {}

    def fake_get(url, params=None, timeout=None, total_seconds=None):
        seen.update(params)
        return FakeAnswer(answers)

    monkeypatch.setattr(weather_data.http_client, "get", fake_get)
    result = weather_data.fetch_live_forecasts(cities, "2026-12-24")
    assert seen["latitude"].count(",") == 2 and seen["longitude"].count(",") == 2  # one request, 3 places
    assert result[cities[0]["name"]]["temperature_2m"].tolist() == [0.0]
    assert result[cities[1]["name"]]["temperature_2m"].tolist() == [1.0]
    assert isinstance(result[cities[2]["name"]], RuntimeError)  # wrong place: refused, not used


def test_answer_with_the_wrong_number_of_places_is_refused(monkeypatch):
    monkeypatch.setattr(weather_data.http_client, "get",
                        lambda *a, **k: FakeAnswer([one_location(26.9, 75.8, 1.0)]))
    with pytest.raises(RuntimeError, match="answered for 1 locations, asked for 3"):
        weather_data.fetch_live_forecasts(CITIES[:3], "2026-12-24")


# ---------------- the daily job ----------------
def test_slow_old_bulletin_only_removes_that_day(models):
    from kalkihawa.live_db import DryRunStore
    sources = FakeSources(bulletin_error={D - timedelta(days=3): DownloadTimeout("body still arriving")})
    summary = job(DryRunStore(printer=lambda _: None), models, sources=sources)
    assert summary["status"] == "ok" and summary["counts"]["predicted"] == 10  # 6 of 7 days is enough
    assert sources.bulletin_calls[0][0] == D  # today's bulletin is downloaded first
    assert all(limit <= 90 for _, limit in sources.bulletin_calls)


def test_run_time_budget_skips_the_rest_with_a_reason(models):
    from kalkihawa.live_db import DryRunStore
    from kalkihawa.live_job import run_job
    clock = FakeClock()

    class SlowSources(FakeSources):
        def bulletin(self, day, total_seconds=None):
            clock.now += 300  # every bulletin takes 5 minutes
            return super().bulletin(day, total_seconds)

    sources = SlowSources()
    summary = run_job(at("2026-12-23 18:20"), sources, DryRunStore(printer=lambda _: None), CITIES, models, CUTOFF,
                      printer=lambda _: None, max_seconds=900, clock=clock)
    reasons = [line["reason"] for line in summary["log"] if line["event"] == "bulletin_failed"]
    assert len(sources.bulletin_calls) == 3 and len(reasons) == 4  # 3 x 5 min = the 15 min budget
    assert all("run time limit reached" in r for r in reasons)
    assert sources.forecast_calls == []  # no time left for the forecast either
    assert summary["counts"]["predicted"] == 0 and summary["status"] == "incomplete"


@needs_db
def test_refused_forecast_skips_cities_and_the_next_run_works(db, models):
    owner, job_conn = db
    refused = requests.HTTPError("HTTP 503 Service Unavailable from https://previous-runs-api.open-meteo.com")
    first = job(PostgresStore(job_conn), models, sources=FakeSources(forecast_error=refused))
    assert first["counts"]["predicted"] == 0 and first["status"] == "incomplete" and first["exit_code"] == 0
    assert count(owner, "skipped", "reason LIKE 'forecast download failed: HTTPError: HTTP 503%'") == 10
    assert count(owner, "actuals") == 70  # the bulletins were still stored
    second = job(PostgresStore(job_conn), models, clock="2026-12-23 19:20")
    assert second["status"] == "ok" and second["counts"]["predicted"] == 10


@needs_db
def test_refused_forecast_on_the_final_run_fails_the_job(db, models):
    _, job_conn = db
    refused = requests.ConnectionError("Failed to resolve 'previous-runs-api.open-meteo.com'")
    summary = job(PostgresStore(job_conn), models, sources=FakeSources(forecast_error=refused), final_run=True)
    assert summary["exit_code"] == 1


@needs_db
def test_a_second_run_while_one_is_running_does_nothing(db, models):
    owner, job_conn = db
    other_run = connect(_url())
    assert other_run.execute("SELECT pg_try_advisory_lock(%s)", [RUN_LOCK_KEY]).fetchone()[0]
    summary = job(PostgresStore(job_conn), models)
    assert summary["status"] == "overlap" and summary["exit_code"] == 0
    assert count(owner, "predictions") == 0 and count(owner, "actuals") == 0 and count(owner, "job_runs") == 0
    other_run.close()  # the other run ends (or crashes): its lock disappears with its connection
    assert job(PostgresStore(job_conn), models)["counts"]["predicted"] == 10


@needs_db
def test_a_run_killed_half_way_leaves_complete_rows_and_the_next_run_finishes(db, models):
    owner, job_conn = db

    class DiesAfterFour(PostgresStore):
        inserted = 0

        def insert_prediction(self, row):
            if self.inserted == 4:
                raise KeyboardInterrupt("the GitHub job was cancelled")  # not an ordinary error: the run stops
            self.inserted += 1
            return super().insert_prediction(row)

    with pytest.raises(KeyboardInterrupt):
        job(DiesAfterFour(job_conn), models)
    assert count(owner, "predictions") == 4 and count(owner, "job_runs") == 0
    # the stopped run released its lock on the way out, so the next run is normal
    second = job(PostgresStore(job_conn), models, clock="2026-12-23 19:20")
    assert second["status"] == "ok" and second["counts"] == {"predicted": 6, "already": 4, "skipped": 0, "errors": 0}
    assert count(owner, "predictions") == 10


@needs_db
def test_lock_of_a_crashed_run_is_gone_when_its_connection_closes(db, models):
    owner, job_conn = db
    crashed = connect(_url())
    crashed.execute("SELECT pg_advisory_lock(%s)", [RUN_LOCK_KEY])
    crashed.close()  # like a killed process: no unlock() ever ran
    assert job(PostgresStore(job_conn), models)["counts"]["predicted"] == 10


def _url() -> str:
    import os
    return os.environ["TEST_DATABASE_URL"]
