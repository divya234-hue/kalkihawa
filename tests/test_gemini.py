"""GeminiProvider, tested with FAKE HTTP answers: no network and no real key. The real-LLM check is
scripts/assistant_check_gemini.py (run by hand, never in CI)."""
import json
import threading
import time

import pytest

from kalkihawa.assistant.assistant import answer
from kalkihawa.assistant.gemini import MAX_OUTPUT_TOKENS, MAX_WAIT_SECONDS, GeminiProvider
from kalkihawa.assistant.providers import ProviderError, ToolCall
from kalkihawa.assistant.tools import TOOL_SPECS, DictForecastSource, Tools
from test_assistant import LIVE

KEY = "test-key-not-real-0123456789"


def ok(parts, finish="STOP"):
    return 200, {}, json.dumps({"candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": finish}],
                                "usageMetadata": {"promptTokenCount": 10, "candidatesTokenCount": 5}}).encode()


def call_part(name, args, call_id="call_1"):
    return {"functionCall": {"name": name, "args": args, "id": call_id}, "thoughtSignature": "SIGNATURE-abc"}


class FakeHttp:
    """Plays back answers in order and records every request."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.requests = []

    def __call__(self, url, body, headers, timeout):
        self.requests.append({"url": url, "body": json.loads(body), "headers": headers, "timeout": timeout})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def provider(answers, **kwargs):
    http = FakeHttp(answers)
    waits = []
    return GeminiProvider(KEY, "gemini-test", post=http, sleep=waits.append, **kwargs), http, waits


def test_a_full_question_sends_tools_system_prompt_and_the_models_own_turn_back():
    p, http, _ = provider([ok([call_part("get_forecast", {"city": "Jaipur"})]),
                           ok([{"text": "Jaipur, tomorrow: AQI 150 (Moderate). Today: 207 (Poor)."}])])
    reply = answer("What will Jaipur's AQI be tomorrow?", Tools(DictForecastSource(LIVE)), p, enabled=True)
    assert reply.mode == "llm" and "150" in reply.text
    first, second = http.requests[0], http.requests[1]
    assert first["url"].endswith("/models/gemini-test:generateContent")
    system = first["body"]["systemInstruction"]["parts"][0]["text"]
    assert system.startswith("You are the KalKiHawa assistant") and system.endswith("English. Answer only in it.")
    assert [f["name"] for f in first["body"]["tools"][0]["functionDeclarations"]] == [t["name"] for t in TOOL_SPECS]
    assert first["body"]["generationConfig"]["maxOutputTokens"] == MAX_OUTPUT_TOKENS
    # the first turn must call a tool (the question names a city); later turns may answer with text
    assert first["body"]["toolConfig"]["functionCallingConfig"]["mode"] == "ANY"
    assert second["body"]["toolConfig"]["functionCallingConfig"]["mode"] == "AUTO"
    model_turn, tool_turn = second["body"]["contents"][1], second["body"]["contents"][2]
    # the model's turn goes back exactly as received, thought signature included
    assert model_turn == {"role": "model", "parts": [call_part("get_forecast", {"city": "Jaipur"})]}
    response = tool_turn["parts"][0]["functionResponse"]
    assert tool_turn["role"] == "user" and response["name"] == "get_forecast" and response["id"] == "call_1"
    assert response["response"]["result"]["predicted_aqi"] == 150


def test_the_key_is_only_in_the_header_never_in_the_url_or_an_error():
    p, http, _ = provider([(403, {}, b'{"error": {"code": 403, "status": "PERMISSION_DENIED"}}')])
    with pytest.raises(ProviderError) as error:
        p.reply([{"role": "user", "content": "hi"}], TOOL_SPECS)
    assert http.requests[0]["headers"]["x-goog-api-key"] == KEY
    assert KEY not in http.requests[0]["url"] and KEY not in str(error.value)
    assert str(error.value) == "HTTP 403 PERMISSION_DENIED"


def test_no_key_means_no_provider():
    with pytest.raises(ProviderError, match="LLM_API_KEY is not set"):
        GeminiProvider("", "gemini-test")


def test_parallel_calls_and_thoughts_are_read_correctly():
    p, _, _ = provider([ok([{"text": "thinking...", "thought": True},
                            call_part("get_forecast", {"city": "Delhi"}, "a"),
                            call_part("get_health_guidance", {"category": "Poor"}, "b")])])
    reply = p.reply([{"role": "user", "content": "q"}], TOOL_SPECS)
    assert reply.tool_calls == [ToolCall("get_forecast", {"city": "Delhi"}, "a"),
                                ToolCall("get_health_guidance", {"category": "Poor"}, "b")]
    assert reply.text == ""                      # the model's thinking is never shown


def test_rate_limit_waits_as_asked_then_succeeds():
    p, http, waits = provider([(429, {"Retry-After": "3"}, b"{}"), ok([{"text": "Tomorrow: AQI 150."}])])
    assert p.reply([{"role": "user", "content": "q"}], TOOL_SPECS).text == "Tomorrow: AQI 150."
    assert waits == [3.0] and len(http.requests) == 2


def test_retry_info_in_the_body_is_respected():
    body = json.dumps({"error": {"status": "UNAVAILABLE", "details": [
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "7s"}]}}).encode()
    p, _, waits = provider([(503, {}, body), ok([{"text": "x"}])])
    p.reply([{"role": "user", "content": "q"}], TOOL_SPECS)
    assert waits == [7.0]


def test_a_long_wait_is_not_waited_and_the_quota_is_named():
    body = json.dumps({"error": {"status": "RESOURCE_EXHAUSTED", "details": [
        {"@type": "type.googleapis.com/google.rpc.QuotaFailure",
         "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]},
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": f"{MAX_WAIT_SECONDS + 1}s"}]}}).encode()
    p, http, waits = provider([(429, {}, body)])
    with pytest.raises(ProviderError) as error:
        p.reply([{"role": "user", "content": "q"}], TOOL_SPECS)
    assert waits == [] and len(http.requests) == 1
    assert "RESOURCE_EXHAUSTED" in str(error.value) and "PerDay" in str(error.value)


def test_retries_are_limited():
    p, http, waits = provider([(500, {}, b"{}")] * 5)
    with pytest.raises(ProviderError, match="HTTP 500"):
        p.reply([{"role": "user", "content": "q"}], TOOL_SPECS)
    assert len(http.requests) == 3 and waits == [2.0, 4.0]      # 1 try + 2 retries


def test_a_timeout_is_not_retried_and_the_assistant_falls_back():
    p, http, _ = provider([TimeoutError("read timed out")])
    reply = answer("What will Jaipur's AQI be tomorrow?", Tools(DictForecastSource(LIVE)), p, enabled=True)
    assert len(http.requests) == 1
    assert reply.mode == "fallback" and "TimeoutError" in reply.reason and "150" in reply.text


def test_a_request_that_hangs_is_given_up_after_the_timeout_and_the_fixed_answer_is_used():
    # like the DNS lookup in check round 6: the post ignores its timeout (urllib's does not cover the DNS lookup)
    network_is_back, requests = threading.Event(), []

    def hanging_post(url, body, headers, timeout):
        requests.append(url)
        network_is_back.wait(10)         # ends by itself, so a missing limit fails this test instead of blocking it
        return ok([{"text": "too late"}])

    p = GeminiProvider(KEY, "gemini-test", post=hanging_post, timeout=0.3)
    started = time.monotonic()
    reply = answer("What will Jaipur's AQI be tomorrow?", Tools(DictForecastSource(LIVE)), p, enabled=True)
    seconds = time.monotonic() - started
    network_is_back.set()
    assert seconds < 3
    assert reply.mode == "fallback" and "TimeoutError" in reply.reason and "150" in reply.text
    assert len(requests) == 1            # not retried


@pytest.mark.parametrize("finish", ["MAX_TOKENS", "SAFETY", "MALFORMED_FUNCTION_CALL", ""])
def test_any_unusual_finish_is_a_failure(finish):
    p, _, _ = provider([ok([{"text": "cut off"}], finish=finish)])
    with pytest.raises(ProviderError, match="stopped early"):
        p.reply([{"role": "user", "content": "q"}], TOOL_SPECS)


def test_an_unreadable_answer_is_a_failure():
    p, _, _ = provider([(200, {}, b"<html>not json</html>")])
    with pytest.raises(ProviderError, match="unreadable"):
        p.reply([{"role": "user", "content": "q"}], TOOL_SPECS)


def test_too_many_tool_calls_fall_back_to_the_fixed_answer():
    many = [call_part("get_forecast", {"city": "Jaipur"}, str(i)) for i in range(9)]
    p, _, _ = provider([ok(many)])
    reply = answer("What will Jaipur's AQI be tomorrow?", Tools(DictForecastSource(LIVE)), p, enabled=True)
    assert reply.mode == "fallback" and "too many tool calls" in reply.reason


def test_a_reply_that_mixes_up_today_and_tomorrow_is_replaced():
    p, _, _ = provider([ok([call_part("get_forecast", {"city": "Jaipur"})]),
                        ok([{"text": "Jaipur's AQI tomorrow will be 207."}])])      # 207 is TODAY's AQI
    reply = answer("What will Jaipur's AQI be tomorrow?", Tools(DictForecastSource(LIVE)), p, enabled=True)
    assert reply.mode == "template" and "the measured AQI 207 (Jaipur) in a sentence that says tomorrow" in reply.reason
    assert reply.llm_text == "Jaipur's AQI tomorrow will be 207."
    assert "predicted AQI 150" in reply.text and "Today's measured AQI (CPCB bulletin of 2026-12-23): 207 (Poor)." in reply.text
