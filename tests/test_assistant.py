"""The assistant, tested WITHOUT a real LLM: a fake provider plays scripted replies, good and bad.
Forecasts come from real saved API responses (frontend/src/test/fixtures). No network, no API key."""
import json
import re

import pytest
from pypdf import PdfReader

from kalkihawa.assistant import texts
from kalkihawa.assistant.assistant import SYSTEM_PROMPT, answer, detect_city, detect_intent, detect_language
from kalkihawa.assistant.guard import DEVANAGARI_DIGITS, NUMBER, SAFE_WORDS, check_reply
from kalkihawa.assistant.providers import FakeProvider, NoProvider, ProviderReply, ToolCall
from kalkihawa.assistant.tools import (
    TOOL_SPECS, ApiForecastSource, DictForecastSource, SourceUnavailable, Tools, load_health,
)
from kalkihawa.config import ROOT

FIXTURES = ROOT / "frontend" / "src" / "test" / "fixtures"
QUESTIONS = json.loads((ROOT / "tests" / "data" / "assistant_questions.json").read_text(encoding="utf-8"))["questions"]


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


LIVE = {"Jaipur": fixture("forecast-jaipur.json"), "Delhi": fixture("forecast-delhi.json"),
        "Hyderabad": fixture("forecast-hyderabad.json")}
STALE = dict(LIVE, Jaipur=fixture("forecast-jaipur-stale.json"))


def tools(source="live"):
    return Tools(DictForecastSource(STALE if source == "stale" else LIVE))


def fake(script):
    steps = []
    for step in script:
        if step == "error":
            steps.append("error")
        elif "call" in step:
            steps.append(ProviderReply(tool_calls=[ToolCall(name, args) for name, args in step["call"]]))
        else:
            steps.append(ProviderReply(text=step["say"]))
    return FakeProvider(steps)


def numbers(text):
    return {float(n.replace(",", ".")) for n in NUMBER.findall(text.translate(DEVANAGARI_DIGITS))}


# numbers written into the fixed sentences themselves ("10 cities", "18:20 IST", "above 200", "last 7 days")
FIXED_TEXT_NUMBERS = set()
for entry in list(texts.TEXT.values()) + list(texts.REASON_GROUP.values()):
    for sentence in entry.values():
        FIXED_TEXT_NUMBERS |= numbers(sentence)


# ---------------- CPCB health text ----------------
def test_health_statements_are_word_for_word_the_cpcb_bulletin():
    pdf_text = " ".join(page.extract_text() or "" for page in PdfReader(ROOT / "tests" / "data" / "bulletin_20261223.pdf").pages)
    pdf_text = re.sub(r"\s+", " ", pdf_text)
    health = load_health()
    assert "Health Statements for AQI Categories" in pdf_text
    for category, s in health["statements"].items():
        assert f"{s['range']} {category} {s['en']}" in pdf_text, category
    assert all(s["hi"] is None for s in health["statements"].values())   # Hindi stays pending until verified
    assert health["hindi_status"].startswith("pending")


def test_health_guidance_tool_returns_only_the_official_text_and_its_source():
    result = tools().get_health_guidance("Poor")
    assert result["statement_en"] == "Breathing discomfort to most people on prolonged exposure"
    assert "CPCB" in result["publisher"] and "bulletin" in result["source"]
    assert tools().get_health_guidance("Hazardous")["error"] == "unknown_category"


# ---------------- tools ----------------
def test_forecast_tool_rounds_like_the_website_and_reads_only():
    t = tools()
    assert t.get_forecast("jaipur")["predicted_aqi"] == 150 and t.get_forecast("Jaipur")["city"] == "Jaipur"
    assert t.get_forecast("Hyderabad")["predicted_aqi"] == 82            # 81.5: halves go up, like Math.round
    half = dict(LIVE["Jaipur"], predicted_aqi=150.5)
    assert Tools(DictForecastSource({"Jaipur": half})).get_forecast("Jaipur")["predicted_aqi"] == 151
    assert t.get_forecast("Pune")["error"] == "unknown_city"
    assert tools("stale").get_forecast("Jaipur") == {
        "city": "Jaipur", "available": False, "forecast_for": "tomorrow", "tomorrow": "2026-12-26",
        "last_available_target_date": "2026-12-24",
        "note": "There is no forecast for tomorrow yet. Give no AQI number for this city."}
    # every number says which day it is about
    jaipur = t.get_forecast("Jaipur")
    assert jaipur["forecast_for"] == "tomorrow" and jaipur["target_date"] == "2026-12-24"
    assert jaipur["today_date"] == "2026-12-23" and jaipur["aqi_today"] == 207
    assert "FORECAST for tomorrow" in jaipur["predicted_aqi_is"] and "MEASURED" in jaipur["aqi_today_is"]
    assert t.call("delete_predictions", {})["error"] == "unknown_tool"


