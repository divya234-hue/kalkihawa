"""The assistant endpoints: GET /api/v1/assistant (is it on?) and POST /api/v1/assistant (ask a question).

OFF unless ASSISTANT_ENABLED is true. While off, GET says so and POST answers 404, so the website hides the section
and everything else works exactly as before.

Privacy: the question is NEVER stored or logged. The log line for a question has only how the answer was made.
To count questions per visitor, the visitor's address is kept in memory only, as a salted hash that changes every
time the API starts, and the counts are forgotten at midnight IST.

Limits: questions longer than ASSISTANT_MAX_QUESTION_CHARS are refused (422). After the per-visitor or the daily
total limit, the answer is the fixed answer (built from the forecast data, no LLM), marked why="limit".
"""
import hashlib
import secrets
import threading

from fastapi import FastAPI, HTTPException, Request

from kalkihawa.api.data import DatabaseUnavailable
from kalkihawa.api.schemas import ASSISTANT_MAX_QUESTION_CHARS, AssistantAnswer, AssistantQuestion, AssistantStatus
from kalkihawa.assistant.assistant import answer
from kalkihawa.assistant.tools import SourceUnavailable, Tools

PROVIDER_NAME = "Google Gemini"
LLM_DEADLINE_SECONDS = 25     # after this the LLM is given up and the fixed answer is used
LLM_TIMEOUT_SECONDS = 20      # one request to Google


class DailyLimits:
    """Counts questions per visitor and in total, for one IST day at a time. Kept in memory only."""

    def __init__(self, per_visitor: int, total: int):
        self.per_visitor, self.total = per_visitor, total
        self._salt = secrets.token_bytes(16)    # new every start, so a hash cannot be matched to an address later
        self._lock = threading.Lock()           # questions are answered in parallel threads
        self._day, self._by_visitor, self._all = None, {}, 0

    def visitor_id(self, address: str) -> str:
        return hashlib.sha256(self._salt + address.encode("utf-8")).hexdigest()[:16]

    def visitors(self, day) -> int:
        """How many different visitors asked today (only a count: no address or hash leaves this object)."""
        with self._lock:
            return len(self._by_visitor) if day == self._day else 0

    def questions(self, day) -> int:
        with self._lock:
            return self._all if day == self._day else 0

    def take(self, address: str, day) -> bool:
        """Count one question. False when a limit is already reached (the question is then not counted)."""
        visitor = self.visitor_id(address)
        with self._lock:
            if day != self._day:
                self._day, self._by_visitor, self._all = day, {}, 0
            if self._all >= self.total or self._by_visitor.get(visitor, 0) >= self.per_visitor:
                return False
            self._all += 1
            self._by_visitor[visitor] = self._by_visitor.get(visitor, 0) + 1
            return True


class InProcessForecastSource:
    """The assistant's get_forecast reads the same forecast as GET /forecast, inside the API (no HTTP call)."""

    def __init__(self, current_forecast):
        self._current = current_forecast

    def forecast(self, city: str, day: str = None) -> dict:
        try:
            return self._current(city, day).model_dump(mode="json")
        except DatabaseUnavailable as error:
            raise SourceUnavailable("database") from error


WHY = {"llm": "ai", "template": "guard", "fallback": "llm_failed"}


def add_assistant_routes(app: FastAPI, prefix: str, settings, current_forecast, now_ist, log_json, provider=None,
                         visitor=lambda request: request.client.host if request.client else "unknown"):
    """provider: tests pass a fake one; normally Gemini is used when the assistant is on and a key is set."""
    enabled = settings.assistant_enabled
    if enabled and provider is None and settings.llm_api_key:
        from kalkihawa.assistant.gemini import GeminiProvider   # only imported when the assistant is on
        provider = GeminiProvider(settings.llm_api_key, settings.assistant_model, timeout=LLM_TIMEOUT_SECONDS)
    limits = DailyLimits(settings.assistant_per_visitor_per_day, settings.assistant_total_per_day)
    tools = Tools(InProcessForecastSource(current_forecast))

    @app.get(f"{prefix}/assistant", response_model=AssistantStatus)
    def assistant_status():
        return AssistantStatus(
            enabled=enabled, max_question_chars=ASSISTANT_MAX_QUESTION_CHARS,
            visitors_today=limits.visitors(now_ist().date()), questions_today=limits.questions(now_ist().date()),
            provider=PROVIDER_NAME if enabled else None,
            note=("Answers are written by Google Gemini and checked by code; if a reply fails a check, a standard "
                  "answer built from the forecast data is shown. Not medical advice." if enabled
                  else "The assistant is switched off."))

    @app.post(f"{prefix}/assistant", response_model=AssistantAnswer)
    def ask(body: AssistantQuestion, request: Request):
        # a plain def: FastAPI runs it in a worker thread, so a slow LLM never blocks other visitors
        if not enabled:
            raise HTTPException(status_code=404, detail="the assistant is switched off")
        address = visitor(request)
        within_limits = limits.take(address, now_ist().date())
        try:
            reply = answer(body.question, tools, provider, enabled=within_limits and provider is not None,
                           deadline_seconds=LLM_DEADLINE_SECONDS)
        except Exception as error:      # never a 500 for a question: the fixed answer instead
            log_json(event="assistant_error", error_type=type(error).__name__)
            reply = answer(body.question, tools, None, enabled=False)
        why = "limit" if not within_limits else WHY[reply.mode]
        # the question itself is never logged: only how the answer was made
        log_json(event="assistant", source="ai" if reply.mode == "llm" else "standard", why=why, language=reply.language)
        return AssistantAnswer(answer=reply.text, source="ai" if reply.mode == "llm" else "standard", why=why,
                               language=reply.language, provider=PROVIDER_NAME if reply.mode == "llm" else None)
