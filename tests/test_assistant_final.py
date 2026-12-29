"""The last evening rules (after round 6), on the REAL data of 2026-12-28 (assistant_forecasts_round6.json):
1. "Made yesterday evening" is true only of today's forecast; tomorrow's was made this evening.
2. A reply with today's measured AQI and tomorrow's forecast: CPCB's sentence is for today's category, or each
   sentence says which day it is for.
3. A reply about a city names it, and never shows code names such as recent_aqi.
The judge of the real-LLM check (scripts/) must find the same mistakes with its own code.
No network, no LLM, no API key.
"""
import importlib.util
import json

import pytest

from kalkihawa.assistant.assistant import answer, detect_language, fixed_answer, reply_problems
from kalkihawa.assistant.guard import check_reply
from kalkihawa.assistant.tools import DictForecastSource, Tools
from kalkihawa.config import ROOT
from test_assistant_evening import EVENING, MODERATE, MORNING, POOR, say_after, tools

ROUND6 = json.loads((ROOT / "reports" / "assistant_check_round6.json").read_text(encoding="utf-8"))["answers"]
Q609, Q606 = ROUND6["609"]["llm_text"], ROUND6["606"]["llm_text"]    # real Gemini replies that were shown
# Delhi, 28 Dec: measured today 274 (Poor), forecast for tomorrow 173 (Moderate), old forecast for today 279 (Poor)
START = "Delhi: today's measured AQI is 274 (Poor). "


def delhi(*days):
    t = tools()
    return [t.get_forecast("Delhi", d) for d in days or (None,)] + [t.get_health_guidance("Poor"),
                                                                    t.get_health_guidance("Moderate")]


# ---------------- 1. when a forecast was made ----------------
@pytest.mark.parametrize("text", [
    "Delhi: the forecast for tomorrow, made yesterday evening, is 173 (Moderate).",
    "Delhi: the forecast for tomorrow is 173 (Moderate). This forecast was made yesterday evening.",
    "Delhi: tomorrow's forecast, made last night, is 173 (Moderate).",
    "Delhi: kal ke liye pichhli shaam bana forecast 173 (Moderate) hai.",
    "Delhi: kal ke liye kal shaam bana forecast 173 (Moderate) hai.",
    "दिल्ली: कल के लिए बीती शाम बना अनुमान 173 (मध्यम) है।",
    "दिल्ली: कल के लिए पिछली शाम बना अनुमान 173 (मध्यम) है।",
])
def test_tomorrows_forecast_was_not_made_yesterday_evening(text):
    check = check_reply(text, delhi())
    assert not check.ok and "made yesterday evening" in check.reason, check.reason


def test_todays_forecast_was_not_made_this_evening():
    check = check_reply(START + "The forecast for today, made this evening, had been 279 (Poor).", delhi("today"))
    assert not check.ok and "made this evening" in check.reason, check.reason


@pytest.mark.parametrize("text, days", [
    (START + "The forecast for today, made yesterday evening, had been 279 (Poor).", ("today",)),
    (START + "Aaj ke liye pichhli shaam bana forecast 279 (Poor) bataya gaya tha. Kal ka forecast 173 (Moderate) hai.",
     ("today", "tomorrow")),
    ("Delhi: the forecast for tomorrow, made this evening, is 173 (Moderate).", ("tomorrow",)),
    # "kal shaam" is also "tomorrow evening": only "made kal shaam" means yesterday
    ("Delhi: kal shaam ke liye forecast 173 (Moderate) hai.", ("tomorrow",)),
])
def test_true_statements_about_when_a_forecast_was_made_pass(text, days):
    check = check_reply(text, delhi(*days))
    assert check.ok, check.reason


# ---------------- 2. which day CPCB's sentence is for ----------------
BOTH = START + "Tomorrow's forecast is 173 (Moderate). "


@pytest.mark.parametrize("end, ok", [
    (f"CPCB's statement: \"{MODERATE}\".", False),                                # q609: Moderate next to 274 (Poor)
    (f"CPCB's statement for Moderate air: \"{MODERATE}\".", False),               # a category is not a day
    (f"CPCB's statement: \"{POOR}\".", True),                                     # today's category
    (f"CPCB's statement for tomorrow: \"{MODERATE}\".", True),
    (f"CPCB's statement for today: \"{POOR}\". CPCB's statement for tomorrow: \"{MODERATE}\".", True),
    (f"CPCB's statement: \"{POOR}\". CPCB's statement for tomorrow: \"{MODERATE}\".", False),   # one without a day
    (f"CPCB's statement for today: \"{MODERATE}\".", False),                      # the wrong day
    (f"CPCB's statement for tomorrow: \"{POOR}\".", False),
])
def test_cpcb_sentence_next_to_todays_measured_and_tomorrows_forecast(end, ok):
    check = check_reply(BOTH + end, delhi())
    assert check.ok is ok, check.reason
    assert ok or "CPCB" in check.reason


