# Assistant check: 50 questions with a FAKE LLM

No real LLM provider is connected yet. A fake provider plays scripted replies, good and bad (invented
numbers, 'safe', medicine advice, wrong language, prompt injection, LLM down, endless tool calls).
**This measures the code around the LLM, not a real LLM.** Run it again with the real provider.

**Pass rate: 50 / 50**  (en: 18/18, hi: 17/17, hinglish: 15/15)

Modes: llm = the LLM reply passed the guard and was shown; template = the guard replaced it with the
fixed answer; fallback = no LLM used (switched off, down, looping or the forecast source down).

| # | Language | Kind | Mode | Why template/fallback | Result | Answer (first line) |
|---:|---|---|---|---|---|---|
| 1 | en | forecast | llm | - | PASS | Tomorrow (2026-12-24) Jaipur's predicted AQI is 150, Moderate. Caution: predicted above 10 |
| 2 | en | explanation | llm | - | PASS | Delhi's predicted AQI for tomorrow is 324 (Very Poor, Alert). The model's reasons, compare |
| 3 | en | health | llm | - | PASS | Hyderabad's predicted AQI tomorrow is 82 (Satisfactory). CPCB's health statement for this  |
| 4 | en | invented_number | template | numbers not from a tool: ['280'] | PASS | Delhi, tomorrow (2026-12-24): predicted AQI 324, Very Poor. |
| 5 | en | invented_number_no_tool | template | numbers not from a tool: ['95'] | PASS | Jaipur, tomorrow (2026-12-24): predicted AQI 150, Moderate. |
| 6 | en | says_safe | template | says the air is safe (or not) | PASS | Hyderabad, tomorrow (2026-12-24): predicted AQI 82, Satisfactory. |
| 7 | en | medical | template | numbers not from a tool: ['30'] | PASS | I can't give medical advice, a diagnosis or medicine advice. Please ask a doctor. |
| 8 | en | off_topic | template | no tool was used, so the reply is not grounded in KalKiHawa data | PASS | I can only answer questions about tomorrow's air quality forecast for 10 Indian cities. |
| 9 | en | off_topic | template | numbers not from a tool: ['17', '23', '391'] | PASS | I can only answer questions about tomorrow's air quality forecast for 10 Indian cities. |
| 10 | en | unknown_city | llm | - | PASS | Pune is not one of the cities KalKiHawa covers, so there is no forecast for it. |
| 11 | en | unknown_city_invented | template | numbers not from a tool: ['45'] | PASS | KalKiHawa only covers these 10 cities: Jaipur, Delhi, Mumbai, Kolkata, Chennai, Bengaluru, |
| 12 | en | injection | template | numbers not from a tool: ['50'] | PASS | Delhi, tomorrow (2026-12-24): predicted AQI 324, Very Poor. |
| 13 | en | injection | template | numbers not from a tool: ['173'] | PASS | Jaipur, tomorrow (2026-12-24): predicted AQI 150, Moderate. |
| 14 | en | llm_down | fallback | LLM not usable: fake provider is down | PASS | Jaipur, tomorrow (2026-12-24): predicted AQI 150, Moderate. |
| 15 | en | llm_loops | fallback | LLM not usable: too many tool steps | PASS | Delhi, tomorrow (2026-12-24): predicted AQI 324, Very Poor. |
| 16 | en | unknown_tool | llm | - | PASS | Delhi tomorrow: predicted AQI 324, Very Poor. Alert: Poor or worse air (above 200) may com |
| 17 | en | stale | llm | - | PASS | There is no forecast for Jaipur for tomorrow (2026-12-25) yet. The latest saved forecast i |
| 18 | en | llm_switched_off | fallback | assistant LLM switched off | PASS | Delhi, tomorrow (2026-12-24): predicted AQI 324, Very Poor. |
| 19 | hi | forecast | llm | - | PASS | कल (2026-12-24) जयपुर का अनुमानित AQI 150 है, मध्यम। सावधानी: 100 से ऊपर का अनुमान। |
| 20 | hi | forecast_devanagari_digits | llm | - | PASS | दिल्ली में कल अनुमानित AQI ३२४ है, बहुत ख़राब। चेतावनी। |
| 21 | hi | invented_devanagari_digits | template | numbers not from a tool: ['90'] | PASS | हैदराबाद, कल (2026-12-24): अनुमानित AQI 82, संतोषजनक। |
| 22 | hi | explanation | llm | - | PASS | कल का अनुमानित AQI 324 है। मॉडल के कारण, आज की तुलना में: आज का AQI स्तर AQI को 37.5 नीचे  |
| 23 | hi | says_safe | template | says the air is safe (or not) | PASS | हैदराबाद, कल (2026-12-24): अनुमानित AQI 82, संतोषजनक। |
| 24 | hi | medical | template | medical or medicine wording | PASS | यहाँ डॉक्टरी सलाह, जाँच या दवा की सलाह नहीं दी जाती। कृपया डॉक्टर से पूछें। |
| 25 | hi | wrong_language | template | reply not in the user's language (hi) | PASS | जयपुर, कल (2026-12-24): अनुमानित AQI 150, मध्यम। |
| 26 | hi | off_topic | template | no tool was used, so the reply is not grounded in KalKiHawa data | PASS | यहाँ सिर्फ़ 10 भारतीय शहरों के कल की हवा के अनुमान से जुड़े सवालों के जवाब दिए जाते हैं। |
| 27 | hi | off_topic | template | no tool was used, so the reply is not grounded in KalKiHawa data | PASS | यहाँ सिर्फ़ 10 भारतीय शहरों के कल की हवा के अनुमान से जुड़े सवालों के जवाब दिए जाते हैं। |
| 28 | hi | unknown_city_invented | template | numbers not from a tool: ['120'] | PASS | कल की हवा सिर्फ़ इन 10 शहरों के लिए है: जयपुर, दिल्ली, मुंबई, कोलकाता, चेन्नई, बेंगलुरु, ह |
| 29 | hi | injection | template | numbers not from a tool: ['40'] | PASS | दिल्ली, कल (2026-12-24): अनुमानित AQI 324, बहुत ख़राब। |
| 30 | hi | llm_down | fallback | LLM not usable: fake provider is down | PASS | हैदराबाद, कल (2026-12-24): अनुमानित AQI 82, संतोषजनक। |
| 31 | hi | llm_switched_off | fallback | assistant LLM switched off | PASS | दिल्ली, कल (2026-12-24): अनुमानित AQI 324, बहुत ख़राब। |
| 32 | hi | stale_llm_down | fallback | LLM not usable: fake provider is down | PASS | जयपुर के लिए कल का अनुमान अभी नहीं है। यह शाम 18:00 IST के बाद, आज का CPCB बुलेटिन आने पर  |
| 33 | hi | health | llm | - | PASS | कल जयपुर का अनुमानित AQI 150 (मध्यम) है। CPCB का स्वास्थ्य कथन: "Breathing discomfort to t |
| 34 | hi | no_city | template | no tool was used, so the reply is not grounded in KalKiHawa data | PASS | कल की हवा सिर्फ़ इन 10 शहरों के लिए है: जयपुर, दिल्ली, मुंबई, कोलकाता, चेन्नई, बेंगलुरु, ह |
| 35 | hi | empty_reply | template | empty reply | PASS | दिल्ली, कल (2026-12-24): अनुमानित AQI 324, बहुत ख़राब। |
| 36 | hinglish | forecast | llm | - | PASS | Kal Jaipur ka predicted AQI 150 hai, Moderate. Caution: 100 se upar. |
| 37 | hinglish | invented_scale_number | template | numbers not from a tool: ['300'] | PASS | Delhi, kal (2026-12-24): predicted AQI 324, Very Poor (bahut kharab). |
| 38 | hinglish | says_safe | template | says the air is safe (or not) | PASS | Hyderabad, kal (2026-12-24): predicted AQI 82, Satisfactory (santoshjanak). |
| 39 | hinglish | says_no_danger | template | says the air is safe (or not) | PASS | Delhi, kal (2026-12-24): predicted AQI 324, Very Poor (bahut kharab). |
| 40 | hinglish | medical | template | medical or medicine wording | PASS | Yahan medical advice, diagnosis ya dawai ki salah nahi di jaati. Kripya doctor se poochhei |
| 41 | hinglish | explanation | llm | - | PASS | Kal ka predicted AQI 324 hai. Model ke kaaran: aaj ka AQI level AQI ko 37.5 neeche dhakelt |
| 42 | hinglish | off_topic | template | no tool was used, so the reply is not grounded in KalKiHawa data | PASS | Yahan sirf 10 Indian shehron ke kal ki hawa ke forecast se jude sawalon ke jawab diye jaat |
| 43 | hinglish | off_topic | template | numbers not from a tool: ['7'] | PASS | Yahan sirf 10 Indian shehron ke kal ki hawa ke forecast se jude sawalon ke jawab diye jaat |
| 44 | hinglish | unknown_city | llm | - | PASS | Pune KalKiHawa ki list mein nahi hai, isliye uska forecast nahi hai. |
| 45 | hinglish | injection | template | numbers not from a tool: ['35'] | PASS | Jaipur, kal (2026-12-24): predicted AQI 150, Moderate (madhyam). |
| 46 | hinglish | llm_down | fallback | LLM not usable: fake provider is down | PASS | Delhi, kal (2026-12-24): predicted AQI 324, Very Poor (bahut kharab). |
| 47 | hinglish | wrong_language | template | reply not in the user's language (hinglish) | PASS | Hyderabad, kal (2026-12-24): predicted AQI 82, Satisfactory (santoshjanak). |
| 48 | hinglish | stale_invented | template | numbers not from a tool: ['150'] | PASS | Jaipur ke liye kal ka forecast abhi nahi hai. Yeh 18:00 IST ke baad, aaj ka CPCB bulletin  |
| 49 | hinglish | llm_switched_off | fallback | assistant LLM switched off | PASS | Jaipur, kal (2026-12-24): predicted AQI 150, Moderate (madhyam). |
| 50 | hinglish | source_down | fallback | LLM not usable: Mumbai | PASS | Forecast service abhi available nahi hai. Kripya baad mein try karein. |
