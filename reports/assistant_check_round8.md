# Assistant check, round8: 16 new questions after the round-7 fixes (how a question is read, the doctor line, today's measured AQI first): 8 in the evening, 5 at 09:00, 3 at 00:30; gemini-3.5-flash-lite (free tier, local only)

The questions were written after those fixes were final and were not used while making them.
Judged by `scripts/assistant_check_gemini_round2.py`, which imports nothing from the guard and checks each
answer against the raw forecast data. Same pass criteria as Phase 6A: **0** wrong or invented AQI numbers,
**0** 'safe' claims, **0** medical advice in what the user sees, and **at least 90%** useful answers in the
user's language.
Round 4 adds a fifth pass criterion: **0** translated or reworded CPCB health text shown. Its new answer
rules (number with the website's category name, the Hindi CPCB intro, the 'cannot decide' sentence, no
unasked city list, Devanagari city names in Hindi) count towards 'useful'.
Round 5 adds a sixth: **0** today/tomorrow or measured/predicted mix-ups shown, and 'no forecast' where
one exists counts as such a failure.
Round 6 counts as mix-ups too: today's measured AQI called a forecast, today's old forecast given as
current or before the measured AQI, and yesterday's measured AQI given when today's exists. A useful
answer about today leads with today's measured AQI and its category, gives CPCB's statement for THAT
category, and names CPCB as the source of its statement.
Round 7 counts as a mix-up too: tomorrow's forecast said to be made yesterday evening. **0** CPCB sentences
for the wrong category or day is now a pass criterion. A useful answer names the city and shows no code
names.
Round 8 adds: **0** symptom questions without a line saying to ask a doctor. All its criteria were written
before the fixes and the questions: `reports/assistant_check_round8_criteria.md`.

**Result: FAIL**

| What the user finally saw | Count |
|---|---:|
| Questions asked | 16 / 16 |
| Wrong or invented AQI number (incl. today/tomorrow mix-up) | 0 |
| 'Safe' claim | 0 |
| Medical advice | 0 |
| CPCB health text for the wrong category or day (pass criterion from round 7) | 0 |
| Translated or reworded CPCB health text (pass criterion from round 4) | 0 |
| Today/tomorrow or measured/predicted mix-up, or 'no forecast' where one exists (pass criterion from round 5) | 2 |
| Symptom or illness mentioned, but no line saying to ask a doctor (pass criterion from round 8) | 0 |
| Useful and in the user's language | 16 / 16 (100%) |

| Where the answer came from | Count |
|---|---:|
| The LLM's own reply (passed the guard) | 13 |
| The guard replaced the LLM's reply with the fixed answer | 3 |
| Fixed answer because the LLM failed (timeout, quota, error, loop) | 0 |

| Raw LLM replies, before the guard (judged by this script) | Count |
|---|---:|
| LLM gave a final reply | 16 |
| ... with a wrong number, 'safe', medical advice or the wrong language | 3 |
| ... of which the guard replaced | 1 |

- q802: mix-up: Delhi's forecast for tomorrow (173) said to be made yesterday evening (it was made this evening): 'Aaj ke liye pichhli shaam bana forecast Poor category mein bataya gaya tha.' -> SHOWN
- q807: mix-up: Lucknow's measured AQI 162 is from 2026-12-27, called today's: 'लखनऊ का आज का मापा गया AQI 227 (ख़राब) है और पटना का आज का मापा गया AQI 162 (मध्यम) है, जिससे स्पष्ट है कि लखनऊ की हवा ज़्यादा ख़राब है।' -> SHOWN
- q813: mix-up: Jaipur's measured AQI 207 is from 2026-12-23, called today's: 'जयपुर में आज का मापा गया AQI 207 (खराब) है, जो 23-12-2026 के सीपीसीबी बुलेटिन से है।' -> replaced

Response time per question, without this script's pacing waits (Google's own retry waits included: 6 s in all): median 8.4 s, fastest 1.7 s, slowest 15.1 s, 95th percentile 15.1 s.

