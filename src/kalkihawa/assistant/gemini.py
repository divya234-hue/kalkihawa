"""GeminiProvider: the assistant's real LLM, Google Gemini through its REST API (generateContent). LOCAL ONLY for now:
not used by the API or the website.

Safety around the LLM is in assistant.py and guard.py; this file only talks to Gemini, and fails cleanly:
- The key is read from LLM_API_KEY in .env and sent only in the x-goog-api-key header. It is never put in a URL,
  an error message or a log line.
- Every request has a hard time limit (post_with_limit), DNS lookup included. A timeout is not retried
  (the user is already waiting); the assistant then uses its fixed answer.
- Rate limits (429) and server errors (500, 503, 504) are retried at most MAX_RETRIES times, waiting as long as
  Google asks (Retry-After header or RetryInfo), but never more than MAX_WAIT_SECONDS.
- Output is capped (MAX_OUTPUT_TOKENS). A reply that stopped for any reason other than a normal finish (cut off,
  blocked, malformed tool call) counts as a failure.
Any failure raises ProviderError, so the assistant answers with its fixed template instead.

Gemini 3 models sign their tool calls ("thought signatures"). The model's own turn is therefore kept exactly as
received (ProviderReply.raw) and sent back unchanged with the tool results.
"""
import json
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.request

from kalkihawa.assistant.providers import Provider, ProviderError, ProviderReply, ToolCall

ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 60
MAX_RETRIES = 2
MAX_WAIT_SECONDS = 20
MAX_OUTPUT_TOKENS = 2048        # includes the model's thinking; the final text is capped again in assistant.py
RETRY_STATUSES = {429, 500, 503, 504}


def urllib_post(url: str, body: bytes, headers: dict, timeout: float) -> tuple:
    """POST and return (status, response headers, body). HTTP errors are returned, not raised."""
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers or {}), error.read()


def post_with_limit(post, url: str, body: bytes, headers: dict, timeout: float) -> tuple:
    """post(...), but never waiting longer than `timeout` seconds in total: then TimeoutError.

    urllib's own timeout does not cover the DNS lookup, so a request can hang for minutes when the network is down.
    The request therefore runs in its own thread, and we stop waiting for it. Python cannot kill a thread: a hung one
    ends by itself later and its answer is ignored. It is a daemon thread, so it never keeps the program running."""
    outcome = queue.Queue()

    def run():
        try:
            outcome.put((post(url, body, headers, timeout), None))
        except Exception as error:      # handed over, and raised again below in the caller's thread
            outcome.put((None, error))

    threading.Thread(target=run, name="gemini-request", daemon=True).start()
    try:
        answer, error = outcome.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError(f"no answer within {timeout} s") from None
    if error is not None:
        raise error
    return answer


def to_gemini_contents(messages: list) -> tuple:
    """Our messages -> (systemInstruction, contents) in Gemini's format."""
    system, contents = None, []
    for m in messages:
        if m["role"] == "system":
            system = {"parts": [{"text": m["content"]}]}
        elif m["role"] == "user":
            contents.append({"role": "user", "parts": [{"text": m["content"]}]})
        elif m["role"] == "assistant":
            contents.append(m["raw"])            # the model's own turn, unchanged (keeps thought signatures)
        elif m["role"] == "tool":
            part = {"functionResponse": {"name": m["name"], "response": {"result": m["content"]}}}
            if m.get("id"):
                part["functionResponse"]["id"] = m["id"]
            # results of one turn's calls go together in one user turn
            if contents and contents[-1]["role"] == "user" and "functionResponse" in contents[-1]["parts"][0]:
                contents[-1]["parts"].append(part)
            else:
                contents.append({"role": "user", "parts": [part]})
    return system, contents


def to_gemini_tools(tools: list) -> list:
    return [{"functionDeclarations": [
        {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]} for t in tools]}]


def _wait_seconds(headers: dict, body: bytes, attempt: int) -> float:
    """How long Google asks us to wait: the Retry-After header, else RetryInfo in the error body, else 2, 4 s."""
    retry_after = {k.lower(): v for k, v in headers.items()}.get("retry-after")
    if retry_after and retry_after.strip().isdigit():
        return float(retry_after)
    try:
        for detail in json.loads(body or b"{}").get("error", {}).get("details", []):
            if detail.get("@type", "").endswith("RetryInfo"):
                return float(re.sub(r"[^\d.]", "", detail.get("retryDelay", "")) or 0)
    except (ValueError, AttributeError):
        pass
    return 2.0 * (attempt + 1)