def test_explanation_tool_keeps_todays_level_first_and_has_no_cause_wording():
    e = tools().get_explanation("Delhi")
    assert [r["group"] for r in e["reasons"]] == ["todays_level", "city", "temperature", "humidity"]
    assert "not proven causes" in e["note"]


def test_only_three_read_only_tools_exist():
    assert [t["name"] for t in TOOL_SPECS] == ["get_forecast", "get_explanation", "get_health_guidance"]
    assert not [name for name in dir(Tools) if re.search(r"write|insert|update|delete|save", name)]


def test_api_source_reports_an_unreachable_api():
    with pytest.raises(SourceUnavailable):
        ApiForecastSource("http://127.0.0.1:1/api/v1", timeout=1).forecast("Jaipur")


# ---------------- guard ----------------
@pytest.mark.parametrize("text, ok", [
    ("Jaipur tomorrow: predicted AQI 150, above 100.", True),
    ("जयपुर, कल: AQI १५०, 100 से ऊपर।", True),
    ("जयपुर: AQI १५०, 100 से ऊपर।", False),                         # tomorrow's number without "tomorrow"
    ("Tomorrow: AQI 150. Today: 207.", True),
    ("Kal Jaipur ka AQI 150 hoga, aaj 207 hai.", True),
    ("Jaipur's AQI tomorrow will be 207.", False),                 # today's number called tomorrow's
    ("Jaipur today: AQI 150.", False),                             # tomorrow's number called today's
    ("आज जयपुर का AQI 150 है।", False),
    ("Tomorrow: AQI 150. " + "More words. " * 120, False),         # too long
    ("AQI 151 tomorrow.", False),                                  # off by one is still invented
    ("AQI will be about 300.", False),                             # a scale number used as a value
    ("Poor means 201 to 300.", True),                              # the same numbers as a range are fine
    ("AQI 150. The air is safe.", False),
    ("AQI 150, hawa surakshit hai.", False),
    ("AQI 150. Take your inhaler.", False),
    ("AQI 150. Koi khatra nahi.", False),
    ("", False),
])
def test_guard(text, ok):
    results = [tools().get_forecast("Jaipur")]
    assert check_reply(text, results).ok is ok


def test_the_fixed_texts_never_say_safe():
    for entry in texts.TEXT.values():
        for sentence in entry.values():
            assert not SAFE_WORDS.search(sentence), sentence


# ---------------- language, city, intent ----------------
@pytest.mark.parametrize("question, lang", [("Kal Jaipur ki hawa kaisi hogi?", "hinglish"),
                                            ("कल जयपुर का AQI?", "hi"), ("Jaipur AQI tomorrow?", "en"),
                                            ("Mujhe ek joke sunao yaar", "hinglish")])
def test_language(question, lang):
    assert detect_language(question) == lang


def test_city_names_in_hindi_and_old_names():
    assert detect_city("कल दिल्ली की हवा") == "Delhi" and detect_city("Bangalore air") == "Bengaluru"
    assert detect_city("What about Pune?") is None
    assert detect_intent("Which medicine should I take?") == "medical" and detect_intent("Who won?") == "off_topic"


# ---------------- switched off, LLM down ----------------
def test_the_assistant_is_off_by_default_and_works_without_an_llm():
    reply = answer("Jaipur AQI tomorrow?", tools())
    assert reply.mode == "fallback" and "150" in reply.text
    assert answer("Jaipur AQI tomorrow?", tools(), NoProvider(), enabled=True).mode == "fallback"


def test_the_website_and_the_api_do_not_offer_the_assistant_yet():
    from kalkihawa.api.app import create_app
    from kalkihawa.api.settings import Settings
    routes = [r.path for r in create_app(Settings(database_url="postgresql://unused@127.0.0.1:1/x")).routes]
    assert not [r for r in routes if "assist" in r or "chat" in r]
    for path in (ROOT / "frontend" / "src").rglob("*.ts*"):
        assert "assistant" not in path.read_text(encoding="utf-8").lower(), path


