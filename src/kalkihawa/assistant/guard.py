"""The code guard. An LLM reply is shown ONLY if it passes every check; otherwise the assistant uses its fixed
template (built from the tool results alone). The checks are plain code, not another LLM:

1. Numbers: every number in the reply must appear in a tool result from this conversation. So an AQI the tools
   did not return can never be shown. The AQI scale limits (100, 200, 500, ...) are also allowed, but ONLY as a
   comparison or a range ("above 200", "100 से ऊपर", "0 to 500"), never as a value ("AQI will be 300").
2. "Safe": the reply must never say the air is safe (in English, Hindi or Hinglish).
3. Medical: no medicine, dose, inhaler or diagnosis wording.
4. An empty reply, or one longer than MAX_REPLY_CHARS, is refused.
5. Today and tomorrow are never mixed up: tomorrow's predicted AQI may only appear in a sentence that says
   "tomorrow" (tomorrow / कल / kal), and today's measured AQI only in a sentence that says "today" (today / आज /
   aaj). So "Tomorrow's AQI will be 207" (today's number) is refused.

Known limit of rule 5: it works sentence by sentence. One sentence that holds both numbers and both day words
("Tomorrow 207, today 150") is not checked for which number belongs to which word. The fixed template never
mixes them up.
"""
import json
import re
from dataclasses import dataclass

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
        invented.append(match.group())
    if invented:
        return GuardResult(False, f"numbers not from a tool: {sorted(set(invented))}")
    if SAFE_WORDS.search(text):
        return GuardResult(False, "says the air is safe (or not)")
    if MEDICAL_WORDS.search(text):
        return GuardResult(False, "medical or medicine wording")
    mixup = day_mixup(text, tool_results)
    if mixup:
        return GuardResult(False, mixup)
    return GuardResult(True)