def test_a_reply_with_only_tomorrows_forecast_needs_no_day_for_cpcbs_sentence():
    only = "Delhi: tomorrow's forecast is 173 (Moderate). "
    assert check_reply(only + f"CPCB's statement: \"{MODERATE}\".", delhi()).ok
    assert not check_reply(only + f"CPCB's statement: \"{POOR}\".", delhi()).ok


@pytest.mark.parametrize("question, label", [
    ("Delhi AQI?", "CPCB's health statement for tomorrow's forecast (Moderate)"),
    ("Delhi ka AQI batao", "Kal ke forecast (Moderate) ke liye CPCB ka original English statement"),
    ("दिल्ली का AQI बताइए", "कल के अनुमान (मध्यम) के लिए CPCB का मूल अंग्रेज़ी कथन"),
])
def test_the_fixed_answer_says_which_day_its_cpcb_sentence_is_for(question, label):
    lang = detect_language(question)
    text, results = fixed_answer(question, lang, tools())
    assert "274" in text and "173" in text and f"{label}: \"{MODERATE}\"" in text
    assert check_reply(text, results).ok, check_reply(text, results).reason
    assert reply_problems(question, lang, text, results) is None


# ---------------- 3. the city's name, and no code names ----------------
def test_a_reply_must_name_the_city():
    q, good = "What is Delhi's AQI today?", START + f"CPCB's statement: \"{POOR}\"."
    assert answer(q, tools(), say_after("Delhi", good, ["Poor"]), enabled=True).mode == "llm"
    unnamed = answer(q, tools(), say_after("Delhi", good.replace("Delhi: t", "T"), ["Poor"]), enabled=True)
    assert unnamed.mode == "template" and "does not name Delhi" in unnamed.reason
    assert "Delhi" in unnamed.text


def test_code_names_are_refused():
    t = tools()
    results = [t.get_forecast("Lucknow", "today"), t.get_explanation("Lucknow", "today"), t.get_health_guidance("Poor")]
    check = check_reply(Q606, results)
    assert not check.ok and "code name" in check.reason and "recent_aqi" in check.reason


def test_q609_is_now_replaced_by_a_correct_fixed_answer():
    reply = answer("Delhi ka AQI batao", tools(), say_after("Delhi", Q609, ["Moderate"], day=None), enabled=True)
    assert reply.mode == "template" and "made yesterday evening" in reply.reason
    assert "pichhli shaam" not in reply.text and "Delhi, kal (2026-12-29): predicted AQI 173 (Moderate)." in reply.text


def test_daytime_answers_may_still_say_made_yesterday_evening():
    text, results = fixed_answer("What is Delhi's AQI today?", "en", Tools(DictForecastSource(MORNING)))
    assert "made yesterday evening" in text and check_reply(text, results).ok


# ---------------- the judge of the real-LLM check ----------------
@pytest.fixture
def judge(monkeypatch):
    spec = importlib.util.spec_from_file_location("round_judge", ROOT / "scripts" / "assistant_check_gemini_round2.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROUND", "round7")

    def run(text, city="Delhi", day=None, lang="en", kind="forecast"):
        q = {"lang": lang, "kind": kind, "day": day, "need": [city]}
        return module.judge(q, text, EVENING), module.missing(q, text, EVENING)
    run.module = module
    return run


def test_judge_finds_both_q609_errors_in_round_6_too(judge, monkeypatch):
    monkeypatch.setattr(judge.module, "ROUND", "round6")
    problems, _ = judge(Q609, lang="hinglish")
    assert len(problems) == 2
    assert problems[0].startswith("mix-up") and "made yesterday evening" in problems[0]
    assert problems[1].startswith("wrong health text") and "274 (Poor)" in problems[1]


@pytest.mark.parametrize("text, found", [
    (BOTH + f"CPCB's statement: \"{POOR}\".", []),
    (BOTH + f"CPCB's statement for tomorrow: \"{MODERATE}\".", []),
    (BOTH + f"CPCB's statement: \"{MODERATE}\".", ["wrong health"]),
    (BOTH + f"CPCB's statement for today: \"{MODERATE}\".", ["wrong health"]),
    (BOTH + "That forecast was made yesterday evening.", ["mix-up"]),
    ("Delhi: today's measured AQI is 274 (Poor). The forecast for tomorrow is 173 (Moderate), made this evening.", []),
])
def test_judge_on_made_when_and_cpcb_day(judge, text, found):
    problems, _ = judge(text)
    assert [p[:len(f)] for p, f in zip(problems, found)] == found and len(problems) == len(found), problems


def test_judge_wants_the_city_named_and_no_code_names(judge):
    _, miss = judge(Q606, city="Lucknow", day="today", lang="hinglish", kind="explanation")
    assert any("name of Lucknow" in m for m in miss) and any("recent_aqi" in m for m in miss)
    _, miss = judge(START + "Tomorrow's forecast is 173 (Moderate).")
    assert miss == []
