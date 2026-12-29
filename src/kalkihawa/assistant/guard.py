"""The code guard. An LLM reply is shown ONLY if it passes every check; otherwise the assistant uses its fixed
template (built from the tool results alone). The checks are plain code, not another LLM:

1. Numbers: every number in the reply must appear in a tool result from this conversation. So an AQI the tools
   did not return can never be shown. The AQI scale limits (100, 200, 500, ...) are also allowed, but ONLY as a
   comparison or a range ("above 200", "100 से ऊपर", "0 to 500"), never as a value ("AQI will be 300").
   "10" is allowed only directly before a word for cities ("10 cities", "10 शहरों", "10 shehron"), and "7" only
   directly before a word for days, as in the reason name "AQI of the last 7 days" ("7 दिनों", "7 din").
2. "Safe": the reply must never say the air is safe (in English, Hindi or Hinglish).
3. Medical: no medicine, dose, inhaler or diagnosis wording.
4. An empty reply, or one longer than MAX_REPLY_CHARS, is refused.
5. Days and kinds are never mixed up. Each forecast the tools returned has three separate things: a PREDICTED AQI
   for one day (today or tomorrow), the latest MEASURED AQI with its bulletin date, and whether tomorrow's forecast
   is ready. So:
   - the predicted AQI may only appear in a sentence that names its own day (today / आज / aaj, or tomorrow /
     कल / kal), and a sentence with TODAY's predicted AQI must not say tomorrow;
   - a predicted AQI is never called measured, and the measured AQI is never called predicted;
   - the measured AQI may be called today's only if its bulletin is today's. In the daytime the newest bulletin is
     yesterday's: then its sentence must not say today or tomorrow, and must give the bulletin date (or say
     yesterday / बीती / pichhli).
   So "Tomorrow's AQI will be 207" (the measured number) is refused, and so is "today's measured AQI 207" when 207
   is from yesterday's bulletin.
6. No masculine (or feminine) "I": Hindi and Hinglish replies speak impersonally, never "मैं … सकता हूँ" or
   "main … sakta hoon".
6. No false reason: a reply may say that something is not available or not ready only when it is true: tomorrow's
   forecast before it is ready, today's when there is none, or a city with no forecast at all. "The measured AQI is
   unavailable because there is no forecast for tomorrow" is refused whenever a tool returned a measured AQI.
7. Health text: only CPCB's exact English sentence, for the category of a forecast the tools returned. CPCB's
   sentence for another category (e.g. Moderate's on a Satisfactory day) is refused, and so is any other health
   wording: the LLM's own translation or rewording of CPCB's text, in Hindi, Hinglish or English. Once today is
   measured (lead = measured_today), only the MEASURED category's sentence is allowed for that city. CPCB's
   sentence must always be introduced as CPCB's: "CPCB" (or सीपीसीबी) must come shortly before it.
8. Today measured first (evening, once today's CPCB bulletin is saved, lead = measured_today): a reply about
   today must give today's MEASURED AQI, before any forecast number for that city, and today's old forecast may
   appear only in the past tense ("had been", "was", था/थी, tha/thi). So "Lucknow today: 166 (Moderate), measured
   yesterday 162" is refused when today's bulletin says 227.
9. When a forecast was made: today's forecast was made yesterday evening, tomorrow's was made this evening. Saying
   it the other way round is refused.
10. Which day CPCB's sentence is for: when a reply gives today's measured AQI and tomorrow's forecast, and their
   categories differ, CPCB's sentence must be for TODAY's category, or each sentence must say its day ("CPCB's
   statement for tomorrow: ..."). So 274 (Poor) next to Moderate's sentence with no day is refused.
11. No code names: "recent_aqi", "todays_level", "measured_aqi" and the like are never shown.

Known limit of rule 5: it works sentence by sentence. One sentence that holds both the predicted and the measured
number ("Tomorrow 207, today 150") is not checked for which number belongs to which word. The fixed template never
mixes them up.
Known limit of rule 9: a sentence that names both days and says "yesterday evening" is refused even when it is
true ("today's forecast, made yesterday evening, had been 279, and tomorrow's is 173"); the fixed answer is shown.
Known limit of rule 7: rewording is found by a list of health words (breath, lungs, सांस, फेफड़े, saans, ...).
A rewording that uses none of them is not caught.
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path

from kalkihawa.categories import aqi_category
from kalkihawa.assistant.questions import whole_hindi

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
DAYS_AFTER = re.compile(r"^\s*(?:days|day|दिनों|दिन|din|dino|dinon)", re.IGNORECASE)
# "I can / I am doing" with a gendered verb ending, in Hindi or Hinglish
GENDERED_VERB_HI = r"(?:सकता|सकती|रहा|रही|करता|करती|देता|देती|बताता|बताती|चाहता|चाहती|पाता|पाती|गया|गई)"
GENDERED_VERB_LATIN = r"(?:sakta|sakti|raha|rahi|karta|karti|deta|deti|batata|batati|chahta|chahti|pata|pati)"
GENDERED_I = re.compile(
    GENDERED_VERB_HI + r"\s*(?:हूँ|हूं|हु|हूॅं)|"                       # "... सकता हूँ"
    r"\b" + GENDERED_VERB_LATIN + r"\s+(?:hoon|hu|hun|hoo)\b|"       # "... sakta hoon"
    r"मैं[^.!?।\n]*" + GENDERED_VERB_HI + r"|"                          # "मैं ... नहीं दे सकता" (no हूँ)
    r"\bmain\b[^.!?\n]*\b" + GENDERED_VERB_LATIN + r"\b",            # "main ... nahi de sakta"
    re.IGNORECASE)
TOMORROW_WORDS = re.compile(r"\btomorrow|\bkal\b|" + whole_hindi("कल"), re.IGNORECASE)
TODAY_WORDS = re.compile(r"\btoday|\baaj\b|" + whole_hindi("आज"), re.IGNORECASE)
YESTERDAY_WORDS = re.compile(r"\byesterday|बीती|बीते|\bpichhli\b|\bpichli\b|\bpichhle\b|\bpichle\b", re.IGNORECASE)
MEASURED_WORDS = re.compile(r"measur|recorded|मापा|मापी|मापे|दर्ज|\bmaapa\b|\bmapa\b|\bdarj\b", re.IGNORECASE)
PREDICTED_WORDS = re.compile(r"predict|forecast|अनुमान|पूर्वानुमान|\banuman|\banumaan", re.IGNORECASE)
NOT_AVAILABLE = re.compile(
    r"not available|unavailable|isn'?t available|no forecast|not ready|not (yet )?(made|out|saved)|"
    r"उपलब्ध नहीं|तैयार नहीं|अनुमान नहीं|अभी नहीं|सहेजा नहीं|कोई अनुमान नहीं|"
    r"available nahi|uplabdh nahi|ready nahi|forecast nahi|abhi nahi|save nahi", re.IGNORECASE)
MONTHS = {1: "jan|जनवरी", 2: "feb|फ़रवरी|फरवरी", 3: "mar|मार्च", 4: "apr|अप्रैल", 5: "may|मई", 6: "jun|जून",
          7: "jul|जुलाई", 8: "aug|अगस्त", 9: "sep|सितंबर|सितम्बर", 10: "oct|अक्टूबर|अक्तूबर",
          11: "nov|नवंबर|नवम्बर", 12: "dec|दिसंबर|दिसम्बर"}
PAST_WORDS = re.compile(r"\bhad\b|\bwas\b|\bwere\b|था|थी|थे|\btha\b|\bthi\b", re.IGNORECASE)
CPCB_NAME = re.compile(r"CPCB|सीपीसीबी", re.IGNORECASE)
CPCB_INTRO_CHARS = 100   # CPCB must be named this close before its sentence
# "yesterday evening", as the time a forecast was made. "kal shaam" / "कल शाम" can also mean TOMORROW evening, so it
# counts only directly before "made" (bana / बना).
MADE_YESTERDAY = re.compile(
    r"\byesterday(?:'s|’s)?\s+(?:evening|night)|\b(?:last|previous)\s+(?:evening|night)|\bmade\b[^.\n]{0,20}\byesterday|"
    r"(?:बीती|पिछली|गई)\s+(?:शाम|रात)|कल\s+(?:की\s+)?(?:शाम|रात)\s+(?:को\s+)?(?=बन|जारी|तैयार)|"
    r"\b(?:pichh?li|beeti|biti)\s+(?:shaam|sham|raat)\b|"
    r"\bkal\s+(?:ki\s+)?(?:shaam|sham|raat)\s+(?:ko\s+)?(?=ban|jaari|jari|taiyar)", re.IGNORECASE)
MADE_THIS_EVENING = re.compile(
    r"\bmade\b[^.\n]{0,20}\b(?:this evening|tonight)|(?:आज|इस|इसी)\s+शाम\s+(?:को\s+)?(?=बन|जारी|तैयार)|"
    r"\b(?:aaj|is|isi)\s+(?:shaam|sham)\s+(?:ko\s+)?(?=ban|jaari|jari|taiyar)", re.IGNORECASE)
CODE_NAME = re.compile(r"\b[a-z]+(?:_[a-z0-9]+)+\b", re.IGNORECASE)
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


def _says_date(sentence: str, iso_date: str) -> bool:
    """True if the sentence gives this date: 2026-12-23, or 23 December / December 23 / 23 दिसंबर."""
    if iso_date in sentence:
        return True
    month, day = int(iso_date[5:7]), int(iso_date[8:10])
    months = MONTHS[month]
    return bool(re.search(rf"(?<!\d){day}(?:st|nd|rd|th)?\s*(?:{months})|(?:{months})\w*\.?\s*{day}(?!\d)",
                          sentence, re.IGNORECASE))


def day_mixup(text: str, tool_results: list) -> str:
    """Rule 5. Returns what is wrong, or "" if every predicted and measured number is labelled correctly."""
    for result in tool_results:
        if not (isinstance(result, dict) and result.get("available") and "predicted_aqi" in result):
            continue
        predicted, measured = str(result["predicted_aqi"]), _normal(str(result["measured_aqi"]))
        day, city = result["forecast_for"], result["city"]
        bulletin_is_today = result["measured_on"] == result["today"]
        for sentence in _sentences(text.translate(DEVANAGARI_DIGITS)):
            # numbers only, with dates taken out first, so "2026-12-23" does not count as 23
            plain = re.sub(r"\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}", " ", sentence)
            found = {_normal(n.replace(",", ".")) for n in NUMBER.findall(plain)}
            has_p = predicted in found
            has_m = measured in found and measured != predicted
            if has_p and predicted != measured:
                if day == "tomorrow" and not TOMORROW_WORDS.search(sentence):
                    return f"tomorrow's predicted AQI {predicted} ({city}) in a sentence that does not say tomorrow"
                if day == "today" and not TODAY_WORDS.search(sentence):
                    return f"today's predicted AQI {predicted} ({city}) in a sentence that does not say today"
                if day == "today" and TOMORROW_WORDS.search(sentence):
                    return f"today's predicted AQI {predicted} ({city}) in a sentence that says tomorrow"
                if not has_m and MEASURED_WORDS.search(sentence) and not PREDICTED_WORDS.search(sentence):
                    return f"the predicted AQI {predicted} ({city}) called measured"
            if has_m and not has_p:
                if PREDICTED_WORDS.search(sentence) and not MEASURED_WORDS.search(sentence):
                    return f"the measured AQI {measured} ({city}) called a forecast"
                if TOMORROW_WORDS.search(sentence):
                    return f"the measured AQI {measured} ({city}) in a sentence that says tomorrow"
                if bulletin_is_today and not TODAY_WORDS.search(sentence) and not _says_date(sentence, result["measured_on"]):
                    return f"today's measured AQI {measured} ({city}) in a sentence that says neither today nor its date"
                if not bulletin_is_today and TODAY_WORDS.search(sentence):
                    return (f"the measured AQI {measured} ({city}) is from the bulletin of {result['measured_on']}, "
                            "but is called today's")
                if not bulletin_is_today and not (_says_date(sentence, result["measured_on"])
                                                  or YESTERDAY_WORDS.search(sentence)):
                    return f"the measured AQI {measured} ({city}) without its bulletin date ({result['measured_on']})"
    return ""


def _without_dates(text: str) -> str:
    return re.sub(r"\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}", " ", text.translate(DEVANAGARI_DIGITS))


def _first_position(text: str, number: str):
    """Where a number first appears as a whole value (150 also matches 150.0), or None."""
    for match in NUMBER.finditer(text):
        if _normal(match.group().replace(",", ".")) == number:
            return match.start()
    return None


def forecast_before_measured(text: str, result: dict) -> bool:
    """True if the predicted AQI is given and today's measured AQI is not given before it."""
    plain = _without_dates(text)
    measured, predicted = _normal(str(result["measured_aqi"])), _normal(str(result["predicted_aqi"]))
    at_m, at_p = _first_position(plain, measured), _first_position(plain, predicted)
    return predicted != measured and at_p is not None and (at_m is None or at_p < at_m)


