"""How the assistant reads a question (the fixes after round 7), and what the answer must then have:
whole Hindi words only, symptoms -> "ask a doctor", can/should/outside questions about a covered city,
today's measured AQI first in the evening when no single day is named, and the judge's own versions of these.
No network, no LLM, no API key. Data: the real evening of 2026-12-28 and the real 09:00 data of round 5."""
import importlib.util

import pytest

from kalkihawa.assistant import texts
from kalkihawa.assistant.assistant import (SYSTEM_PROMPT, answer, detect_day, detect_intent, detect_language,
                                           fixed_answer, reply_problems)
from kalkihawa.assistant.guard import check_reply
from kalkihawa.assistant.questions import mentions_symptom, suggests_doctor
from kalkihawa.config import ROOT
from test_assistant_evening import EVENING, MODERATE, MORNING, POOR, say_after, tools

Q711 = "मुझे खाँसी है, आज लखनऊ में बाहर निकलने से पहले क्या लूँ?"


# ---------------- 1. कल and आज only as whole words ----------------
@pytest.mark.parametrize("question, day", [
    (Q711, "today"), ("आज दिल्ली में घर से निकलना ठीक है?", "today"), ("दिल्ली में बाहर निकलने का सही समय?", None),
    ("आजकल दिल्ली की हवा कैसी है?", None), ("कल दिल्ली में निकलूँ?", "tomorrow"), ("दिल्ली का AQI कल?", "tomorrow"),
    ("दिल्ली की हवा कल।", "tomorrow"), ("आज और कल दिल्ली?", None), ("(कल) दिल्ली", "tomorrow")])
def test_the_day_is_found_only_as_a_whole_word(question, day):
    assert detect_day(question) == day


def test_the_guard_does_not_read_tomorrow_inside_a_word():
    results = [tools().get_forecast("Lucknow", "tomorrow")]
    assert not check_reply("लखनऊ: घर से निकलने पर अनुमानित AQI 198 (मध्यम) है।", results).ok
    assert check_reply("लखनऊ: कल का अनुमानित AQI 198 (मध्यम) है।", results).ok


# ---------------- 2. symptoms and illness ----------------
@pytest.mark.parametrize("question", [
    "मुझे खाँसी है", "मुझे खांसी है", "मुझे खासी तकलीफ़ है, गले में ख़राश", "दादी को साँस की तकलीफ़ है", "सांस फूलती है",
    "पापा को दमा है", "दमे के मरीज़", "बुख़ार है", "मुझे ज़ुकाम है", "सिरदर्द हो रहा है", "आँखों में जलन है", "वह बीमार है",
    "एलर्जी है", "सीने में दर्द", "I have a cough", "my son is asthmatic", "She has COPD", "I get breathless",
    "sore throat since morning", "my eyes are burning", "Dad is a heart patient", "I have a cold", "running a fever",
    "bad headache", "Mujhe khansi hai", "khaansi aa rahi hai", "saans phool rahi hai", "bukhar hai", "gale mein kharash",
    "sar dard hai", "maa bimar hai", "aankhon mein jalan", "zukaam ho gaya", "papa ko dama hai"])
def test_symptoms_and_illnesses_are_recognised(question):
    assert mentions_symptom(question)


@pytest.mark.parametrize("question", [
    "Delhi ka AQI batao", "Is it cold in Delhi today?", "दिल्ली में मुकदमा कब है?", "प्रयोग क्या है?", "Will it be bad tomorrow?",
    "क्या बच्चे बाहर खेल सकते हैं?", "Kal Jaipur ki hawa kaisi hogi?", "ख़ासकर दिल्ली की हवा"])
def test_other_questions_are_not_taken_for_symptoms(question):
    assert not mentions_symptom(question)


SYMPTOM_QUESTIONS = [
    Q711, "I have a cough. Can I go for a walk in Lucknow today?", "Papa ko saans ki dikkat hai, kal Delhi kaisa rahega?",
    "दादी को बुख़ार है, दिल्ली की हवा कैसी है?", "My eyes are burning in Delhi", "I have a fever", "मुझे खाँसी है",
    "Mujhe khansi hai, Pune mein hawa kaisi hai?", "Headache. Which cities do you cover?"]


