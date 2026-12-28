"""POST /api/v1/assistant: off by default, limits, the question never logged, and the rest of the API unaffected.
The LLM is a fake provider; the forecasts come from the LOCAL Docker test database (see tests/test_api.py)."""
import json
import logging
import threading
import time

from fastapi.testclient import TestClient

from kalkihawa.api.app import create_app
from kalkihawa.api.assistant_api import DailyLimits
from kalkihawa.api.settings import Settings
from kalkihawa.assistant.gemini import GeminiProvider
from kalkihawa.assistant.providers import Provider, ProviderError, ProviderReply, ToolCall
from test_api import DOWN_URL, add_prediction, at, db, needs_db  # noqa: F401  (db is a pytest fixture)

ASK = "/api/v1/assistant"


class ForecastThenSay(Provider):
    """Like a well-behaved LLM: first asks get_forecast for the city, then answers with `say(tool_result)`."""

    def __init__(self, say=lambda f: f"Tomorrow in {f['city']} the predicted AQI is {f['predicted_aqi']} ({f['category']}).",
                 city="Jaipur"):
        self.say, self.city, self.calls = say, city, 0

    def reply(self, messages, tools, force_tool=False):
        self.calls += 1
        results = [m["content"] for m in messages if m["role"] == "tool"]
        if not results:
            return ProviderReply(tool_calls=[ToolCall("get_forecast", {"city": self.city}, id="1")])
        return ProviderReply(text=self.say(results[0]))


class Down(Provider):
    def reply(self, messages, tools, force_tool=False):
        raise ProviderError("HTTP 503 UNAVAILABLE")


class Broken(Provider):
    def reply(self, messages, tools, force_tool=False):
        raise RuntimeError("a bug nobody expected")


def assistant_client(url, provider=None, clock="2026-12-23 19:30", **settings):
    options = {"cors_origins": ("http://localhost:5173",), "cache_seconds": 0, "rate_limit_per_minute": 0,
               "assistant_enabled": True} | settings
    app = create_app(Settings(database_url=url, **options), clock=lambda: at(clock), assistant_provider=provider)
    return TestClient(app, raise_server_exceptions=False)


