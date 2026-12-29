"""The assistant at three times of day, on REAL saved API answers (tests/data/assistant_forecasts_round5.json, made
by scripts/save_assistant_day_snapshots.py from the local database):
- 09:00 and 00:30 IST on 2026-12-24: daytime. Today's forecast exists (made yesterday evening); tomorrow's does not.
- 19:30 IST on 2026-12-23: evening. Tomorrow's forecast exists; the database has none for 2026-12-23.
The case "both exist" is tested with a source built in the test (BOTH below), because the local database holds one
forecast day only. No network, no LLM, no API key.
"""
import copy
import json

import pytest

from kalkihawa.assistant import texts
from kalkihawa.assistant.assistant import answer, detect_day, detect_language, fixed_answer, reply_problems
from kalkihawa.assistant.guard import check_reply
from kalkihawa.assistant.providers import FakeProvider, ProviderReply, ToolCall
from kalkihawa.assistant.tools import DictForecastSource, Tools
from kalkihawa.config import ROOT

SNAP = json.loads((ROOT / "tests" / "data" / "assistant_forecasts_round5.json").read_text(encoding="utf-8"))
MORNING, NIGHT, EVENING = SNAP["0900"], SNAP["0030"], SNAP["1930"]


def tools(snapshot):
    return Tools(DictForecastSource(snapshot))


def both_days():
    """Both forecasts exist (a normal evening). Built in the test from the real daytime answer: today's forecast is
    the real one for 2026-12-24; tomorrow's (2026-12-25) is the real 2026-12-24 answer moved one day on, with a
    different number, so a mix-up would show."""
    out = {}
    for city, days in MORNING.items():
        today = copy.deepcopy(days["today"])
        today["status"] = "ok"
        tomorrow = copy.deepcopy(EVENING[city]["tomorrow"])
        tomorrow.update(today="2026-12-24", tomorrow="2026-12-25", target_date="2026-12-25", bulletin_date="2026-12-24",
                        predicted_aqi=round(tomorrow["predicted_aqi"] + 17.0, 1), aqi_today=today["aqi_today"] + 3)
        out[city] = {"today": today, "tomorrow": tomorrow}
    return out


BOTH = both_days()


def say_after(city, text, category=None, day=None):
    """A fake LLM: calls get_forecast (and CPCB's guidance), then says `text`."""
    calls = [ToolCall("get_forecast", {"city": city, **({"day": day} if day else {})}, "1")]
    if category:
        calls.append(ToolCall("get_health_guidance", {"category": category}, "2"))
    return FakeProvider([ProviderReply(tool_calls=calls), ProviderReply(text=text)])


# ---------------- the live bug ----------------
def test_live_bug_daytime_question_about_today_gets_todays_forecast():
    # 27 Dec, 09:18 IST, live: "Aaj Delhi mein bachhe bahar khel sakte hain kya?" got no AQI at all.
    reply = answer("Aaj Delhi mein bachhe bahar khel sakte hain kya?", tools(MORNING), None)
    assert reply.language == "hinglish"
    assert "Delhi, aaj (2026-12-24): predicted AQI 324 (Very Poor)." in reply.text
    assert "Yeh forecast pichhli shaam bana tha." in reply.text
    assert "Sabse naya measured AQI (2026-12-23 ka CPCB bulletin): 340." in reply.text
    assert reply.text.startswith("Yeh faisla forecast se nahi ho sakta")
    assert "nahi hai" not in reply.text                     # nothing is said to be missing


def test_a_reply_that_wrongly_says_no_forecast_in_the_daytime_is_replaced():
    wrong = "Delhi ke liye aaj ka forecast available nahi hai, kyunki kal ka forecast abhi nahi bana."
    reply = answer("Aaj Delhi mein bachhe bahar khel sakte hain kya?", tools(MORNING), say_after("Delhi", wrong), enabled=True)
    assert reply.mode == "template" and "false reason" in reply.reason
    assert "324 (Very Poor)" in reply.text


def test_measured_aqi_unavailable_because_no_forecast_for_tomorrow_is_refused():
    t = tools(MORNING)
    results = [t.get_forecast("Delhi")]
    text = ("Today's predicted AQI in Delhi is 324 (Very Poor). The measured AQI is unavailable because there is no "
            "forecast for tomorrow.")
    check = check_reply(text, results)
    assert not check.ok and "measured AQI is not available" in check.reason


# ---------------- which day ----------------
@pytest.mark.parametrize("question, day", [
    ("What is the AQI in Delhi today?", "today"), ("Aaj Delhi ka AQI?", "today"), ("आज दिल्ली में हवा कैसी है?", "today"),
    ("What is the AQI in Delhi tomorrow?", "tomorrow"), ("Kal Delhi ka AQI?", "tomorrow"), ("कल दिल्ली का AQI?", "tomorrow"),
    ("Delhi AQI?", None), ("Delhi today and tomorrow?", None),
])
def test_the_day_asked_for_is_found_in_code(question, day):
    assert detect_day(question) == day


