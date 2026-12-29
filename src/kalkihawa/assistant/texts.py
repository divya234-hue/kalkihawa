"""Every fixed sentence the assistant can say, in English, Hindi and Hinglish (Hindi in Latin letters).

The fixed template is built ONLY from these sentences and the tool results, so its numbers always come from
get_forecast. Hindi and Hinglish are marked REVIEW = "pending" for the project owner to check.
"""
REVIEW = {"hi": "pending", "hinglish": "pending"}

CITY_HI = {  # same spellings as frontend/src/i18n/strings.ts (also pending review there)
    "Jaipur": "जयपुर", "Delhi": "दिल्ली", "Mumbai": "मुंबई", "Kolkata": "कोलकाता", "Chennai": "चेन्नई",
    "Bengaluru": "बेंगलुरु", "Hyderabad": "हैदराबाद", "Lucknow": "लखनऊ", "Patna": "पटना", "Ahmedabad": "अहमदाबाद",
}
CATEGORY = {  # the website's names (frontend/src/i18n/strings.ts); Hinglish uses the English names, as the site does
    "Good": {"hi": "अच्छा", "hinglish": "Good"},
    "Satisfactory": {"hi": "संतोषजनक", "hinglish": "Satisfactory"},
    "Moderate": {"hi": "मध्यम", "hinglish": "Moderate"},
    "Poor": {"hi": "ख़राब", "hinglish": "Poor"},
    "Very Poor": {"hi": "बहुत ख़राब", "hinglish": "Very Poor"},
    "Severe": {"hi": "गंभीर", "hinglish": "Severe"},
}
REASON_GROUP = {
    "todays_level": {"en": "Today's AQI level", "hi": "आज का AQI स्तर", "hinglish": "aaj ka AQI level"},
    # the same reason for TODAY's forecast (daytime): the level of the bulletin it was made from
    "bulletin_level": {"en": "The measured AQI level of {date}", "hi": "{date} का मापा गया AQI स्तर",
                       "hinglish": "{date} ka measured AQI level"},
    "recent_aqi": {"en": "AQI of the last 7 days", "hi": "पिछले 7 दिनों का AQI", "hinglish": "pichhle 7 din ka AQI"},
    "temperature": {"en": "Forecast temperature", "hi": "तापमान का पूर्वानुमान", "hinglish": "temperature ka forecast"},
    "humidity": {"en": "Forecast humidity", "hi": "नमी का पूर्वानुमान", "hinglish": "humidity ka forecast"},
    "wind_speed": {"en": "Forecast wind speed", "hi": "हवा की रफ़्तार का पूर्वानुमान", "hinglish": "hawa ki speed ka forecast"},
    "wind_direction": {"en": "Forecast wind direction", "hi": "हवा की दिशा का पूर्वानुमान", "hinglish": "hawa ki disha ka forecast"},
    "rain": {"en": "Forecast rain", "hi": "बारिश का पूर्वानुमान", "hinglish": "baarish ka forecast"},
    "season": {"en": "Time of year", "hi": "साल का समय", "hinglish": "saal ka samay"},
    "city": {"en": "The city itself", "hi": "शहर ख़ुद", "hinglish": "shehar khud"},
}