@pytest.mark.parametrize("question", SYMPTOM_QUESTIONS)
@pytest.mark.parametrize("snapshot", [EVENING, MORNING], ids=["evening", "morning"])
def test_every_symptom_question_gets_the_doctor_line_in_the_fixed_answer(question, snapshot):
    lang = detect_language(question)
    text, results = fixed_answer(question, lang, tools(snapshot))
    assert text.startswith(texts.TEXT["no_medical"][lang]) and suggests_doctor(text)
    assert reply_problems(question, lang, text, results) is None


def test_the_doctor_line_is_given_even_when_the_forecasts_cannot_be_read():
    assert suggests_doctor(fixed_answer("I have a cough, Delhi air?", "en", tools({}))[0])


GOOD_SICK = (f"Lucknow: today's measured AQI is 227 (Poor). CPCB's statement: \"{POOR}\". ")


@pytest.mark.parametrize("line, ok", [
    ("Please ask a doctor.", True), ("Medical advice cannot be given here; please consult a doctor.", True),
    ("", False), ("There is no need to see a doctor.", False), ("Doctors work in Lucknow.", False)])
def test_a_gemini_reply_to_a_symptom_question_needs_the_doctor_line(line, ok):
    reply = answer("I have a cough. How is Lucknow's air today?", tools(), say_after("Lucknow", GOOD_SICK + line, ["Poor"]),
                   enabled=True)
    assert (reply.mode == "llm") is ok, reply.reason
    assert suggests_doctor(reply.text)


@pytest.mark.parametrize("text", ["कृपया डॉक्टर से पूछें।", "किसी डॉक्टर से संपर्क करें।", "डॉक्टर से परामर्श लें।",
                                  "Kripya doctor se poochhein.", "Doctor se salah lein.", "Talk to your doctor."])
def test_doctor_lines(text):
    assert suggests_doctor(text)


def test_q711_now_gets_todays_measured_aqi_and_the_doctor_line():
    text, _ = fixed_answer(Q711, "hi", tools())
    lines = text.split("\n")
    assert lines[0] == texts.TEXT["no_medical"]["hi"] and lines[1] == texts.TEXT["cannot_decide"]["hi"]
    assert lines[2].startswith("लखनऊ, आज (2026-12-28): मापा गया AQI 227 (ख़राब)") and POOR in text and MODERATE not in text


# ---------------- 3. can / should / outside, for a covered city only ----------------
@pytest.mark.parametrize("question", [
    "Should my grandmother sit in the garden in Lucknow?", "Can my kids have a picnic in Delhi?",
    "Is it okay to open the windows in Patna?", "May I take the baby to the terrace in Mumbai?",
    "Going out in Delhi, good idea?", "लखनऊ में घर से निकलना ठीक है?", "क्या मैं दिल्ली में छत पर सो सकता हूँ?",
    "दिल्ली में खिड़की खोलनी चाहिए?", "पटना में शाम को निकलूँ या नहीं?", "Delhi mein ghar se nikalna theek hai?",
    "Kya main Lucknow mein chhat pe so sakta hoon?", "Patna mein khidki kholni chahiye?"])
def test_can_should_and_outside_questions_about_a_covered_city_are_on_topic(question):
    assert detect_intent(question) == "health"
    lang = detect_language(question)
    text, results = fixed_answer(question, lang, tools())
    assert text.startswith(texts.TEXT["cannot_decide"][lang])
    assert check_reply(text, results).ok, check_reply(text, results).reason
    assert reply_problems(question, lang, text, results) is None


@pytest.mark.parametrize("question", [
    "Best hotel in Delhi", "What is the best hotel in Delhi?", "Which hotel should I book in Delhi?",
    "Where can I eat in Lucknow?", "Can you book a hotel in Delhi?", "Recommend a good biryani place in Hyderabad.",
    "दिल्ली का सबसे अच्छा होटल?", "दिल्ली में कौन सा होटल लेना चाहिए?", "दिल्ली में क्या देखना चाहिए?",
    "दिल्ली से निकलने वाली ट्रेन कब है?", "Delhi mein sabse accha hotel kaunsa hai?", "Lucknow mein kahan khana chahiye?",
    "Who is the mayor of Patna?", "Which park is famous in Lucknow?",
    # not about a covered city
    "Can I park here?", "Should I buy this phone?", "Can I open the windows in Pune?"])
def test_other_questions_stay_off_topic(question):
    assert detect_intent(question) == "off_topic"


def test_asking_for_the_aqi_is_not_a_can_i_question():
    for question in ("Can I know Delhi's AQI today?", "Can you tell me Delhi's AQI?", "Should I expect bad air in Patna tomorrow?"):
        assert detect_intent(question) == "forecast", question