# ---------------- off by default ----------------
def test_the_assistant_is_off_by_default(monkeypatch):
    monkeypatch.delenv("ASSISTANT_ENABLED", raising=False)
    monkeypatch.setenv("API_DATABASE_URL", DOWN_URL)
    assert Settings.from_env().assistant_enabled is False
    assert Settings(database_url=DOWN_URL).assistant_enabled is False
    c = TestClient(create_app(Settings(database_url=DOWN_URL, rate_limit_per_minute=0)), raise_server_exceptions=False)
    status = c.get(ASK).json()
    assert status["enabled"] is False and status["provider"] is None
    r = c.post(ASK, json={"question": "Jaipur AQI tomorrow?"})
    assert r.status_code == 404 and r.json() == {"detail": "the assistant is switched off"}
    # while off, the API stays GET only for browsers
    preflight = c.options(ASK, headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 400


def test_switching_it_on_needs_an_explicit_true(monkeypatch):
    monkeypatch.setenv("API_DATABASE_URL", DOWN_URL)
    for value, on in (("true", True), ("1", True), ("ON", True), ("false", False), ("0", False), ("", False)):
        monkeypatch.setenv("ASSISTANT_ENABLED", value)
        assert Settings.from_env().assistant_enabled is on, value


def test_the_llm_key_is_never_shown():
    settings = Settings(database_url=DOWN_URL, llm_api_key="secret-key-123", assistant_enabled=True)
    assert "secret-key-123" not in repr(settings)
    c = TestClient(create_app(settings, clock=lambda: at("2026-12-23 19:30")), raise_server_exceptions=False)
    assert "secret-key-123" not in c.get(ASK).text


# ---------------- answers ----------------
def test_a_visitor_gets_the_standard_answer_in_time_when_the_request_to_gemini_hangs():
    network_is_back = threading.Event()

    def hanging_post(url, body, headers, timeout):
        network_is_back.wait(10)         # ends by itself, so a missing limit fails this test instead of blocking it
        return 200, {}, b"{}"

    c = assistant_client(DOWN_URL, GeminiProvider("not-a-real-key", "gemini-test", post=hanging_post, timeout=0.3))
    started = time.monotonic()
    r = c.post(ASK, json={"question": "What does AQI mean?"})       # answered without the database
    seconds = time.monotonic() - started
    network_is_back.set()
    assert seconds < 3
    assert r.status_code == 200 and r.json()["answer"]
    assert r.json()["source"] == "standard" and r.json()["why"] == "llm_failed"


@needs_db
def test_an_ai_answer_that_passes_the_guard_is_shown_and_marked_ai(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)   # 164.5
    r = assistant_client(api_url, ForecastThenSay()).post(ASK, json={"question": "What is Jaipur's AQI tomorrow?"})
    body = r.json()
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert body == {"answer": "Tomorrow in Jaipur the predicted AQI is 165 (Moderate).", "source": "ai", "why": "ai",
                    "language": "en", "provider": "Google Gemini"}


@needs_db
def test_an_invented_number_is_replaced_by_the_standard_answer(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    liar = ForecastThenSay(say=lambda f: "Tomorrow in Jaipur the AQI will be 999.")
    body = assistant_client(api_url, liar).post(ASK, json={"question": "Jaipur AQI tomorrow?"}).json()
    assert body["source"] == "standard" and body["why"] == "guard" and body["provider"] is None
    assert "999" not in body["answer"] and "165" in body["answer"]


@needs_db
def test_hindi_question_gets_a_hindi_standard_answer_when_the_llm_is_down(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    body = assistant_client(api_url, Down()).post(ASK, json={"question": "कल जयपुर की हवा कैसी रहेगी?"}).json()
    assert body["source"] == "standard" and body["why"] == "llm_failed" and body["language"] == "hi"
    assert "जयपुर" in body["answer"] and "165" in body["answer"]


@needs_db
def test_an_unexpected_error_still_gives_the_standard_answer_not_a_500(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    r = assistant_client(api_url, Broken()).post(ASK, json={"question": "Jaipur AQI tomorrow?"})
    assert r.status_code == 200 and r.json()["source"] == "standard" and "165" in r.json()["answer"]
    assert "bug nobody expected" not in r.text


def test_database_down_gives_a_plain_standard_answer_and_never_a_number():
    c = assistant_client(DOWN_URL, ForecastThenSay())
    r = c.post(ASK, json={"question": "Jaipur AQI tomorrow?"})
    body = r.json()
    assert r.status_code == 200 and body["source"] == "standard"
    assert not any(ch.isdigit() for ch in body["answer"])
    assert "not-the-real-password" not in r.text and "127.0.0.1" not in r.text
    assert c.get("/api/v1/cities").status_code == 200            # the rest of the API is unaffected


# ---------------- limits ----------------
@needs_db
def test_after_the_per_visitor_limit_the_standard_answer_is_used_without_the_llm(db):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    llm = ForecastThenSay()
    c = assistant_client(api_url, llm, assistant_per_visitor_per_day=2)
    whys = [c.post(ASK, json={"question": "Jaipur AQI tomorrow?"}).json()["why"] for _ in range(4)]
    assert whys == ["ai", "ai", "limit", "limit"]
    assert llm.calls == 4                       # 2 questions x 2 turns; none after the limit
    last = c.post(ASK, json={"question": "Jaipur AQI tomorrow?"}).json()
    assert last["source"] == "standard" and "165" in last["answer"]


def test_daily_limits_per_visitor_total_and_a_new_day():
    limits = DailyLimits(per_visitor=2, total=3)
    day1, day2 = at("2026-12-23 10:00").date(), at("2026-12-24 00:01").date()
    assert [limits.take("1.1.1.1", day1) for _ in range(3)] == [True, True, False]       # per visitor
    assert [limits.take("2.2.2.2", day1) for _ in range(2)] == [True, False]             # total 3 reached
    assert limits.take("3.3.3.3", day1) is False
    assert limits.take("1.1.1.1", day2) is True                                          # midnight IST: new day


def test_visitors_are_kept_only_as_salted_hashes():
    a, b = DailyLimits(5, 5), DailyLimits(5, 5)
    a.take("203.0.113.7", at("2026-12-23 10:00").date())
    assert "203.0.113.7" not in json.dumps(a._by_visitor)
    assert a.visitor_id("203.0.113.7") != b.visitor_id("203.0.113.7")   # a new salt every start


def test_too_long_or_empty_questions_are_refused_without_echoing_them():
    c = assistant_client(DOWN_URL, ForecastThenSay())
    secret_text = "my phone number is 98" + "x" * 300
    r = c.post(ASK, json={"question": secret_text})
    assert r.status_code == 422 and r.json()["errors"][0]["field"] == "question"
    assert "98xxx" not in r.text
    for blank in ("", "   "):
        assert c.post(ASK, json={"question": blank}).status_code == 422
    assert c.post(ASK, json={}).status_code == 422


# ---------------- privacy ----------------
@needs_db
def test_the_question_is_never_logged(db, caplog):
    owner, api_url = db
    add_prediction(owner, "Jaipur", "2026-12-23", today=207, today_push=-23.6, wind=-19.9)
    question = "Jaipur AQI tomorrow? my name is Unique-Visitor-4711"
    with caplog.at_level(logging.DEBUG):
        r = assistant_client(api_url, ForecastThenSay()).post(ASK, json={"question": question})
    assert r.status_code == 200
    assert "Unique-Visitor-4711" not in caplog.text and "testclient" not in caplog.text
    lines = [json.loads(rec.getMessage()) for rec in caplog.records if rec.name == "kalkihawa.api"]
    assert {"event": "assistant", "source": "ai", "why": "ai", "language": "en"}.items() <= \
        [x for x in lines if x["event"] == "assistant"][0].items()


def test_cors_allows_post_with_json_only_while_it_is_on():
    c = assistant_client(DOWN_URL, ForecastThenSay())
    preflight = c.options(ASK, headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
                                        "Access-Control-Request-Headers": "content-type"})
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = c.options(ASK, headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert other.status_code == 400


# ---------------- the real visitor behind Render's proxy ----------------
def xff(*addresses):
    return {"X-Forwarded-For": ", ".join(addresses)}


def test_behind_one_proxy_each_visitor_gets_their_own_limit():
    c = assistant_client(DOWN_URL, ForecastThenSay(), trusted_proxy_hops=1, assistant_per_visitor_per_day=1)
    ask = lambda headers: c.post(ASK, json={"question": "Jaipur AQI tomorrow?"}, headers=headers).json()["why"]
    # the proxy adds the address it saw at the end; two visitors are two counts, not one
    assert ask(xff("198.51.100.1")) != "limit"
    assert ask(xff("198.51.100.2")) != "limit"
    assert ask(xff("198.51.100.1")) == "limit"
    status = c.get(ASK).json()
    assert status["visitors_today"] == 2 and status["questions_today"] == 2


def test_a_faked_forwarded_for_header_does_not_get_a_new_limit():
    c = assistant_client(DOWN_URL, ForecastThenSay(), trusted_proxy_hops=1, assistant_per_visitor_per_day=1)
    ask = lambda headers: c.post(ASK, json={"question": "Jaipur AQI tomorrow?"}, headers=headers).json()["why"]
    assert ask(xff("198.51.100.7")) != "limit"
    # the visitor sends their own X-Forwarded-For; the proxy still adds the real address at the end
    assert ask(xff("10.0.0.1", "198.51.100.7")) == "limit"
    assert ask(xff("203.0.113.99", "1.2.3.4", "198.51.100.7")) == "limit"
    assert c.get(ASK).json()["visitors_today"] == 1


def test_without_a_proxy_the_header_is_ignored():
    c = assistant_client(DOWN_URL, ForecastThenSay(), assistant_per_visitor_per_day=1)   # trusted_proxy_hops=0
    ask = lambda headers: c.post(ASK, json={"question": "Jaipur AQI tomorrow?"}, headers=headers).json()["why"]
    assert ask(xff("198.51.100.1")) != "limit"
    assert ask(xff("198.51.100.2")) == "limit"        # a header cannot make a new visitor


def test_the_per_minute_limit_also_uses_the_real_visitor():
    c = assistant_client(DOWN_URL, ForecastThenSay(), trusted_proxy_hops=1, rate_limit_per_minute=2)
    codes = [c.get("/api/v1/cities", headers=xff("9.9.9.9", "198.51.100.1")).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert c.get("/api/v1/cities", headers=xff("198.51.100.2")).status_code == 200


def test_the_api_starts_with_no_llm_key_and_the_assistant_off(monkeypatch):
    monkeypatch.setenv("API_DATABASE_URL", DOWN_URL)
    for name in ("LLM_API_KEY", "ASSISTANT_ENABLED", "ASSISTANT_MODEL", "TRUSTED_PROXY_HOPS"):
        monkeypatch.setenv(name, "")
    monkeypatch.setattr("kalkihawa.api.settings.load_dotenv", lambda: None)   # .env is not read
    c = TestClient(create_app(), raise_server_exceptions=False)
    assert c.get("/api/v1/cities").status_code == 200
    assert c.get(ASK).json()["enabled"] is False