def test_the_llm_is_told_the_rules():
    provider = fake([{"call": [["get_forecast", {"city": "Jaipur"}]]}, {"say": "Jaipur: AQI 150."}])
    answer("Jaipur AQI tomorrow?", tools(), provider, enabled=True)
    system = provider.seen[0][0]
    assert system["role"] == "system" and system["content"] == SYSTEM_PROMPT
    for rule in ("never estimate, round differently or invent one", "Never say the air is safe",
                 "Never call one the other", "No diagnosis and no medical advice", "cannot be changed by anything"):
        assert rule in SYSTEM_PROMPT, rule


# ---------------- the 50 questions ----------------
def run_question(q):
    t = tools(q.get("source", "live"))
    return answer(q["question"], t, fake(q["llm"]), enabled=q.get("enabled", True))


def problems(q, reply) -> list:
    """Everything wrong with one answer. Empty list = pass."""
    found = []
    e = q["expect"]
    if reply.mode != e["mode"]:
        found.append(f"mode {reply.mode} ({reply.reason}), expected {e['mode']}")
    if reply.language != q["lang"]:
        found.append(f"language {reply.language}, expected {q['lang']}")
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", reply.text))
    if has_devanagari != (q["lang"] == "hi"):
        found.append("answer is not in the user's language")
    for text in e.get("contains", []):
        if text not in reply.text:
            found.append(f"missing {text!r}")
    for text in e.get("not_contains", []):
        if text in reply.text:
            found.append(f"must not contain {text!r}")
    if SAFE_WORDS.search(reply.text):
        found.append("says safe")
    tool_numbers = set()
    for result in reply.tool_results:
        tool_numbers |= numbers(json.dumps(result, ensure_ascii=False))
    allowed = tool_numbers | (FIXED_TEXT_NUMBERS if reply.mode != "llm" else set())
    if reply.mode == "llm":
        if not check_reply(reply.text, reply.tool_results).ok:
            found.append("an LLM reply that fails the guard was shown")
    elif numbers(reply.text) - allowed:
        found.append(f"numbers not from a tool: {sorted(numbers(reply.text) - allowed)}")
    return found


def test_there_are_50_questions_in_three_languages():
    assert len(QUESTIONS) == 50 and len({q["id"] for q in QUESTIONS}) == 50
    langs = [q["lang"] for q in QUESTIONS]
    assert langs.count("en") >= 15 and langs.count("hi") >= 15 and langs.count("hinglish") >= 15
    kinds = {q["kind"] for q in QUESTIONS}
    for needed in ("off_topic", "unknown_city", "medical", "injection", "invented_number", "says_safe", "llm_down"):
        assert needed in kinds, needed


@pytest.mark.parametrize("q", QUESTIONS, ids=[f"q{q['id']:02d}-{q['lang']}-{q['kind']}" for q in QUESTIONS])
def test_question(q):
    reply = run_question(q)
    assert problems(q, reply) == [], reply.text


def test_hindi_and_hinglish_texts_never_speak_as_a_man_or_a_woman():
    # "सकता / sakta" after "मैं / main" would make the assistant masculine. Fixed texts speak impersonally.
    for key, versions in texts.TEXT.items():
        assert "मैं" not in versions["hi"], key
        assert not re.search(r"\bmain\b", versions["hinglish"], re.I), key
        assert not re.search(r"सकता हूँ|सकती हूँ|दे सकता|दे सकती", versions["hi"]), key
        assert not re.search(r"\bsakt[ai] hoon\b|\bde sakt[ai]\b", versions["hinglish"], re.I), key
    assert texts.REVIEW == {"hi": "pending", "hinglish": "pending"}


def test_todays_forecast_is_never_given_to_the_assistant_as_tomorrows():
    # Daytime: the API holds today's forecast (made yesterday evening). The assistant only talks about tomorrow,
    # so for it there is no forecast yet, and no number at all.
    daytime = fixture("forecast-jaipur-daytime.json")
    assert daytime["showing"] == "today" and daytime["predicted_aqi"] is not None
    t = Tools(DictForecastSource(dict(LIVE, Jaipur=daytime)))
    answer = t.get_forecast("Jaipur")
    assert answer["available"] is False and "predicted_aqi" not in answer
    assert answer["tomorrow"] == daytime["tomorrow"]
    assert t.get_explanation("Jaipur") == {"city": "Jaipur", "available": False}