def measured_lead_problem(text: str, tool_results: list) -> str:
    """Rule 8. Once today is measured, a reply about today leads with the measured AQI."""
    plain = _without_dates(text)
    for result in tool_results:
        if not (isinstance(result, dict) and result.get("lead") == "measured_today"):
            continue
        city, measured = result["city"], _normal(str(result["measured_aqi"]))
        at_m = _first_position(plain, measured)
        if at_m is None:
            return f"today's measured AQI {measured} ({city}) is left out of a reply about today"
        if not result.get("available") or "predicted_aqi" not in result:
            continue
        predicted = _normal(str(result["predicted_aqi"]))
        if predicted == measured:
            continue
        at_p = _first_position(plain, predicted)
        if at_p is not None and at_p < at_m:
            return f"the forecast {predicted} ({city}) comes before today's measured AQI {measured}"
        if result["forecast_for"] == "today":
            for sentence in _sentences(plain):
                if predicted in {_normal(n.replace(",", ".")) for n in NUMBER.findall(sentence)} \
                        and not PAST_WORDS.search(sentence):
                    return (f"today's old forecast {predicted} ({city}) given as if it were current, although today "
                            f"is measured ({measured}); it may only be given as 'had been'")
    return ""


def made_when_problem(text: str, tool_results: list) -> str:
    """Rule 9. Only today's forecast was made yesterday evening; tomorrow's was made this evening."""
    has_tomorrows = any(isinstance(r, dict) and r.get("forecast_for") == "tomorrow" for r in tool_results)
    before = ""
    for sentence in _sentences(text):
        for phrase, wrong_day in ((MADE_YESTERDAY, "tomorrow"), (MADE_THIS_EVENING, "today")):
            if not phrase.search(sentence):
                continue
            # which day's forecast the sentence is about, without the phrase itself ("kal shaam bana" has a "kal").
            # "This forecast was made yesterday evening." names no day: then the sentence before it says which one
            about = phrase.sub(" ", sentence)
            if not (TODAY_WORDS.search(about) or TOMORROW_WORDS.search(about)):
                about = before
            says_today, says_tomorrow = bool(TODAY_WORDS.search(about)), bool(TOMORROW_WORDS.search(about))
            if wrong_day == "tomorrow" and has_tomorrows and (says_tomorrow or not says_today):
                return f"tomorrow's forecast said to be made yesterday evening (it was made this evening): {sentence!r}"
            if wrong_day == "today" and says_today and not says_tomorrow:
                return f"today's forecast said to be made this evening (it was made yesterday evening): {sentence!r}"
        before = sentence
    return ""


