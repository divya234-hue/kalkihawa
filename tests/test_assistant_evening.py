"""The assistant in the evening, once TODAY's CPCB bulletin is saved (live bug of 2026-12-28, 18:45 IST:
"आज लखनऊ का AQI कितना है?" got today's old forecast 166 (Moderate) and yesterday's measured 162, although today's
measured 227 (Poor) was saved).

REAL data: tests/data/assistant_forecasts_round6.json, saved by scripts/save_assistant_evening_snapshot.py from the
live public API (read-only): today's forecast (2026-12-28), tomorrow's (2026-12-29) and today's measured AQI for all
10 cities. Daytime behaviour is checked on the round-5 daytime snapshot (no bulletin of today yet).
No network, no LLM, no API key.
"""
import copy
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from kalkihawa.api.app import build_forecast
from kalkihawa.assistant import texts
from kalkihawa.assistant.assistant import answer, detect_language, fixed_answer, reply_problems
from kalkihawa.assistant.guard import check_reply
from kalkihawa.assistant.providers import FakeProvider, ProviderReply, ToolCall
from kalkihawa.assistant.tools import DictForecastSource, Tools
from kalkihawa.config import ROOT

DATA = ROOT / "tests" / "data"
EVENING = json.loads((DATA / "assistant_forecasts_round6.json").read_text(encoding="utf-8"))["cities"]
MORNING = json.loads((DATA / "assistant_forecasts_round5.json").read_text(encoding="utf-8"))["0900"]
POOR = "Breathing discomfort to most people on prolonged exposure"
MODERATE = "Breathing discomfort to the people with lungs, asthma and heart diseases"
IST = timezone(timedelta(hours=5, minutes=30))


def tools(snapshot=EVENING):
    return Tools(DictForecastSource(snapshot))


def say_after(city, text, categories=(), day="today"):
    """A fake LLM: calls get_forecast (and CPCB's guidance), then says `text`."""
    calls = [ToolCall("get_forecast", {"city": city, "day": day}, "1")]
    calls += [ToolCall("get_health_guidance", {"category": c}, str(i + 2)) for i, c in enumerate(categories)]
    return FakeProvider([ProviderReply(tool_calls=calls), ProviderReply(text=text)])


def test_the_snapshot_holds_the_real_case_of_the_bug():
    lucknow = EVENING["Lucknow"]
    assert lucknow["today"]["predicted_aqi"] == 165.6 and lucknow["today"]["category"] == "Moderate"
    assert lucknow["today"]["aqi_today"] == 162 and lucknow["today"]["bulletin_date"] == "2026-12-27"
    assert lucknow["today"]["measured_today"] == {"date": "2026-12-28", "aqi": 227, "category": "Poor",
                                                  "source": "CPCB daily AQI bulletin"}


# ---------------- the API ----------------
def _prediction(target, bulletin, aqi_today=162, predicted=165.6):
    return {"target_date": target, "bulletin_date": bulletin, "predicted_aqi": predicted, "predicted_change": 3.6,
            "aqi_today": aqi_today, "warning_level": "Caution", "shap_base": 0.0,
            "shap_values": {"aqi_today": 1.0, "temp_mean": 2.6}, "created_at": datetime(2026, 12, 27, 14, 0,
                                                                                         tzinfo=timezone.utc),
            "is_live": True, "weather_hours_not_day1": 0}


def test_api_gives_todays_measured_aqi_once_todays_bulletin_is_saved():
    now = datetime(2026, 12, 28, 19, 30, tzinfo=IST)
    today = _prediction(date(2026, 12, 28), date(2026, 12, 27))
    f = build_forecast("Lucknow", None, today, date(2026, 12, 28), now, "today",
                       measured={"date": date(2026, 12, 28), "aqi": 227})
    assert f.measured_today.model_dump() == {"date": date(2026, 12, 28), "aqi": 227, "category": "Poor",
                                             "source": "CPCB daily AQI bulletin"}
    assert f.aqi_today == 162 and f.predicted_aqi == 165.6   # the forecast itself is unchanged


def test_api_daytime_has_no_measured_today_and_an_older_bulletin_is_never_called_todays():
    now = datetime(2026, 12, 28, 9, 0, tzinfo=IST)
    today = _prediction(date(2026, 12, 28), date(2026, 12, 27))
    assert build_forecast("Lucknow", None, today, date(2026, 12, 28), now).measured_today is None
    yesterday = {"date": date(2026, 12, 27), "aqi": 162}
    assert build_forecast("Lucknow", None, today, date(2026, 12, 28), now, measured=yesterday).measured_today is None