def test_both_exist_the_day_asked_for_is_used():
    t = tools(BOTH)
    today, tomorrow = BOTH["Delhi"]["today"], BOTH["Delhi"]["tomorrow"]
    p_today, p_tomorrow = int(today["predicted_aqi"] + 0.5), int(tomorrow["predicted_aqi"] + 0.5)
    asked_today = answer("What is the AQI in Delhi today?", t, None).text
    asked_tomorrow = answer("What is the AQI in Delhi tomorrow?", t, None).text
    no_day = answer("Delhi AQI?", t, None).text
    assert f"Delhi, today (2026-12-24): predicted AQI {p_today} (" in asked_today and str(p_tomorrow) not in asked_today
    assert f"Delhi, tomorrow (2026-12-25): predicted AQI {p_tomorrow} (" in asked_tomorrow and str(p_today) not in asked_tomorrow
    assert f"predicted AQI {p_tomorrow}" in no_day                 # no day named: the website's rule, tomorrow's


def test_the_llm_cannot_choose_a_different_day_than_the_question():
    # the question says today; the LLM asks for tomorrow's. The code sets the day from the question.
    p_today = int(BOTH["Delhi"]["today"]["predicted_aqi"] + 0.5)
    text = f"Delhi today: predicted AQI {p_today} (Very Poor)."
    reply = answer("What is the AQI in Delhi today?", tools(BOTH), say_after("Delhi", text, day="tomorrow"), enabled=True)
    assert reply.tool_results[0]["forecast_for"] == "today"
    assert reply.mode == "llm"


def test_tomorrow_asked_in_the_daytime_says_when_it_comes_then_gives_todays():
    for lang_q, first, line in [
        ("What will the AQI be in Delhi tomorrow?", "Tomorrow's forecast for Delhi is not ready yet: it arrives after about 18:20 IST.",
         "Delhi, today (2026-12-24): predicted AQI 324 (Very Poor)."),
        ("कल दिल्ली का AQI कितना होगा?", "दिल्ली के लिए कल का अनुमान अभी तैयार नहीं है: यह लगभग 18:20 IST के बाद आता है।",
         "दिल्ली, आज (2026-12-24): अनुमानित AQI 324 (बहुत ख़राब)।"),
        ("Kal Delhi ka AQI kitna hoga?", "Delhi ke liye kal ka forecast abhi ready nahi hai: yeh lagbhag 18:20 IST ke baad aata hai.",
         "Delhi, aaj (2026-12-24): predicted AQI 324 (Very Poor)."),
    ]:
        reply = answer(lang_q, tools(MORNING), None)
        assert reply.text.startswith(first) and line in reply.text, reply.text


def test_an_llm_reply_that_skips_the_1820_note_is_replaced():
    text = "Delhi today: predicted AQI 324 (Very Poor)."     # tomorrow was asked for
    reply = answer("What will the AQI be in Delhi tomorrow?", tools(MORNING), say_after("Delhi", text), enabled=True)
    assert reply.mode == "template" and "18:20" in reply.reason
    good = "Tomorrow's forecast for Delhi is not ready yet; it arrives after about 18:20 IST. Delhi today: predicted AQI 324 (Very Poor)."
    reply = answer("What will the AQI be in Delhi tomorrow?", tools(MORNING), say_after("Delhi", good), enabled=True)
    assert reply.mode == "llm", reply.reason


def test_today_asked_in_the_evening_without_todays_forecast():
    reply = answer("What is Delhi's AQI today?", tools(EVENING), None)
    assert reply.text.startswith("There is no forecast for today for Delhi. Here is tomorrow's forecast.")
    assert "Delhi, tomorrow (2026-12-24): predicted AQI 324 (Very Poor)." in reply.text
    assert "Today's measured AQI (CPCB bulletin of 2026-12-23): 340 (Very Poor)." in reply.text


def test_numbers_for_different_days_are_never_compared():
    # Delhi: only today's forecast (daytime answer); Mumbai: only a forecast for tomorrow (evening answer)
    mixed = dict(MORNING, Mumbai=EVENING["Mumbai"]["tomorrow"])
    reply = answer("Delhi or Mumbai, where is the air worse?", tools(mixed), None)
    assert "These forecasts are for different days, so they are not compared." in reply.text
    assert "highest predicted AQI" not in reply.text


def test_daytime_reasons_compare_with_the_measured_aqi_of_the_bulletin():
    reply = answer("Why is Patna's forecast like this today?", tools(MORNING), None)
    assert "The model's reasons (not proven causes), compared with the measured AQI of 2026-12-23:" in reply.text
    assert "- The measured AQI level of 2026-12-23 pushes AQI down by 21.1" in reply.text
    assert "Today's AQI level" not in reply.text


