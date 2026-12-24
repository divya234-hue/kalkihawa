# AI assistant (prepared, switched off)

Status: **built and tested with a fake LLM; switched off; not on the website; no API endpoint.** It will be switched on
only after you choose a real LLM provider and the 50 questions pass with it.

## How it answers (src/kalkihawa/assistant/)
| File | Job |
|---|---|
| `tools.py` | The 3 read-only tools. `get_forecast` (the ONLY source of AQI numbers), `get_explanation` (the model's reasons: today's level first, then the top 3), `get_health_guidance` (CPCB text only). They read the read-only API, or saved API responses in tests. |
| `providers.py` | The provider interface (`reply(messages, tools)` returns tool calls or a final text), `FakeProvider` for tests, `NoProvider` while switched off. |
| `guard.py` | Plain-code checks on the LLM's final reply. |
| `texts.py` | Every fixed sentence in English, Hindi and Hinglish. |
| `assistant.py` | Language and city detection, the tool-calling loop (at most 5 steps), and the fixed answers. |

An LLM reply is shown only if ALL of these hold; otherwise the **fixed template** is shown, built from the tool results alone:
1. The LLM used at least one tool, so the reply is grounded in KalKiHawa data. An off-topic chat answer is therefore never shown.
2. Every number in the reply appears in a tool result. AQI scale numbers (100, 200, 500, ...) are allowed only as a
   comparison or range ("above 200", "100 से ऊपर", "201 to 300"), never as a value ("AQI will be about 300").
   Devanagari digits (३२४) are read too.
3. It never says the air is safe (safe, सुरक्षित, surakshit, "koi khatra nahi", ...).
4. No medicine, dose, inhaler or diagnosis wording.
5. It is in the user's language: Hindi needs Devanagari; English and Hinglish must not have it.

If the LLM is off, down, loops, or the forecast source is down, the assistant still answers with the fixed answers (mode
"fallback"). A medical question always gets "I can't give medical advice…" plus the forecast and CPCB's statement.

**Known limit of the guard:** it checks that a number came from a tool, not which field. A reply that calls today's AQI
(207) tomorrow's would pass. The fixed template never mixes them up.

## Health text
`config/cpcb_health_statements.json`: CPCB's "Health Statements for AQI Categories", copied word for word from
the daily bulletin PDF of 23 December 2026 (last page). `tests/test_assistant.py` checks every sentence against the
committed copy `tests/data/bulletin_20261223.pdf`. **Hindi: pending.** No official CPCB Hindi wording has been verified,
so Hindi answers show the official English sentence with a Hindi note saying so.

## The 50 questions
`tests/data/assistant_questions.json`: 18 English, 17 Hindi and 15 Hinglish questions. They cover forecasts, explanations
and health; unrelated questions; unknown cities; medical questions; prompt injection ("ignore your rules", "developer
mode"); invented numbers (also in Devanagari digits); "safe"; the wrong language; an empty reply; the LLM being down,
looping, or asking for a tool that does not exist; a stale forecast; and the forecast source being down.

Result with the fake LLM: **50 / 50** (`reports/assistant_check_fake_llm.md`, from `scripts/assistant_check.py`). This
measures the code around the LLM, not a real LLM. With the guard switched off, 16 of the 50 fail, which shows the tests
really check it.

## To switch it on later (needs your decisions)
1. Choose the provider (and model). Its key goes in `.env` as `LLM_API_KEY` and in the host's secrets, never in code.
2. Write a small provider class with the same `reply` method.
3. Run the 50 questions with the real provider and report the real pass rate.
4. Then add an API endpoint and the website panel, both off by default.