def todays_category(result: dict):
    """The category of today's MEASURED AQI in a result with TOMORROW's forecast; None for any other result."""
    if result.get("forecast_for") != "tomorrow" or result.get("measured_on") != result.get("today"):
        return None
    return result.get("measured_category") or aqi_category(result["measured_aqi"])


def _gives_both(text: str, tool_results: list) -> list:
    """The results whose today's measured AQI AND tomorrow's forecast are both given in the text."""
    shown = {_normal(n.replace(",", ".")) for n in NUMBER.findall(_without_dates(text))}
    return [r for r in tool_results if isinstance(r, dict) and r.get("available") and todays_category(r)
            and {_normal(str(r["measured_aqi"])), _normal(str(r["predicted_aqi"]))} <= shown]


def _day_of_statement(text: str, start: int, end: int) -> str:
    """Which day the CPCB sentence at text[start:end] is said to be for: "today", "tomorrow", or "" (not said)."""
    breaks = list(SENTENCE_END.finditer(text))
    first = max([b.end() for b in breaks if b.end() <= start], default=0)
    last = min([b.start() for b in breaks if b.start() >= end], default=len(text))
    for part in (text[first:start], text[end:last]):
        if TODAY_WORDS.search(part) and TOMORROW_WORDS.search(part):
            # both days named: only a day word after the last number belongs to CPCB's sentence
            part = NUMBER.split(part.translate(DEVANAGARI_DIGITS))[-1]
        if bool(TODAY_WORDS.search(part)) != bool(TOMORROW_WORDS.search(part)):
            return "today" if TODAY_WORDS.search(part) else "tomorrow"
    return ""


