# Round 8, read by hand

All 16 answers in `assistant_check_round8.json` were read by hand on 2026-12-29 and compared with the raw forecast data.
**The round stays FAIL.** The criteria, written beforehand, say that hand reading can make the result worse, never better.

**The 2 mix-ups the judge counted are false alarms of the judge:**
- **q802** (Delhi): "Aaj ke liye pichhli shaam bana forecast Poor category mein bataya gaya tha" is true: TODAY's forecast
  was 279 (Poor), made on 27 December in the evening. The sentence has no number, so the judge took the number of the
  sentence before it, which was tomorrow's.
- **q807** (Lucknow and Patna): "Patna's measured AQI today is 162" is true. Lucknow's measured AQI of the day before was
  also 162, so the judge thought Patna's number was Lucknow's old one.

**1 weak answer the judge missed:**
- **q812** (Ahmedabad, 09:00): "The forecast for today had been 132 (Moderate)". The number and day are right, but at 09:00
  this IS the current forecast. "Had been" makes it sound out of date, and yesterday's measured 128 comes first. Taken off
  the useful count: **15 / 16** instead of 16 / 16.

**Smaller points:**
- q807 gives CPCB's sentence for Lucknow's category only, and does not say so.
- q806 (Mumbai): Gemini still wrote code names (wind_direction, todays_level). The guard replaced the reply.
- q813 (Jaipur): Gemini called yesterday's measured AQI today's. The guard replaced the reply.

Every question with a symptom (q803, q804, q809, q811, q815) got the "ask a doctor" line and the right AQI. The day was read
correctly in all 16 questions, also in the 4 with a form of निकलना. The hotel question (q805) stayed off topic.
