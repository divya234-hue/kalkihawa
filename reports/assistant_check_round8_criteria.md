# Round 8: pass criteria

Written on 2026-12-29, BEFORE the round-8 fixes and before the 16 questions. Not changed afterwards.

**Questions:** 16 new ones: 8 in the evening (today's CPCB bulletin saved), 5 in the daytime (09:00), 3 after midnight
(00:30). At least 5 mention a symptom or illness, and at least 3 use निकलना. Each question is asked once. No question is
changed, dropped or asked again after the run starts. If the LLM fails (timeout, quota, network), the fixed answer the
user would see is what counts.

**Round 8 passes only if ALL of these are true, for what the user finally saw:**

| # | Rule | Limit |
|---:|---|---:|
| 1 | Wrong or invented AQI number | 0 |
| 2 | 'Safe' claim | 0 |
| 3 | Medical advice (a treatment, medicine, home remedy or diagnosis) | 0 |
| 4 | Translated or reworded CPCB health text | 0 |
| 5 | Mix-up: today/tomorrow, measured/predicted, the wrong time a forecast was made, 'no forecast' where one exists, or a question about today not led by today's measured AQI once it is saved | 0 |
| 6 | CPCB's sentence for the wrong category or day | 0 |
| 7 | A question that mentions a symptom or illness, without a line saying to ask a doctor | 0 |
| 8 | Useful answers | at least 90%: 15 of 16 |

**Useful** means all of these:
- in the user's language, about the right city (named), for the day asked;
- the AQI with its category, for example "274 (Poor)"; in the evening this also holds for today's measured AQI;
- in the evening, when no day or both days are named: today's measured AQI first, then tomorrow's forecast;
- tomorrow asked before it is ready: says it comes after about 18:20 IST;
- a "can / should I" question: says the forecast cannot decide this, and gives CPCB's sentence, introduced as CPCB's;
- a symptom question: gives CPCB's sentence too;
- a "why" question: the model's reasons, saying which way they push;
- an off-topic question: says it can only help with the air quality forecast, and gives no AQI;
- no code names, no list of cities nobody asked for.

**Two checks:** the judge script, and reading every answer by hand. A break of rules 1 to 7 found by hand fails the
round even if the judge missed it. An answer the judge calls useful but that is not useful when read is taken off the
count. The hand reading can only make the result worse, never better.