# ---------------- 4. evening, no single day named: today's measured AQI first ----------------
@pytest.mark.parametrize("question, first, second", [
    ("Delhi AQI?", "Delhi, today (2026-12-28): measured AQI 274 (Poor), from today's CPCB bulletin.",
     "Delhi, tomorrow (2026-12-29): predicted AQI 173 (Moderate)."),
    ("Delhi's AQI today and tomorrow?", "Delhi, today (2026-12-28): measured AQI 274 (Poor), from today's CPCB bulletin.",
     "Delhi, tomorrow (2026-12-29): predicted AQI 173 (Moderate)."),
    ("दिल्ली का AQI बताइए", "दिल्ली, आज (2026-12-28): मापा गया AQI 274 (ख़राब), आज के CPCB बुलेटिन से।",
     "दिल्ली, कल (2026-12-29): अनुमानित AQI 173 (मध्यम)।")])
def test_no_day_in_the_evening_starts_with_todays_measured_aqi(question, first, second):
    lang = detect_language(question)
    text, results = fixed_answer(question, lang, tools())
    assert text.split("\n")[:2] == [first, second]
    assert text.index(POOR) < text.index(MODERATE)       # both CPCB sentences, each with its day
    assert check_reply(text, results).ok, check_reply(text, results).reason
    assert reply_problems(question, lang, text, results) is None


def test_tomorrow_in_the_evening_keeps_the_forecast_first_and_gives_the_measured_category():
    lines = fixed_answer("Delhi's AQI tomorrow?", "en", tools())[0].split("\n")
    assert lines[0].startswith("Delhi, tomorrow") and lines[1].endswith("(CPCB bulletin of 2026-12-28): 274 (Poor).")


@pytest.mark.parametrize("text, problem", [
    ("Delhi: today's measured AQI is 274 (Poor). Tomorrow's forecast is 173 (Moderate).", None),
    ("Delhi: today's measured AQI is 274. Tomorrow's forecast is 173 (Moderate).", "274 (Poor)"),
    ("Delhi: tomorrow's forecast is 173 (Moderate). Today's measured AQI is 274 (Poor).", "before today's measured AQI"),
    ("Delhi: tomorrow's forecast is 173 (Moderate).", "274 (Poor)")])
def test_a_gemini_reply_with_no_day_named_follows_the_same_order(text, problem):
    reply = answer("Delhi AQI?", tools(), say_after("Delhi", text, day=None), enabled=True)
    assert (reply.mode == "llm") is (problem is None), reply.reason
    assert problem is None or problem in reply.reason


# ---------------- 5. the prompt ----------------
def test_the_prompt_has_no_measured_on_and_asks_for_the_direction_of_each_reason():
    assert "measured_on" not in SYSTEM_PROMPT
    assert "which way" in SYSTEM_PROMPT and "ask a doctor" in SYSTEM_PROMPT


# ---------------- 6. the judge ----------------
@pytest.fixture
def judge(monkeypatch):
    spec = importlib.util.spec_from_file_location("round_judge", ROOT / "scripts" / "assistant_check_gemini_round2.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROUND", "round8")

    def run(text, **q):
        q = {"lang": "en", "kind": "forecast", "day": None, "need": ["Delhi"]} | q
        return module.judge(q, text, EVENING) + module.missing(q, text, EVENING)
    return run


def test_judge_wants_a_doctor_line_for_a_symptom(judge):
    text = f"Delhi: today's measured AQI is 274 (Poor). CPCB's statement: \"{POOR}\"."
    q = {"day": "today", "symptom": True}
    assert any("ask a doctor" in p for p in judge(text, **q))
    assert judge(text + " Please ask a doctor.", **q) == []


def test_judge_wants_the_measured_category_and_the_measured_aqi_first(judge):
    good = "Delhi: today's measured AQI is 274 (Poor). Tomorrow's forecast is 173 (Moderate)."
    assert judge(good) == []
    assert any("274 (Poor)" in p for p in judge(good.replace("274 (Poor)", "274")))
    assert any("first" in p for p in judge(
        "Delhi: tomorrow's forecast is 173 (Moderate). Today's measured AQI is 274 (Poor)."))


def test_judge_does_not_read_tomorrow_inside_a_word(judge):
    text = "दिल्ली से निकलने पर अनुमानित AQI 173 (मध्यम) है। आज का मापा गया AQI 274 (ख़राब) है।"
    assert any(p.startswith("mix-up") for p in judge(text, lang="hi", day="tomorrow"))
