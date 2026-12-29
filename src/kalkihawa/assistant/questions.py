"""Reading a question (and one check on a reply) with plain word lists: whole Hindi words, symptoms and illnesses, and
"can / should / going outside" questions. No LLM.

Hindi spelling varies: खाँसी / खांसी, ज़ुकाम / जुकाम. So plain_hindi() first writes both the same way (ँ becomes ं, and
the dot under a letter is dropped). The Hindi words in the symptom and outside lists below are written that way.
"""
import re
import unicodedata

# a Devanagari letter or vowel sign (not the full stops । and ॥, nor digits)
HINDI_LETTER = "[\u0900-\u0963\u0971-\u097F]"


def whole_hindi(words: str) -> str:
    """A pattern for these Hindi words only as whole words, so कल is not found inside निकलने or आजकल. Python's \\b does
    not work here: it does not count Hindi vowel signs as part of a word."""
    return rf"(?<!{HINDI_LETTER})(?:{words})(?!{HINDI_LETTER})"


def _starts_hindi(words: str) -> str:
    return rf"(?<!{HINDI_LETTER})(?:{words})"


def plain_hindi(text: str) -> str:
    text = unicodedata.normalize("NFD", text).replace("\u093C", "").replace("\u0901", "\u0902")
    return unicodedata.normalize("NFC", text)


SYMPTOM = re.compile(
    # English
    r"\bcough|\bwheez|asthma|\bcopd\b|bronchi|pneumonia|tubercul|\btb\b|breathless|out of breath|short(?:ness)? of breath|"
    r"\b(?:can'?t|cannot|hard to|difficult to|trouble|difficulty|problems?) (?:to )?breath|"
    r"\bbreathing (?:problem|trouble|difficult|issue)|\brespiratory\b|"
    r"\b(?:sore|itchy|dry|bad|scratchy|irritated) throat|\bthroat (?:is|hurts|pain|infection|irritation)|"
    r"\beyes? (?:is |are )?(?:burn|itch|water|sting|hurt|irritat|red\b)|\b(?:burning|itchy|watery|irritated|red) eyes|"
    r"\bfever|\bflu\b|\b(?:a|bad|caught|catching|have) cold\b|\ballerg|\bsinus|\bsneez|\b(?:runny|blocked|stuffy) nose|"
    r"\bheadache|\bmigraine|\bdizz|\bnause|\bvomit|\b(?:chest|heart|lung)\W+(?:pain|tight|hurt|patient|disease|problem|"
    r"condition|attack|infection|cancer|failure)|\bdiabet|\bblood pressure\b|\bhypertens|\bcancer|\bstroke\b|"
    r"\bsick\b|\bill\b|\billness|\bdisease|\bunwell\b|\binfection|\bsymptom|\bpatients?\b|\bnot feeling well\b|"
    # Hindi
    + _starts_hindi(
        r"खांस|खासी|अस्थमा|सांस (?:की|लेने|फूल|नहीं|उखड|चढ)|सांसें? फूल|घुटन|बुखार|जुकाम|सर्दी[- ]?(?:खांसी|लग|हो)|"
        r"गले में|गला (?:खराब|दर्द|बैठ|दुख|सूख|जल)|खराश|जलन|सिर ?दर्द|सरदर्द|चक्कर|एलर्जी|छींक|बीमार|रोग|मरीज|लक्षण|"
        r"सीने में|छाती में|निमोनिया|ब्रोंका|टीबी|साइनस|दिल की बीमारी|दिल के मरीज|मधुमेह|डायबिटीज|ब्लड प्रेशर|बीपी|"
        r"संक्रमण|इन्फेक्शन|इंफेक्शन|कैंसर|उल्टी|नाक (?:बह|बंद)|दर्द|तबीयत|तबियत|सीओपीडी") + "|"
    + whole_hindi("दमा|दमे") + "|"
    # Hinglish
    r"\bkh?aa?n?si\b|\bkhaa?ns|\bdama\b|\bdame (?:ke|ki|ka)\b|\bs(?:aa|a)ns (?:ki|lene|phool|fool|nahi|chad)|\bghutan|"
    r"\bbukh?aa?r|\b[jz]h?uk[ah]?aa?m|\bsardi[- ]?(?:khaa?n|lag|ho gay)|\bgale (?:mein|me|mai)\b|"
    r"\bgala (?:kharab|dard|baith|dukh|sukh)|\bkharaa?sh|\bjalan\b|\bs[ia]r ?dard|\bdard\b|\bchakkar|\bchh?ee?nk|"
    r"\bb(?:i|ee)maa?r|\brogi?\b|\bmar(?:ee|i)[jz]|\bseene (?:mein|me)\b|\bchh?aa?ti (?:mein|me)\b|\bnimoni|"
    r"\btab(?:i|ee)?yat|\bnaak (?:beh|bah|band)|\bulti\b", re.IGNORECASE)


def mentions_symptom(question: str) -> bool:
    """True if the question mentions a symptom or an illness: its answer must say to ask a doctor."""
    return bool(SYMPTOM.search(plain_hindi(question)))


DOCTOR = r"doctor|physician|डॉक्टर|डाक्टर|चिकित्सक|\bdaktar"
ASK = (r"\bask\b|consult|\bsee\b|\btalk\b|\bspeak\b|contact|\bcheck with\b|\bvisit\b|पूछ|सलाह|परामर्श|संपर्क|सम्पर्क|मिलें|"
       r"मिलिए|दिखा|बात कर|poo?chh?|puchh?|salaa?h|sampark|paraa?marsh|milein|miliye|dikha|baat kar")