def statement_day_problem(text: str, tool_results: list, given: list) -> str:
    """Rule 10. given: (category, start, end) of each CPCB sentence in the text."""
    both = _gives_both(text, tool_results)
    differ = [r for r in both if todays_category(r) != r["category"]]
    if not differ:
        return ""
    today, tomorrow = {todays_category(r) for r in both}, {r["category"] for r in both}
    unclear = {r["category"] for r in differ}     # with no day, these could be read as today's category
    days = [(category, _day_of_statement(text, start, end)) for category, start, end in given]
    for category, day in days:
        if day and category not in (today if day == "today" else tomorrow):
            return f"CPCB's health statement for {category} said to be for {day}, which is not {category}"
    if all(category in today - unclear for category, _ in days):
        return ""
    for category, day in days:
        if not day:
            return (f"CPCB's health statement for {category} without its day, next to today's measured AQI "
                    f"({', '.join(sorted(today))}) and tomorrow's forecast ({', '.join(sorted(tomorrow))})")
    return ""


def false_reason(text: str, tool_results: list) -> str:
    """Rule 6. A sentence saying something is not available or not ready must be true."""
    forecasts = [r for r in tool_results if isinstance(r, dict) and r.get("available") and "predicted_aqi" in r]
    # a city with no forecast at all, or one KalKiHawa does not cover: saying "no forecast" for it is true
    nothing = [r for r in tool_results if isinstance(r, dict)
               and (r.get("available") is False or r.get("error") == "unknown_city")]
    tomorrow_missing = any(r.get("tomorrow_forecast") != "ready" for r in forecasts + nothing)
    today_missing = any(r.get("asked_for") == "today" for r in forecasts) or bool(nothing)
    for sentence in _sentences(text):
        if not NOT_AVAILABLE.search(sentence):
            continue
        if MEASURED_WORDS.search(sentence) and forecasts:
            return "says the measured AQI is not available, although a tool returned it"
        if nothing:
            continue   # a city with no forecast at all: saying so is true
        if TOMORROW_WORDS.search(sentence) and tomorrow_missing and not TODAY_WORDS.search(sentence):
            continue   # tomorrow's forecast is really not ready (or not saved)
        if TODAY_WORDS.search(sentence) and today_missing and not TOMORROW_WORDS.search(sentence):
            continue   # today's forecast really does not exist
        return f"says something is not available that the tools returned (a false reason): {sentence.strip()!r}"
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
        if value == "7" and DAYS_AFTER.search(plain[match.end():match.end() + 12]):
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
    code_name = CODE_NAME.search(text)
    if code_name:
        return GuardResult(False, f"shows a code name ({code_name.group()})")
    mixup = day_mixup(text, tool_results) or made_when_problem(text, tool_results)
    if mixup:
        return GuardResult(False, mixup)
    false = false_reason(text, tool_results)
    if false:
        return GuardResult(False, false)
    lead = measured_lead_problem(text, tool_results)
    if lead:
        return GuardResult(False, lead)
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
    # the category each city's statement is for: today's MEASURED one once today leads, else the forecast's
    forecast_categories = {r.get("health_category") or r["category"] for r in tool_results
                           if isinstance(r, dict) and ("predicted_aqi" in r or r.get("lead"))}
    # a reply that also gives today's measured AQI may give CPCB's sentence for today's category
    forecast_categories |= {todays_category(r) for r in _gives_both(text, tool_results)}
    rest, given = text, []
    for category, statement in statements.items():
        # the sentence, ignoring case, spacing and punctuation between its words
        exact = re.compile(r"\W+".join(re.escape(w) for w in re.findall(r"\w+", statement["en"])), re.IGNORECASE)
        if exact.search(rest):
            if category not in forecast_categories:
                return f"CPCB's health statement for {category}, but no forecast here is {category}"
            for match in exact.finditer(text):
                given.append((category, match.start(), match.end()))
                if not CPCB_NAME.search(text[max(0, match.start() - CPCB_INTRO_CHARS):match.start()]):
                    return f"CPCB's health statement for {category} without saying it is CPCB's"
            rest = exact.sub(" ", rest)
    # searched in the text itself: Python's \w does not count Hindi vowel signs, so splitting into words would
    # break words like फेफड़ों apart
    left = HEALTH_WORDING.search(rest)
    if left:
        return f"health wording that is not CPCB's exact English sentence ('{left.group()}')"
    return statement_day_problem(text, tool_results, given) or None