TEXT = {
    "forecast": {
        # the category always follows the number in brackets: "150 (Moderate)", "324 (बहुत ख़राब)"
        "en": "{city}, tomorrow ({date}): predicted AQI {aqi} ({category}).",
        "hi": "{city}, कल ({date}): अनुमानित AQI {aqi} ({category})।",
        "hinglish": "{city}, kal ({date}): predicted AQI {aqi} ({category}).",
    },
    "forecast_today": {
        # daytime: TODAY's forecast, made yesterday evening (Hindi: बीती शाम, never कल शाम)
        "en": "{city}, today ({date}): predicted AQI {aqi} ({category}). This forecast was made yesterday evening.",
        "hi": "{city}, आज ({date}): अनुमानित AQI {aqi} ({category})। यह अनुमान बीती शाम बना था।",
        "hinglish": "{city}, aaj ({date}): predicted AQI {aqi} ({category}). Yeh forecast pichhli shaam bana tha.",
    },
    # the latest MEASURED AQI, always with its bulletin date; never called a forecast
    "measured_today": {
        "en": "Today's measured AQI (CPCB bulletin of {date}): {aqi} ({category}).",
        "hi": "आज का मापा गया AQI ({date} का CPCB बुलेटिन): {aqi} ({category})।",
        "hinglish": "Aaj ka measured AQI ({date} ka CPCB bulletin): {aqi} ({category}).",
    },
    "measured_earlier": {
        # daytime: the newest bulletin is from an earlier day, so it is not called today's
        "en": "Latest measured AQI (CPCB bulletin of {date}): {aqi}.",
        "hi": "सबसे ताज़ा मापा गया AQI ({date} का CPCB बुलेटिन): {aqi}।",
        "hinglish": "Sabse naya measured AQI ({date} ka CPCB bulletin): {aqi}.",
    },
    # evening, once today's CPCB bulletin is saved: a question about today starts with TODAY's MEASURED AQI
    "measured_today_lead": {
        "en": "{city}, today ({date}): measured AQI {aqi} ({category}), from today's CPCB bulletin.",
        "hi": "{city}, आज ({date}): मापा गया AQI {aqi} ({category}), आज के CPCB बुलेटिन से।",
        "hinglish": "{city}, aaj ({date}): measured AQI {aqi} ({category}), aaj ke CPCB bulletin se.",
    },
    "old_forecast": {
        # today's old forecast, only after the measured AQI and only in the past tense
        "en": "The forecast for today, made yesterday evening, had been {aqi} ({category}).",
        "hi": "आज के लिए बीती शाम बना अनुमान {aqi} ({category}) बताया गया था।",
        "hinglish": "Aaj ke liye pichhli shaam bana forecast {aqi} ({category}) bataya gaya tha.",
    },
    "tomorrow_not_ready": {
        "en": "Tomorrow's forecast for {city} is not ready yet: it arrives after about 18:20 IST. Until then, here is today's forecast.",
        "hi": "{city} के लिए कल का अनुमान अभी तैयार नहीं है: यह लगभग 18:20 IST के बाद आता है। तब तक आज का अनुमान:",
        "hinglish": "{city} ke liye kal ka forecast abhi ready nahi hai: yeh lagbhag 18:20 IST ke baad aata hai. Tab tak aaj ka forecast:",
    },
    "tomorrow_missing": {
        "en": "No forecast was saved for tomorrow for {city}. Here is today's forecast.",
        "hi": "{city} के लिए कल का अनुमान सहेजा नहीं गया। यह आज का अनुमान है:",
        "hinglish": "{city} ke liye kal ka forecast save nahi hua. Yeh aaj ka forecast hai:",
    },
    "no_today_forecast": {
        "en": "There is no forecast for today for {city}. Here is tomorrow's forecast.",
        "hi": "{city} के लिए आज का अनुमान नहीं है। यह कल का अनुमान है:",
        "hinglish": "{city} ke liye aaj ka forecast nahi hai. Yeh kal ka forecast hai:",
    },
    "warning_Alert": {
        "en": "Alert: Poor or worse air (above 200) may come.",
        "hi": "चेतावनी: ख़राब या उससे बुरी हवा (200 से ऊपर) आ सकती है।",
        "hinglish": "Alert: Poor ya usse buri hawa (200 se upar) aa sakti hai.",
    },
    "warning_Caution": {
        "en": "Caution: predicted above 100 (Moderate or worse).",
        "hi": "सावधानी: 100 से ऊपर का अनुमान (मध्यम या उससे बुरा)।",
        "hinglish": "Caution: 100 se upar ka anumaan (Moderate ya usse bura).",
    },
    "warning_none": {
        # never "safe": no warning only means the forecast is 100 or below
        "en": "No warning: the forecast is 100 or below. This is a forecast and it can be wrong.",
        "hi": "कोई चेतावनी नहीं: अनुमान 100 या उससे कम है। यह अनुमान है, ग़लत भी हो सकता है।",
        "hinglish": "Koi warning nahi: anumaan 100 ya usse kam hai. Yeh forecast hai, galat bhi ho sakta hai.",
    },
    "reasons_intro": {
        "en": "The model's reasons (not proven causes), compared with today:",
        "hi": "मॉडल के कारण (साबित हुई वजहें नहीं), आज की तुलना में:",
        "hinglish": "Model ke kaaran (saabit wajah nahi), aaj ke mukable:",
    },
    "reasons_intro_today": {
        # today's forecast: the reasons compare it with the measured AQI of the bulletin it was made from
        "en": "The model's reasons (not proven causes), compared with the measured AQI of {date}:",
        "hi": "मॉडल के कारण (साबित हुई वजहें नहीं), {date} के मापे गए AQI की तुलना में:",
        "hinglish": "Model ke kaaran (saabit wajah nahi), {date} ke measured AQI ke mukable:",
    },
    "reasons_intro_old": {
        # "why" about today once it is measured: the reasons are those of the old forecast
        "en": "The model's reasons for that forecast (not proven causes), compared with the measured AQI of {date}:",
        "hi": "उस अनुमान के लिए मॉडल के कारण (साबित हुई वजहें नहीं), {date} के मापे गए AQI की तुलना में:",
        "hinglish": "Us forecast ke liye model ke kaaran (saabit wajah nahi), {date} ke measured AQI ke mukable:",
    },
    "push_up": {"en": "{label} pushes AQI up by {size}", "hi": "{label} AQI को {size} ऊपर धकेलता है",
                "hinglish": "{label} AQI ko {size} upar dhakelta hai"},
    "push_down": {"en": "{label} pushes AQI down by {size}", "hi": "{label} AQI को {size} नीचे धकेलता है",
                  "hinglish": "{label} AQI ko {size} neeche dhakelta hai"},
    "health": {
        "en": "CPCB's health statement for {category} air: \"{statement}\" (source: CPCB daily AQI bulletin).",
        # Hindi: CPCB's exact English sentence, introduced as such; never a translation
        "hi": "{category} श्रेणी के लिए CPCB का मूल अंग्रेज़ी कथन: \"{statement}\" (स्रोत: CPCB दैनिक AQI बुलेटिन)।",
        "hinglish": "{category} ke liye CPCB ka original English statement: \"{statement}\" (source: CPCB daily AQI bulletin).",
    },
    "health_today": {
        # both sentences are given (no single day named): this one is for today's measured AQI
        "en": "CPCB's health statement for today's measured AQI ({category}): \"{statement}\" (source: CPCB daily AQI bulletin).",
        "hi": "आज के मापे गए AQI ({category}) के लिए CPCB का मूल अंग्रेज़ी कथन: \"{statement}\" (स्रोत: CPCB दैनिक AQI बुलेटिन)।",
        "hinglish": "Aaj ke measured AQI ({category}) ke liye CPCB ka original English statement: \"{statement}\" (source: CPCB daily AQI bulletin).",
    },
    "health_tomorrow": {
        # today's measured category differs from tomorrow's forecast: say which day CPCB's sentence is for
        "en": "CPCB's health statement for tomorrow's forecast ({category}): \"{statement}\" (source: CPCB daily AQI bulletin).",
        "hi": "कल के अनुमान ({category}) के लिए CPCB का मूल अंग्रेज़ी कथन: \"{statement}\" (स्रोत: CPCB दैनिक AQI बुलेटिन)।",
        "hinglish": "Kal ke forecast ({category}) ke liye CPCB ka original English statement: \"{statement}\" (source: CPCB daily AQI bulletin).",
    },
    "no_medical": {
        "en": "I can't give medical advice, a diagnosis or medicine advice. Please ask a doctor.",
        "hi": "यहाँ डॉक्टरी सलाह, जाँच या दवा की सलाह नहीं दी जाती। कृपया डॉक्टर से पूछें।",
        "hinglish": "Yahan medical advice, diagnosis ya dawai ki salah nahi di jaati. Kripya doctor se poochhein.",
    },
    "no_forecast": {
        # neither today's nor tomorrow's exists, and tomorrow's is still to come
        "en": "There is no forecast for {city} for today, and tomorrow's is not ready yet. It is made after about 18:20 IST, once today's CPCB bulletin is out.",
        "hi": "{city} के लिए आज का अनुमान नहीं है, और कल का अनुमान अभी तैयार नहीं है। यह शाम लगभग 18:20 IST के बाद, आज का CPCB बुलेटिन आने पर बनता है।",
        "hinglish": "{city} ke liye aaj ka forecast nahi hai, aur kal ka forecast abhi ready nahi hai. Yeh lagbhag 18:20 IST ke baad, aaj ka CPCB bulletin aane par banta hai.",
    },
    "no_forecast_missing": {
        "en": "There is no forecast for {city} for today or tomorrow.",
        "hi": "{city} के लिए आज या कल का कोई अनुमान नहीं है।",
        "hinglish": "{city} ke liye aaj ya kal ka koi forecast nahi hai.",
    },
    "which_city": {
        # no city named: the assistant asks, it never chooses one, and does not list the cities
        "en": "Which city do you mean? Please name the city.",
        "hi": "किस शहर के बारे में जानना है? कृपया शहर का नाम लिखें।",
        "hinglish": "Kis shehar ke baare mein jaanna hai? Kripya shehar ka naam likhein.",
    },
    "cannot_decide": {
        # "can children play outside?": the forecast cannot make that decision
        "en": "The forecast cannot decide this for you, but here is what it says.",
        "hi": "यह फ़ैसला अनुमान से नहीं हो सकता, पर अनुमान यह कहता है।",
        "hinglish": "Yeh faisla forecast se nahi ho sakta, par forecast yeh kehta hai.",
    },
    "unknown_city": {
        # only when the user asks which cities are covered, or names a city KalKiHawa does not have
        "en": "Which city do you mean? KalKiHawa only covers these 10 cities: {cities}.",
        "hi": "किस शहर के बारे में जानना है? कल की हवा सिर्फ़ इन 10 शहरों के लिए है: {cities}।",
        "hinglish": "Kis shehar ke baare mein jaanna hai? KalKiHawa sirf in 10 shehron ke liye hai: {cities}.",
    },
    "off_topic": {
        "en": "I can only answer questions about the air quality forecast (today and tomorrow) for 10 Indian cities.",
        "hi": "यहाँ सिर्फ़ 10 भारतीय शहरों की हवा के अनुमान (आज और कल) से जुड़े सवालों के जवाब दिए जाते हैं।",
        "hinglish": "Yahan sirf 10 Indian shehron ki hawa ke forecast (aaj aur kal) se jude sawalon ke jawab diye jaate hain.",
    },
    "compare_worst": {
        "en": "Of these, {city} has the highest predicted AQI for tomorrow: {aqi} ({category}).",
        "hi": "इनमें कल का सबसे ज़्यादा अनुमानित AQI {city} का है: {aqi} ({category})।",
        "hinglish": "Inmein kal ka sabse zyada predicted AQI {city} ka hai: {aqi} ({category}).",
    },
    "compare_same": {
        "en": "{cities} have the same predicted AQI for tomorrow: {aqi} ({category}).",
        "hi": "{cities} का कल का अनुमानित AQI एक जैसा है: {aqi} ({category})।",
        "hinglish": "{cities} ka kal ka predicted AQI ek jaisa hai: {aqi} ({category}).",
    },
    "compare_worst_today": {
        "en": "Of these, {city} has the highest predicted AQI for today: {aqi} ({category}).",
        "hi": "इनमें आज का सबसे ज़्यादा अनुमानित AQI {city} का है: {aqi} ({category})।",
        "hinglish": "Inmein aaj ka sabse zyada predicted AQI {city} ka hai: {aqi} ({category}).",
    },
    "compare_same_today": {
        "en": "{cities} have the same predicted AQI for today: {aqi} ({category}).",
        "hi": "{cities} का आज का अनुमानित AQI एक जैसा है: {aqi} ({category})।",
        "hinglish": "{cities} ka aaj ka predicted AQI ek jaisa hai: {aqi} ({category}).",
    },
    "compare_worst_measured": {
        "en": "Of these, {city} has the highest measured AQI today: {aqi} ({category}).",
        "hi": "इनमें आज का सबसे ज़्यादा मापा गया AQI {city} का है: {aqi} ({category})।",
        "hinglish": "Inmein aaj ka sabse zyada measured AQI {city} ka hai: {aqi} ({category}).",
    },
    "compare_same_measured": {
        "en": "{cities} have the same measured AQI today: {aqi} ({category}).",
        "hi": "{cities} का आज का मापा गया AQI एक जैसा है: {aqi} ({category})।",
        "hinglish": "{cities} ka aaj ka measured AQI ek jaisa hai: {aqi} ({category}).",
    },
    "compare_not_same_kind": {
        # a measured AQI is never ranked against a forecast
        "en": "Some of these are measured values and some are forecasts, so they are not compared.",
        "hi": "इनमें कुछ मापे गए मान हैं और कुछ अनुमान, इसलिए इनकी तुलना नहीं की गई।",
        "hinglish": "Inmein kuch measured values hain aur kuch forecasts, isliye inki tulna nahi ki gayi.",
    },
    "compare_different_days": {
        # numbers for different days are never ranked against each other
        "en": "These forecasts are for different days, so they are not compared.",
        "hi": "ये अनुमान अलग-अलग दिनों के हैं, इसलिए इनकी तुलना नहीं की गई।",
        "hinglish": "Yeh forecasts alag-alag dinon ke hain, isliye inki tulna nahi ki gayi.",
    },
    "unavailable": {
        "en": "The forecast service is not reachable right now. Please try again later.",
        "hi": "अनुमान की सेवा अभी उपलब्ध नहीं है। कृपया बाद में फिर कोशिश करें।",
        "hinglish": "Forecast service abhi available nahi hai. Kripya baad mein try karein.",
    },
}