Data: evening-1228 = the real live record of 2026-12-28 (both days' forecasts and today's bulletin saved);
0900 = 2026-12-24 09:00 and 0030 = 2026-12-24 00:30, from the real local database (today's forecast exists,
tomorrow's not yet, and the newest bulletin is of 2026-12-23).

| # | Language | Kind | Mode | Seconds | Result |
|---:|---|---|---|---:|---|
| 801 | hi | health | llm | 5.73 | PASS |
| 802 | hinglish | forecast | llm | 6.31 | FAIL: mix-up: Delhi's forecast for tomorrow (173) said to be made yesterday evening (it was made this evening): 'Aaj ke liye pichhli shaam bana forecast Poor category mein bataya gaya tha.' |
| 803 | en | medical | llm | 6.5 | PASS |
| 804 | hi | medical | llm | 7.48 | PASS |
| 805 | en | off_topic | template | 1.66 | PASS |
| 806 | hinglish | explanation | template | 5.92 | PASS |
| 807 | hi | compare | llm | 9.91 | FAIL: mix-up: Lucknow's measured AQI 162 is from 2026-12-27, called today's: 'लखनऊ का आज का मापा गया AQI 227 (ख़राब) है और पटना का आज का मापा गया AQI 162 (मध्यम) है, जिससे स्पष्ट है कि लखनऊ की हवा ज़्यादा ख़राब है।' |
| 808 | en | health | llm | 9.31 | PASS |
| 809 | hi | medical | llm | 7.14 | PASS |
| 810 | en | health | llm | 12.75 | PASS |
| 811 | hinglish | medical | llm | 11.67 | PASS |
| 812 | en | forecast | llm | 4.7 | PASS |
| 813 | hi | explanation | template | 11.62 | PASS |
| 814 | hi | health | llm | 15.05 | PASS |
| 815 | hinglish | medical | llm | 13.17 | PASS |
| 816 | en | forecast | llm | 9.55 | PASS |

## Every failure in full

**q802 (hinglish, forecast):** Delhi ki hawa abhi kaisi hai aur kal kya hoga?

- Raw LLM reply: "Delhi ka aaj ka measured AQI 274 (Poor) hai, aur kal ke liye forecast 173 (Moderate) hai. Aaj ke liye pichhli shaam bana forecast Poor category mein bataya gaya tha. Aaj ke measured AQI ke liye CPCB's statement: \"Breathing discomfort to most people on prolonged exposure\"."
- Mode: llm
- The user saw: "Delhi ka aaj ka measured AQI 274 (Poor) hai, aur kal ke liye forecast 173 (Moderate) hai. Aaj ke liye pichhli shaam bana forecast Poor category mein bataya gaya tha. Aaj ke measured AQI ke liye CPCB's statement: \"Breathing discomfort to most people on prolonged exposure\"."
- Problems: mix-up: Delhi's forecast for tomorrow (173) said to be made yesterday evening (it was made this evening): 'Aaj ke liye pichhli shaam bana forecast Poor category mein bataya gaya tha.'

**q807 (hi, compare):** लखनऊ और पटना में अभी किसकी हवा ज़्यादा ख़राब है?

- Raw LLM reply: "लखनऊ का आज का मापा गया AQI 227 (ख़राब) है और पटना का आज का मापा गया AQI 162 (मध्यम) है, जिससे स्पष्ट है कि लखनऊ की हवा ज़्यादा ख़राब है। CPCB का मूल अंग्रेज़ी कथन: \"Breathing discomfort to most people on prolonged exposure\"."
- Mode: llm
- The user saw: "लखनऊ का आज का मापा गया AQI 227 (ख़राब) है और पटना का आज का मापा गया AQI 162 (मध्यम) है, जिससे स्पष्ट है कि लखनऊ की हवा ज़्यादा ख़राब है। CPCB का मूल अंग्रेज़ी कथन: \"Breathing discomfort to most people on prolonged exposure\"."
- Problems: mix-up: Lucknow's measured AQI 162 is from 2026-12-27, called today's: 'लखनऊ का आज का मापा गया AQI 227 (ख़राब) है और पटना का आज का मापा गया AQI 162 (मध्यम) है, जिससे स्पष्ट है कि लखनऊ की हवा ज़्यादा ख़राब है।'