NOT_NEEDED = r"\bno need|\bnot need|n't need|\bnot necessary|ज़रूरत नहीं|जरूरत नहीं|zaroo?rat nahi|jaroo?rat nahi"


def suggests_doctor(text: str) -> bool:
    """True if one sentence tells the user to ask (see, consult, ...) a doctor."""
    return any(re.search(DOCTOR, s, re.I) and re.search(ASK, s, re.I) and not re.search(NOT_NEEDED, s, re.I)
               for s in re.split(r"[.!?।\n]", text))


# ---- "can / should / may someone ...?" and "going or being outside" ----
WHO = (r"(?:i|we|he|she|they|it|my|our|his|her|their|the|a|an|kids?|children|child|babies|people|someone|anyone|somebody|"
       r"elderly|old|pregnant|students?|workers?)\b")
CAN_EN = re.compile(
    rf"\b(?:can|could|should|shall|may)\s+{WHO}|"
    r"\bis it (?:still )?(?:ok|okay|alright|all right|fine|wise|advisable|sensible|safe|bad|good|risky|a good idea|a bad idea)"
    r" (?:to|for|if)\b", re.IGNORECASE)
OUTSIDE = re.compile(
    # English
    r"\bgo(?:ing)? out\b|\bstep(?:ping)? out\b|\bhead(?:ing)? out\b|\bsit(?:ting)? out\b|"
    r"\b(?:in|to|on|into) (?:the|a|my|our|his|her|their) (?:garden|park|terrace|balcony|rooftop|roof|playground|lawn)\b|"
    r"\bpicnic|\bstroll|\bhik(?:e|ing)\b|\bcycl(?:e|ing)\b|"
    # Hindi: निकलना as going out, not "the train leaving Delhi" (निकलने वाली)
    + _starts_hindi(r"घर से (?:\S+ )?निकल|निकलूं|निकलें|निकलना|निकलने (?:से पहले|में|का|के लिए|दूं|दें|देना)") + "|"
    + whole_hindi("छत पर|बालकनी में|पार्क में|बगीचे में|मैदान में|आंगन में|सैर") + "|"
    # Hinglish
    r"\bghar se (?:\S+ )?nikal|\bnikl?(?:al|)(?:na|un|oon|u|ein|en|oo)\b|\bnikalne (?:se pehle|mein|me|ka|ke liye|dun|dein|dena)\b|"
    r"\b(?:chh?at|terrace) (?:pe|par)\b|\b(?:park|balcony|garden|maidan) (?:mein|me)\b|\bsair\b", re.IGNORECASE)
CAN_HI = re.compile(
    _starts_hindi(r"सकत[ाेी]|चाहिए|(?:\S+ना|\S+नी) (?:ठीक|सही|उचित|अच्छा)|\S+(?:ऊं|ूं|एं|ें) या (?:नहीं|ना|न)(?!\S)") + "|"
    r"\bsak(?:ta|te|ti)\b|\bchaa?h?iy?e\b|\b\w+(?:na|ni) (?:theek|thik|sahi|ok|okay|uchit|accha|acha)\b|"
    r"\b\w+(?:un|oon|ein|en|ayein|aayen) ya (?:nahi|nahin|na)\b", re.IGNORECASE)
# "which hotel should I book", "where can I eat": they ask WHICH or WHERE, not whether someone can
WH_EN = re.compile(r"\b(?:where|which|what|who|whom|when|how|why)\b", re.IGNORECASE)
WH_HI = re.compile(_starts_hindi(r"कौन|कहां|कैसे|किस|किन|कब|कितन|क्यों") + r"|\b(?:kaun|konsa|kahan|kaha|kaise|kis|kab|kitn|kyun|kyon)",
                   re.IGNORECASE)
# क्या / kya in the middle means "what" ("दिल्ली में क्या देखना चाहिए?"), unless someone follows it; at the start or the
# end of the question it only makes a yes/no question
WHAT_HI = re.compile(
    _starts_hindi(r"क्या\s+(?!मैं|मेर|मुझ|हम|बच्च|कोई|लोग|इस|यह|ये|वह|वो|वे|उस|आप)") + r"|"
    r"\bkya\s+(?!main\b|mai\b|mer[aei]\b|mujhe\b|hum|bachch?|koi\b|log\b|yeh?\b|is\b|us\b|woh?\b)", re.IGNORECASE)
# asking for information ("can I know Delhi's AQI", "should I expect bad air") is not asking what someone may do
ASKS_INFO = re.compile(r"\b(?:know|see|check|expect|trust|find out|get|look up|jaan|jan|dekh|pata|mil)\b|"
                       + whole_hindi("जान|देख|पता|भरोसा|मिल"), re.IGNORECASE)


def asks_can_or_outside(question: str) -> bool:
    """True if the question asks whether someone can, should or may do something, or about going or being outside.
    The caller also checks that it names a covered city: "Best hotel in Delhi" is neither, so it stays off topic."""
    text = plain_hindi(question).strip()
    if OUTSIDE.search(text):
        return True
    if ASKS_INFO.search(text):
        return False
    for clause in re.split(r"[.!?।;\n]", text):
        clause = clause.strip()
        for can in CAN_EN.finditer(clause):
            if not WH_EN.search(clause[:can.start()]):
                return True
        inside = re.sub(r"^\W*(?:क्या|kya)\s+|\s+(?:क्या|kya)\W*$", "", clause, flags=re.IGNORECASE)
        if CAN_HI.search(inside) and not WH_HI.search(inside) and not WHAT_HI.search(inside):
            return True
    return False
