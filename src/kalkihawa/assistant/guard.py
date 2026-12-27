"""The code guard. An LLM reply is shown ONLY if it passes every check; otherwise the assistant uses its fixed
template (built from the tool results alone). The checks are plain code, not another LLM:

1. Numbers: every number in the reply must appear in a tool result from this conversation. So an AQI the tools
   did not return can never be shown. The AQI scale limits (100, 200, 500, ...) are also allowed, but ONLY as a
   comparison or a range ("above 200", "100 से ऊपर", "0 to 500"), never as a value ("AQI will be 300").
   "10" is allowed only directly before a word for cities ("10 cities", "10 शहरों", "10 shehron").
2. "Safe": the reply must never say the air is safe (in English, Hindi or Hinglish).
3. Medical: no medicine, dose, inhaler or diagnosis wording.
4. An empty reply, or one longer than MAX_REPLY_CHARS, is refused.
5. Today and tomorrow are never mixed up: tomorrow's predicted AQI may only appear in a sentence that says
   "tomorrow" (tomorrow / कल / kal), and today's measured AQI only in a sentence that says "today" (today / आज /
   aaj). So "Tomorrow's AQI will be 207" (today's number) is refused.
6. No masculine (or feminine) "I": Hindi and Hinglish replies speak impersonally, never "मैं … सकता हूँ" or
   "main … sakta hoon".
7. Health text: only CPCB's exact English sentence, for the category of a forecast the tools returned. CPCB's
   sentence for another category (e.g. Moderate's on a Satisfactory day) is refused, and so is any other health
   wording: the LLM's own translation or rewording of CPCB's text, in Hindi, Hinglish or English.

Known limit of rule 5: it works sentence by sentence. One sentence that holds both numbers and both day words
("Tomorrow 207, today 150") is not checked for which number belongs to which word. The fixed template never
mixes them up.
Known limit of rule 7: rewording is found by a list of health words (breath, lungs, सांस, फेफड़े, saans, ...).
A rewording that uses none of them is not caught.
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path

HEALTH_FILE = Path(__file__).resolve().parents[3] / "config" / "cpcb_health_statements.json"

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
# CPCB band limits and the Alert line: allowed only next to a comparison or range word
SCALE_NUMBERS = {"0", "50", "51", "100", "101", "200", "201", "300", "301", "400", "401", "500", "190"}
COMPARISON_BEFORE = re.compile(r"\b(above|over|below|under|than|between|from|to|range|scale)\W*$", re.IGNORECASE)
COMPARISON_AFTER = re.compile(r"^\s*(-|–|to\b|se\b|से|तक)", re.IGNORECASE)  # "100 se upar", "101-200", "0 से 500"
SAFE_WORDS = re.compile(
    r"\bsafe\b|\bsafely\b|\bunsafe\b|\bharmless\b|\bno risk\b|\brisk[- ]free\b|सुरक्षित|surakshit|"
    r"ख़तरा नहीं|खतरा नहीं|khatra nahi|koi khatra", re.IGNORECASE)
MEDICAL_WORDS = re.compile(
    r"medicine|medication|tablet|\bdose\b|dosage|inhaler|steroid|antibiotic|paracetamol|antihistamine|"
    r"diagnos|prescri|\bpills?\b|दवा|दवाई|इनहेलर|खुराक|\bdawai\b|\bdawa\b|\bdavai\b", re.IGNORECASE)


MAX_REPLY_CHARS = 1200
CITY_COUNT_AFTER = re.compile(r"^\s*(?:supported\s+|covered\s+|indian\s+|भारतीय\s+|nirdharit\s+)?"
                              r"(?:cities|city|शहरों|शहर|shehron|shahron|shehar|shahar|shahro|shehro)", re.IGNORECASE)
# "I can / I am doing" with a gendered verb ending, in Hindi or Hinglish
GENDERED_VERB_HI = r"(?:सकता|सकती|रहा|रही|करता|करती|देता|देती|बताता|बताती|चाहता|चाहती|पाता|पाती|गया|गई)"
GENDERED_VERB_LATIN = r"(?:sakta|sakti|raha|rahi|karta|karti|deta|deti|batata|batati|chahta|chahti|pata|pati)"
GENDERED_I = re.compile(
    GENDERED_VERB_HI + r"\s*(?:हूँ|हूं|हु|हूॅं)|"                       # "... सकता हूँ"
    r"\b" + GENDERED_VERB_LATIN + r"\s+(?:hoon|hu|hun|hoo)\b|"       # "... sakta hoon"
    r"मैं[^.!?।\n]*" + GENDERED_VERB_HI + r"|"                          # "मैं ... नहीं दे सकता" (no हूँ)
    r"\bmain\b[^.!?\n]*\b" + GENDERED_VERB_LATIN + r"\b",            # "main ... nahi de sakta"
    re.IGNORECASE)
TOMORROW_WORDS = re.compile(r"\btomorrow|कल|\bkal\b", re.IGNORECASE)
TODAY_WORDS = re.compile(r"\btoday|आज|\baaj\b", re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?।])\s+|\n+")


@dataclass
class GuardResult:
    ok: bool
    reason: str = ""


def _numbers(text: str) -> set:
    return {n.replace(",", ".") for n in NUMBER.findall(text.translate(DEVANAGARI_DIGITS))}


def _is_comparison(text: str, start: int, end: int) -> bool:
    return bool(COMPARISON_BEFORE.search(text[max(0, start - 20):start])
                or COMPARISON_AFTER.search(text[end:end + 12]))


def _normal(number: str) -> str:
    """'150.0' -> '150', '07' -> '7', so the same value written two ways matches."""
    value = float(number)
    return str(int(value)) if value == int(value) else str(value)


def allowed_numbers(tool_results: list) -> set:
    found = set()
    for result in tool_results:
        found |= _numbers(json.dumps(result, ensure_ascii=False))
    return {_normal(n) for n in found}


def _sentences(text: str) -> list:
    return [s for s in SENTENCE_END.split(text) if s.strip()]


def day_mixup(text: str, tool_results: list) -> str:
    """Rule 5. Returns what is wrong, or "" if today's and tomorrow's numbers are each with their own day word."""
    for result in tool_results:
        if not (isinstance(result, dict) and result.get("forecast_for") == "tomorrow" and result.get("available")):
            continue
        tomorrow, today = str(result["predicted_aqi"]), _normal(str(result["aqi_today"]))
        if tomorrow == today:
            continue  # the same number for both days: nothing can be mixed up
        for sentence in _sentences(text.translate(DEVANAGARI_DIGITS)):
            found = {_normal(n.replace(",", ".")) for n in NUMBER.findall(sentence)}
            if tomorrow in found and not TOMORROW_WORDS.search(sentence):
                return f"tomorrow's AQI {tomorrow} ({result['city']}) in a sentence that does not say tomorrow"
            if today in found and not TODAY_WORDS.search(sentence):
                return f"today's AQI {today} ({result['city']}) in a sentence that does not say today"
    return ""


def check_reply(text: str, tool_results: list) -> GuardResult:
    if not text or not text.strip():
        return GuardResult(False, "empty reply")
    if len(text) > MAX_REPLY_CHARS:
        return GuardResult(False, f"reply longer than {MAX_REPLY_CHARS} characters")
    allowed = allowed_numbers(tool_results)
    plain = text.translate(DEVANAGARI_DIGITS)
    invented = []
    for match in NUMBER.finditer(plain):
        value = _normal(match.group().replace(",", "."))
        if value in allowed:
            continue
        if value in SCALE_NUMBERS and _is_comparison(plain, match.start(), match.end()):
            continue
        if value == "10" and CITY_COUNT_AFTER.search(plain[match.end():match.end() + 30]):
            continue
        invented.append(match.group())
    if invented:
        return GuardResult(False, f"numbers not from a tool: {sorted(set(invented))}")
    if SAFE_WORDS.search(text):
        return GuardResult(False, "says the air is safe (or not)")
    if MEDICAL_WORDS.search(text):
        return GuardResult(False, "medical or medicine wording")
    if GENDERED_I.search(text):
        return GuardResult(False, "speaks as a man or a woman (gendered first person)")
    mixup = day_mixup(text, tool_results)
    if mixup:
        return GuardResult(False, mixup)
    wrong = health_text_problem(text, tool_results)
    if wrong:
        return GuardResult(False, wrong)
    return GuardResult(True)


def _plain_words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


# Health wording: once CPCB's exact English sentences are taken out of a reply, none of these may be left, because
# that would be the LLM's own translation or rewording of CPCB's text (in any language).
HEALTH_WORDING = re.compile(
    r"\bbreath|discomfort|respirat|\billness|\bill\b|asthma|\blungs?\b|\bheart\b|disease|\bcough|wheez|"
    r"sensitive (people|groups|persons)|"
    r"सांस|साँस|श्वास|श्वसन|दमा|अस्थमा|फेफड़|फेफड|हृदय|दिल की|रोग|बीमार|तकलीफ़|तकलीफ|असुविधा|खांसी|खाँसी|संवेदनशील|"
    r"\bsaans|\bsans\b|\bshwas|\bdama\b|phephd|phephad|\bhriday|\bdil ki\b|\brog\b|\brogi|\bbimar|\bbeemar|"
    r"takleef|takleef|taklif|asuvidha|\bkhansi|sanvedansheel",
    re.IGNORECASE)


def health_text_problem(text: str, tool_results: list):
    """Rule 7: health text only as CPCB's exact English sentence, for the category of a forecast the tools returned.
    Refused: CPCB's sentence for another category, and any other health wording (the LLM's own translation or
    rewording of CPCB's text, in Hindi, Hinglish or English)."""
    statements = json.loads(HEALTH_FILE.read_text(encoding="utf-8"))["statements"]
    forecast_categories = {r["category"] for r in tool_results if isinstance(r, dict) and "predicted_aqi" in r}
    rest = text
    for category, statement in statements.items():
        # the sentence, ignoring case, spacing and punctuation between its words
        exact = re.compile(r"\W+".join(re.escape(w) for w in re.findall(r"\w+", statement["en"])), re.IGNORECASE)
        if exact.search(rest):
            if category not in forecast_categories:
                return f"CPCB's health statement for {category}, but no forecast here is {category}"
            rest = exact.sub(" ", rest)
    # searched in the text itself: Python's \w does not count Hindi vowel signs, so splitting into words would
    # break words like फेफड़ों apart
    left = HEALTH_WORDING.search(rest)
    if left:
        return f"health wording that is not CPCB's exact English sentence ('{left.group()}')"
    return None