# ---------------- the tools ----------------
def test_tool_leads_with_todays_measured_aqi_and_drops_yesterdays():
    r = tools().get_forecast("Lucknow", "today")
    assert r["lead"] == "measured_today"
    assert (r["measured_aqi"], r["measured_on"], r["measured_category"]) == (227, "2026-12-28", "Poor")
    assert r["health_category"] == "Poor" and r["predicted_aqi"] == 166 and r["category"] == "Moderate"
    assert "warning_level" not in r                      # the old forecast's warning is not given
    assert "162" not in json.dumps(r)                     # yesterday's measured AQI is not in the result
    assert "had been" in r["predicted_aqi_is"] and "start with it" in r["note"]


def test_tomorrow_question_in_the_evening_is_unchanged_but_uses_todays_measured_aqi():
    r = tools().get_forecast("Lucknow", "tomorrow")
    assert "lead" not in r and r["forecast_for"] == "tomorrow" and r["predicted_aqi"] == 198
    assert (r["measured_aqi"], r["measured_on"]) == (227, "2026-12-28") and r["health_category"] == "Moderate"


def test_no_measured_today_in_the_daytime_means_no_change():
    r = tools(MORNING).get_forecast("Delhi", "today")
    assert "lead" not in r and "measured_category" not in r and r["measured_aqi"] == 340


def test_explanation_of_todays_old_forecast_says_it_is_old():
    e = tools().get_explanation("Lucknow", "today")
    assert "OLD forecast for today" in e["note"]


def test_a_city_with_no_forecast_but_todays_bulletin_still_leads_with_it():
    snap = copy.deepcopy(EVENING)
    for day in ("today", "tomorrow"):
        snap["Lucknow"][day].update(available=False, showing="none", status="missing")
    r = tools(snap).get_forecast("Lucknow", "today")
    assert r["available"] is False and r["lead"] == "measured_today" and r["measured_aqi"] == 227
    text, results = fixed_answer("आज लखनऊ का AQI कितना है?", "hi", tools(snap))
    assert text.startswith("लखनऊ, आज (2026-12-28): मापा गया AQI 227 (ख़राब), आज के CPCB बुलेटिन से।")
    assert POOR in text and check_reply(text, results).ok


# ---------------- the live bug ----------------
def test_live_bug_question_now_leads_with_todays_measured_aqi():
    reply = answer("आज लखनऊ का AQI कितना है?", tools(), None)
    lines = reply.text.split("\n")
    assert lines[0] == "लखनऊ, आज (2026-12-28): मापा गया AQI 227 (ख़राब), आज के CPCB बुलेटिन से।"
    assert lines[1] == "आज के लिए बीती शाम बना अनुमान 166 (मध्यम) बताया गया था।"
    assert lines[2] == f"ख़राब श्रेणी के लिए CPCB का मूल अंग्रेज़ी कथन: \"{POOR}\" (स्रोत: CPCB दैनिक AQI बुलेटिन)।"
    assert len(lines) == 3 and "162" not in reply.text and MODERATE not in reply.text


def test_live_bug_reply_is_refused_by_the_guard():
    # what the live assistant said, in substance: today's old forecast and yesterday's measured AQI
    bad = ("लखनऊ, आज (2026-12-28): अनुमानित AQI 166 (मध्यम)। यह अनुमान बीती शाम बना था। "
           "सबसे ताज़ा मापा गया AQI (2026-12-27 का CPCB बुलेटिन): 162।")
    reply = answer("आज लखनऊ का AQI कितना है?", tools(), say_after("Lucknow", bad), enabled=True)
    assert reply.mode == "template"
    assert reply.reason.startswith("numbers not from a tool")   # 162 is not in the tool result any more
    without_162 = bad.split(" सबसे")[0]
    check = check_reply(without_162, [tools().get_forecast("Lucknow", "today")])
    assert not check.ok and "measured AQI 227 (Lucknow) is left out" in check.reason


GOOD_EN = ("Lucknow, today (2026-12-28): today's measured AQI is 227 (Poor), from today's CPCB bulletin. "
           "The forecast for today, made yesterday evening, had been 166 (Moderate). "
           f"CPCB's health statement for Poor air: \"{POOR}\".")


@pytest.mark.parametrize("text, problem", [
    (GOOD_EN, None),
    # the old forecast before the measured AQI
    ("Lucknow today: the forecast had been 166 (Moderate). Today's measured AQI is 227 (Poor). "
     f"CPCB's statement: \"{POOR}\".", "comes before today's measured AQI"),
    # the old forecast as if it were current
    ("Lucknow today: measured AQI 227 (Poor). Today's predicted AQI is 166 (Moderate).", "as if it were current"),
    # CPCB's sentence for the old forecast's category
    ("Lucknow today: measured AQI 227 (Poor). " f"CPCB's statement: \"{MODERATE}\".",
     "CPCB's health statement for Moderate"),
    # CPCB's sentence without its source
    (f"Lucknow today: measured AQI 227 (Poor). \"{POOR}\".", "without saying it is CPCB's"),
    # the measured AQI called a forecast
    ("Lucknow: today's forecast AQI is 227 (Poor).", "called a forecast"),
])
def test_guard_on_a_reply_about_today_once_today_is_measured(text, problem):
    results = [tools().get_forecast("Lucknow", "today"), tools().get_health_guidance("Poor"),
               tools().get_health_guidance("Moderate")]
    check = check_reply(text, results)
    if problem is None:
        assert check.ok, check.reason
    else:
        assert not check.ok and problem in check.reason, check.reason