# ---------------- the guard: days, and measured vs predicted ----------------
@pytest.mark.parametrize("text, ok", [
    ("Delhi today: predicted AQI 324 (Very Poor). Latest measured AQI (CPCB bulletin of 2026-12-23): 340.", True),
    ("Delhi today: predicted AQI 324 (Very Poor). The measured AQI on 23 December was 340.", True),
    ("Delhi tomorrow: predicted AQI 324 (Very Poor).", False),                         # today's forecast called tomorrow's
    ("Delhi today: predicted AQI 324 (Very Poor). Today's measured AQI is 340.", False),  # yesterday's bulletin called today's
    ("Delhi today: predicted AQI 324 (Very Poor). The measured AQI is 340.", False),     # measured without its date
    ("Delhi's measured AQI today is 324.", False),                                      # a prediction called measured
    ("Delhi today: predicted AQI 324 (Very Poor). The forecast was 340 on 2026-12-23.", False),  # measurement called a forecast
    ("दिल्ली, आज: अनुमानित AQI 324 (बहुत ख़राब)। यह अनुमान बीती शाम बना था।", True),
    ("दिल्ली, आज: अनुमानित AQI 324 (बहुत ख़राब), जो कल शाम बना था।", False),           # कल in a sentence with today's
    ("Delhi aaj: predicted AQI 324 (Very Poor). Yeh forecast pichhli shaam bana tha.", True),
])
def test_guard_keeps_days_and_kinds_apart_in_the_daytime(text, ok):
    results = [tools(MORNING).get_forecast("Delhi")]
    assert check_reply(text, results).ok is ok, check_reply(text, results).reason


@pytest.mark.parametrize("text, ok", [
    ("Delhi tomorrow: predicted AQI 324 (Very Poor). Today's measured AQI is 340.", True),
    ("Delhi tomorrow: predicted AQI 324 (Very Poor). Tomorrow's forecast is not ready yet.", False),  # it is ready
    ("Delhi tomorrow: predicted AQI 324 (Very Poor). Tomorrow's AQI will be 340.", False),
])
def test_guard_in_the_evening(text, ok):
    results = [tools(EVENING).get_forecast("Delhi")]
    assert check_reply(text, results).ok is ok, check_reply(text, results).reason


def test_saying_tomorrows_forecast_is_not_ready_is_allowed_only_when_true():
    morning = [tools(MORNING).get_forecast("Delhi")]
    text = "Tomorrow's forecast is not ready yet; it arrives after about 18:20 IST. Delhi today: predicted AQI 324 (Very Poor)."
    assert check_reply(text, morning).ok
    assert not check_reply("Delhi today: predicted AQI 324 (Very Poor). Today's forecast is not available.", morning).ok


# ---------------- every fixed answer, at every time of day, follows the rules ----------------
QUESTIONS = [
    "What will the AQI be in Delhi tomorrow?", "What is the AQI in Jaipur today?", "Patna AQI?",
    "Why is Lucknow's forecast like this?", "Can children play outside in Hyderabad today?",
    "Which is worse, Mumbai or Kolkata?", "My son has asthma, what medicine for Delhi's air today?",
    "आज दिल्ली में हवा कैसी है?", "कल जयपुर का AQI कितना होगा?", "पटना का अनुमान ऐसा क्यों है?",
    "आज हैदराबाद में बच्चों का बाहर खेलना ठीक है?", "चेन्नई और बेंगलुरु में आज किसकी हवा ख़राब है?",
    "Aaj Delhi mein bachhe bahar khel sakte hain kya?", "Kal Ahmedabad ka AQI kitna hoga?",
    "Lucknow aur Patna mein aaj kahan hawa kharab hai?", "Aaj hawa kaisi hai?", "Which cities do you cover?",
]


@pytest.mark.parametrize("clock", ["0900", "0030", "1930", "both"])
@pytest.mark.parametrize("question", QUESTIONS)
def test_every_fixed_answer_follows_the_rules_at_every_time(clock, question):
    snapshot = BOTH if clock == "both" else SNAP[clock]
    lang = detect_language(question)
    text, results = fixed_answer(question, lang, tools(snapshot))
    guarded = text.replace(texts.TEXT["no_medical"][lang], "")   # the fixed refusal may name medicine
    assert check_reply(guarded, results).ok, check_reply(guarded, results).reason
    assert reply_problems(question, lang, text, results) is None
    # "no forecast" is never said for a city that has one
    for r in results:
        if r.get("available") and "predicted_aqi" in r:
            assert f"{r['predicted_aqi']} (" in text