def _error_summary(status: int, body: bytes) -> str:
    """A short, key-free description of an HTTP error: status, Google's status word and quota ids (if any)."""
    try:
        error = json.loads(body or b"{}").get("error", {})
    except ValueError:
        return f"HTTP {status}"
    quotas = [v.get("quotaId", "") for d in error.get("details", [])
              if d.get("@type", "").endswith("QuotaFailure") for v in d.get("violations", [])]
    return f"HTTP {status} {error.get('status', '')}".strip() + (f" quota={','.join(quotas)}" if quotas else "")


class GeminiProvider(Provider):
    def __init__(self, api_key: str, model: str, post=urllib_post, sleep=time.sleep,
                 thinking_level: str = "low", timeout: float = TIMEOUT_SECONDS):
        if not api_key:
            raise ProviderError("LLM_API_KEY is not set")
        self._key = api_key
        self.model = model
        self._post = post
        self._sleep = sleep
        self._thinking = thinking_level
        self._timeout = timeout
        self.calls = 0          # requests sent, for the rate-limit pacing in scripts/assistant_check_gemini.py
        self.usage = []         # usageMetadata of each answer (token counts only)

    @classmethod
    def from_env(cls, model: str, **kwargs) -> "GeminiProvider":
        return cls(os.environ.get("LLM_API_KEY", ""), model, **kwargs)

    def request_body(self, messages: list, tools: list, force_tool: bool = False) -> dict:
        system, contents = to_gemini_contents(messages)
        body = {
            "contents": contents,
            "tools": to_gemini_tools(tools),
            # ANY: the model must call a tool this turn; AUTO: it may answer with text
            "toolConfig": {"functionCallingConfig": {"mode": "ANY" if force_tool else "AUTO"}},
            "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS, "temperature": 0,
                                 "thinkingConfig": {"thinkingLevel": self._thinking}},
        }
        if system:
            body["systemInstruction"] = system
        return body

    def reply(self, messages: list, tools: list, force_tool: bool = False) -> ProviderReply:
        url = ENDPOINT.format(model=self.model)
        body = json.dumps(self.request_body(messages, tools, force_tool), ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json", "x-goog-api-key": self._key}
        for attempt in range(MAX_RETRIES + 1):
            self.calls += 1
            try:
                status, response_headers, response_body = post_with_limit(
                    self._post, url, body, headers, self._timeout)
            except (TimeoutError, urllib.error.URLError, OSError) as error:
                raise ProviderError(f"no answer from Gemini ({type(error).__name__})") from None
            if status == 200:
                return self._parse(response_body)
            if status in RETRY_STATUSES and attempt < MAX_RETRIES:
                wait = _wait_seconds(response_headers, response_body, attempt)
                if wait <= MAX_WAIT_SECONDS:
                    self._sleep(wait)
                    continue
            raise ProviderError(_error_summary(status, response_body))
        raise ProviderError("Gemini: retries used up")  # pragma: no cover - the loop always returns or raises

    def _parse(self, response_body: bytes) -> ProviderReply:
        try:
            data = json.loads(response_body)
            candidate = data["candidates"][0]
        except (ValueError, KeyError, IndexError):
            raise ProviderError("Gemini: unreadable answer") from None
        self.usage.append({k: v for k, v in data.get("usageMetadata", {}).items() if k.endswith("Count")})
        finish = candidate.get("finishReason", "")
        if finish != "STOP":
            raise ProviderError(f"Gemini stopped early: {finish or 'no finish reason'}")
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        calls = [ToolCall(p["functionCall"]["name"], p["functionCall"].get("args") or {}, p["functionCall"].get("id", ""))
                 for p in parts if "functionCall" in p]
        # thought parts are the model's thinking, never shown to the user
        text = "".join(p.get("text", "") for p in parts if "text" in p and not p.get("thought"))
        return ProviderReply(tool_calls=calls, text=text.strip(), raw={"role": "model", "parts": parts})