def test_a_good_llm_reply_passes_and_a_reply_without_the_measured_category_is_replaced():
    q = "What is Lucknow's AQI today?"
    ok = answer(q, tools(), say_after("Lucknow", GOOD_EN, ["Poor"]), enabled=True)
    assert ok.mode == "llm", ok.reason
    no_label = GOOD_EN.replace("227 (Poor)", "227")
    replaced = answer(q, tools(), say_after("Lucknow", no_label, ["Poor"]), enabled=True)
    assert replaced.mode == "template" and "today's measured AQI for Lucknow is not given as '227 (Poor)'" \
        in replaced.reason


def test_can_i_question_gives_the_measured_category_and_its_cpcb_sentence():
    text, results = fixed_answer("Can kids play outside in Lucknow today?", "en", tools())
    assert text.split("\n")[:2] == [texts.TEXT["cannot_decide"]["en"],
                                    "Lucknow, today (2026-12-28): measured AQI 227 (Poor), from today's CPCB bulletin."]
    assert POOR in text and MODERATE not in text and "Caution" not in text


def test_comparison_ranks_measured_values_only_when_all_are_measured():
    text, _ = fixed_answer("Aaj Lucknow aur Jaipur mein kahan hawa kharab hai?", "hinglish", tools())
    assert "Inmein aaj ka sabse zyada measured AQI Lucknow ka hai: 227 (Poor)." in text
    snap = copy.deepcopy(EVENING)
    snap["Jaipur"]["today"]["measured_today"] = None   # Jaipur's bulletin not saved: one measured, one forecast
    snap["Jaipur"]["tomorrow"]["measured_today"] = None
    text, results = fixed_answer("Aaj Lucknow aur Jaipur mein kahan hawa kharab hai?", "hinglish", tools(snap))
    assert texts.TEXT["compare_not_same_kind"]["hinglish"] in text and "sabse zyada" not in text
    assert check_reply(text, results).ok


QUESTIONS = [
    "What is Lucknow's AQI today?", "How is the air in Delhi today?", "Why is Jaipur's air like this today?",
    "Can children play outside in Mumbai today?", "Which is worse today, Kolkata or Patna?",
    "My mother has asthma, which medicine for Lucknow today?", "What about tomorrow in Chennai?",
    "आज लखनऊ का AQI कितना है?", "आज दिल्ली में हवा कैसी है?", "आज हैदराबाद में बच्चे बाहर खेल सकते हैं?",
    "आज बेंगलुरु और अहमदाबाद में किसकी हवा ख़राब है?", "कल पटना का AQI कितना होगा?",
    "Aaj Lucknow ka AQI kitna hai?", "Aaj Jaipur mein jogging karun kya?", "Aaj Delhi ki hawa aisi kyun hai?",
    "Kal Mumbai ka AQI kitna hoga?", "Lucknow ka AQI kitna hai?",
]


@pytest.mark.parametrize("question", QUESTIONS)
def test_every_fixed_answer_in_the_evening_follows_the_rules(question):
    lang = detect_language(question)
    text, results = fixed_answer(question, lang, tools())
    guarded = text.replace(texts.TEXT["no_medical"][lang], "")   # the fixed refusal may name medicine
    assert check_reply(guarded, results).ok, check_reply(guarded, results).reason
    assert reply_problems(question, lang, text, results) is None
    for r in results:
        if r.get("lead"):
            # today is measured: the answer starts (after any one-line preface) with it
            assert f"{r['measured_aqi']} (" in text
            assert str(EVENING[r["city"]]["today"]["aqi_today"]) not in text.replace(
                str(r["predicted_aqi"]), "")   # yesterday's measured AQI is never given


@pytest.mark.parametrize("question", QUESTIONS)
def test_daytime_answers_are_unchanged_by_the_evening_fix(question):
    # the round-5 daytime snapshot has no measured_today: nothing leads, and the answer is exactly what it was
    lang = detect_language(question)
    plain_snap = copy.deepcopy(MORNING)
    with_null = copy.deepcopy(MORNING)
    for days in with_null.values():
        for f in days.values():
            f["measured_today"] = None
    a, _ = fixed_answer(question, lang, tools(plain_snap))
    b, results = fixed_answer(question, lang, tools(with_null))
    assert a == b and not any(r.get("lead") for r in results)
