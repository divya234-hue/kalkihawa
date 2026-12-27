// ALL text on the website lives in this one file, in English and Hindi.
// hiReview: 'pending' marks a Hindi string that still needs a human check. Change it to 'ok' once reviewed.
// Numbers are never written here: they come from the API and are passed in. The only numbers in this file are
// the fixed rules of the project (CPCB band limits, the 100 / 190 / 200 warning lines, the 18:00 and 21:00 IST times).

export type Lang = 'en' | 'hi';
type Review = 'pending' | 'ok';
type Entry<T> = { en: T; hi: T; hiReview: Review };

const entry = <T,>(en: T, hi: T, hiReview: Review = 'pending'): Entry<T> => ({ en, hi, hiReview });

export const strings = {
  // ---- top bar ----
  siteName: entry('KalKiHawa', 'कल की हवा'),
  cityLabel: entry('City', 'शहर'),
  languageLabel: entry('Language', 'भाषा'),

  // ---- hero: tomorrow's forecast ----
  tomorrowOn: entry((date: string) => `Tomorrow, ${date}`, (date: string) => `कल, ${date}`),
  // ---- hero: TODAY's forecast, shown in the daytime until tomorrow's is made ----
  todayOn: entry((date: string) => `Today, ${date}`, (date: string) => `आज, ${date}`, 'ok'),
  todayKicker: entry("Today's forecast, made yesterday evening", 'आज का अनुमान, जो बीती शाम बना था', 'ok'),
  tomorrowLater: entry("Tomorrow's forecast arrives after about 18:20 IST.", 'कल का अनुमान शाम लगभग 18:20 IST के बाद आएगा।', 'ok'),
  heroScreenReaderToday: entry(
    (city: string, aqi: number, category: string) => `${city}, today (forecast made yesterday evening): predicted AQI ${aqi}, ${category}.`,
    (city: string, aqi: number, category: string) => `${city}, आज (बीती शाम बना अनुमान): अनुमानित AQI ${aqi}, ${category}।`, 'ok'
  ),
  baseLine: entry(
    (date: string, base: number, diff: number) => `AQI in the ${date} bulletin: ${base}. `
      + (diff === 0 ? 'Today is predicted about the same.' : `Today is predicted ${Math.abs(diff)} ${diff > 0 ? 'higher' : 'lower'}.`),
    (date: string, base: number, diff: number) => `${date} के बुलेटिन में AQI: ${base}। `
      + (diff === 0 ? 'आज लगभग इतना ही रहने का अनुमान है।' : `आज ${Math.abs(diff)} ${diff > 0 ? 'ज़्यादा' : 'कम'} रहने का अनुमान है।`), 'ok'
  ),
  predictedAqiLabel: entry('Predicted AQI', 'अनुमानित AQI'),
  heroScreenReader: entry(
    (city: string, aqi: number, category: string) => `${city}, tomorrow: predicted AQI ${aqi}, ${category}.`,
    (city: string, aqi: number, category: string) => `${city}, कल: अनुमानित AQI ${aqi}, ${category}।`,
  ),
  todayLine: entry(
    (today: number, diff: number) => `Today's AQI: ${today}. ` + (diff === 0 ? 'Tomorrow is predicted about the same.'
      : `Tomorrow is predicted ${Math.abs(diff)} ${diff > 0 ? 'higher' : 'lower'}.`),
    (today: number, diff: number) => `आज का AQI: ${today}। ` + (diff === 0 ? 'कल लगभग इतना ही रहने का अनुमान है।'
      : `कल ${Math.abs(diff)} ${diff > 0 ? 'ज़्यादा' : 'कम'} रहने का अनुमान है।`),
  ),
  lateNote: entry('This forecast was saved after 21:00 IST, so it does not count in the live accuracy.',
    'यह अनुमान 21:00 IST के बाद सहेजा गया, इसलिए यह लाइव सटीकता में नहीं गिना जाता।'),
  scaleLabel: entry(
    (aqi: number, category: string, min: number, max: number) =>
      `AQI scale from 0 to 500. ${aqi} is in the ${category} band, ${min} to ${max}.`,
    (aqi: number, category: string, min: number, max: number) =>
      `AQI पैमाना 0 से 500 तक। ${aqi} ${category} श्रेणी (${min} से ${max}) में है।`,
  ),

  // Warnings. "No warning" never says the air is safe: it only says what was predicted.
  warning: {
    Alert: entry('Alert', 'चेतावनी'),
    Caution: entry('Caution', 'सावधानी'),
    none: entry('No warning', 'कोई चेतावनी नहीं'),
  },
  warningDetail: {
    // Alert with a prediction above 200
    alertPoor: entry('Poor or worse air is predicted: above 200.', 'ख़राब या उससे भी बदतर हवा का अनुमान है: 200 से ऊपर।'),
    // Alert with a prediction from 191 to 200
    alertEarly: entry(
      'Predicted above 190, but not above 200. The Alert starts early because the model often predicts high days too low.',
      '190 से ऊपर, पर 200 से ऊपर नहीं, का अनुमान है। चेतावनी पहले से दी जाती है, क्योंकि मॉडल अक्सर ज़्यादा प्रदूषण वाले दिनों का अनुमान कम लगाता है।'),
    Caution: entry('Predicted above 100, in the Moderate band (101 to 200).', '100 से ऊपर का अनुमान है, मध्यम श्रेणी में (101 से 200)।'),
    none: entry('Predicted at 100 or below. This is a forecast, and it can be wrong.',
      '100 या उससे कम का अनुमान है। यह एक अनुमान है, और ग़लत भी हो सकता है।'),
  },

  // ---- hero: when there is no forecast to show ----
  loadingForecast: entry((city: string) => `Loading the forecast for ${city}…`,
    (city: string) => `${city} का अनुमान लोड हो रहा है…`),
  wakingTitle: entry('The server is waking up', 'सर्वर चालू हो रहा है'),
  wakingDetail: entry(
    (seconds: number) => `The free server sleeps when nobody has used it for a while, and takes about a minute to start. This page keeps trying for up to ${seconds} seconds.`,
    (seconds: number) => `मुफ़्त सर्वर कुछ देर इस्तेमाल न होने पर बंद हो जाता है, और चालू होने में लगभग एक मिनट लगता है। यह पेज ${seconds} सेकंड तक कोशिश करता रहेगा।`),
  staleTitle: entry('No forecast for tomorrow', 'कल का अनुमान नहीं है'),
  notYet: entry(
    (tomorrow: string) => `There is no forecast for tomorrow (${tomorrow}) yet. It is made after about 18:20 IST, once today's CPCB bulletin is out.`,
    (tomorrow: string) => `कल (${tomorrow}) का अनुमान अभी नहीं बना है। यह शाम लगभग 18:20 IST के बाद बनता है, जब आज का CPCB बुलेटिन आ जाता है।`),
  missing: entry((tomorrow: string) => `No forecast was saved for tomorrow (${tomorrow}).`,
    (tomorrow: string) => `कल (${tomorrow}) का कोई अनुमान सहेजा नहीं गया।`),
  latestSaved: entry(
    (date: string) => `The latest saved forecast is for ${date}. It is not shown here, because it is older than today.`,
    (date: string) => `सबसे नया सहेजा गया अनुमान ${date} का है। वह यहाँ नहीं दिखाया गया, क्योंकि वह आज से पुराना है।`),
  noneSaved: entry('No forecast has been saved for this city yet.', 'इस शहर का अभी तक कोई अनुमान सहेजा नहीं गया है।'),
  apiDownTitle: entry("Can't reach the KalKiHawa server", 'KalKiHawa सर्वर से संपर्क नहीं हो पा रहा'),
  apiDownDetail: entry('No forecast can be shown until it answers. Nothing on this page is guessed.',
    'जब तक सर्वर जवाब नहीं देता, कोई अनुमान नहीं दिखाया जा सकता। इस पेज पर कुछ भी अंदाज़े से नहीं भरा जाता।'),
  dbDownTitle: entry('The forecast database is not answering', 'अनुमान का डेटाबेस जवाब नहीं दे रहा'),
  tooManyTitle: entry('Too many requests', 'बहुत ज़्यादा अनुरोध'),
  tooManyDetail: entry('Please wait a minute, then try again.', 'कृपया एक मिनट रुकें, फिर से कोशिश करें।'),
  unknownCityTitle: entry('City not found', 'शहर नहीं मिला'),
  unknownCity: entry((name: string) => `There is no forecast for “${name}”. Choose one of the cities in the list.`,
    (name: string) => `“${name}” के लिए कोई अनुमान नहीं है। सूची में से कोई शहर चुनें।`),
  retry: entry('Try again', 'फिर से कोशिश करें'),
  sectionError: entry('This part could not be loaded.', 'यह हिस्सा लोड नहीं हो सका।'),
  loading: entry('Loading…', 'लोड हो रहा है…'),

  noneToday: entry('There is no forecast for today either.', 'आज का अनुमान भी नहीं है।', 'ok'),

  // ---- the model's reasons ----
  reasonsTitle: entry("The model's reasons", 'मॉडल के कारण'),
  reasonsIntro: entry(
    "These are the model's reasons, not proven causes. The model predicts the change from today's AQI, so each reason pushes tomorrow's AQI up or down compared with today.",
    'ये मॉडल के कारण हैं, साबित हुई वजहें नहीं। मॉडल आज के AQI से बदलाव का अनुमान लगाता है, इसलिए हर कारण कल के AQI को आज की तुलना में ऊपर या नीचे धकेलता है।'),
  todaysLevelTitle: entry("Today's level, on its own", 'आज का स्तर, अलग से'),
  // today's forecast: everything is compared with the bulletin it was made from (yesterday's)
  reasonsIntroToday: entry(
    (date: string) => `These are the model's reasons, not proven causes. This forecast was made from the bulletin of ${date}, so each reason pushes today's AQI up or down compared with ${date}.`,
    (date: string) => `ये मॉडल के कारण हैं, साबित हुई वजहें नहीं। यह अनुमान ${date} के बुलेटिन से बना, इसलिए हर कारण आज के AQI को ${date} की तुलना में ऊपर या नीचे धकेलता है।`, 'ok'),
  baseLevelTitle: entry((date: string) => `The level on ${date}, on its own`, (date: string) => `${date} का स्तर, अलग से`, 'ok'),
  baseLevelGroup: entry((date: string) => `AQI level on ${date}`, (date: string) => `${date} का AQI स्तर`, 'ok'),
  todayWord: entry('today', 'आज', 'ok'),
  topReasonsTitle: entry('The 3 biggest other reasons', 'बाकी में से 3 सबसे बड़े कारण'),
  reasonGroup: {
    todays_level: entry("Today's AQI level", 'आज का AQI स्तर'),
    recent_aqi: entry('AQI of the last 7 days', 'पिछले 7 दिनों का AQI'),
    temperature: entry('Forecast temperature', 'तापमान का पूर्वानुमान'),
    humidity: entry('Forecast humidity', 'नमी का पूर्वानुमान'),
    wind_speed: entry('Forecast wind speed', 'हवा की रफ़्तार का पूर्वानुमान'),
    wind_direction: entry('Forecast wind direction', 'हवा की दिशा का पूर्वानुमान'),
    rain: entry('Forecast rain', 'बारिश का पूर्वानुमान'),
    season: entry('Time of year', 'साल का समय'),
    city: entry('The city itself', 'शहर ख़ुद'),
  } as Record<string, Entry<string>>,
  push: {
    // ref: "today" (tomorrow's forecast) or the bulletin date (today's forecast)
    up: entry((size: string, ref: string) => `pushes AQI up by ${size} compared with ${ref}`,
      (size: string, ref: string) => `AQI को ${ref} की तुलना में ${size} ऊपर धकेलता है`),
    down: entry((size: string, ref: string) => `pushes AQI down by ${size} compared with ${ref}`,
      (size: string, ref: string) => `AQI को ${ref} की तुलना में ${size} नीचे धकेलता है`),
    none: entry((_size: string, ref: string) => `has almost no effect compared with ${ref}`,
      (_size: string, ref: string) => `${ref} की तुलना में लगभग कोई असर नहीं`),
  },
  directionWord: {
    up: entry('up', 'ऊपर'),
    down: entry('down', 'नीचे'),
    none: entry('no effect', 'कोई असर नहीं'),
  },
  otherReasons: entry((total: string) => `All other inputs together: ${total}`, (total: string) => `बाकी सभी इनपुट मिलाकर: ${total}`),
  addsUp: entry(
    (today: number, change: string, predicted: number) =>
      `Added up: today's ${today}, with a change of ${change}, gives the ${predicted} predicted for tomorrow.`,
    (today: number, change: string, predicted: number) =>
      `सब जोड़कर: आज का ${today}, और बदलाव ${change}, से कल का अनुमान ${predicted} बनता है।`),
  addsUpToday: entry(
    (date: string, base: number, change: string, predicted: number) =>
      `Added up: ${base} in the bulletin of ${date}, with a change of ${change}, gives the ${predicted} predicted for today.`,
    (date: string, base: number, change: string, predicted: number) =>
      `सब जोड़कर: ${date} के बुलेटिन का ${base}, और बदलाव ${change}, से आज का अनुमान ${predicted} बनता है।`, 'ok'),
  noReasons: entry('There are no reasons to show without a current forecast.', 'मौजूदा अनुमान के बिना दिखाने को कोई कारण नहीं है।', 'ok'),

  // ---- all cities ----
  citiesTitle: entry((n: number) => `All ${n} cities, tomorrow`, (n: number) => `सभी ${n} शहर, कल`),
  citiesTitleNoCount: entry('All cities, tomorrow', 'सभी शहर, कल'),
  citiesTitleToday: entry((n: number) => `All ${n} cities, today`, (n: number) => `सभी ${n} शहर, आज`, 'ok'),
  citiesIntroToday: entry(
    "Today's forecasts, made yesterday evening. Tomorrow's arrive after about 18:20 IST. Worst first. Choose a city to see its forecast above.",
    'आज के अनुमान, जो बीती शाम बने थे। कल के अनुमान शाम लगभग 18:20 IST के बाद आएँगे। सबसे ख़राब पहले। ऊपर किसी शहर का अनुमान देखने के लिए उसे चुनें।', 'ok'),
  cityTodaysForecast: entry("today's forecast", 'आज का अनुमान', 'ok'),
  cityBase: entry((date: string, n: number) => `bulletin ${date}: ${n}`, (date: string, n: number) => `${date} का बुलेटिन: ${n}`, 'ok'),
  citiesIntro: entry('Worst first. Choose a city to see its forecast above.', 'सबसे ख़राब पहले। ऊपर किसी शहर का अनुमान देखने के लिए उसे चुनें।'),
  cityNoForecast: entry('No forecast for tomorrow', 'कल का अनुमान नहीं'),
  cityShown: entry('shown above', 'ऊपर दिखाया गया'),
  cityToday: entry((n: number) => `today ${n}`, (n: number) => `आज ${n}`),

  // ---- predicted vs actual ----
  historyTitle: entry((city: string) => `Predicted and actual AQI, ${city}`, (city: string) => `${city}: अनुमानित और असली AQI`),
  liveTitle: entry('Live record', 'लाइव रिकॉर्ड'),
  liveIntro: entry(
    'Each forecast is saved before the day it predicts. The actual AQI is added later, from the next CPCB bulletin. Saved forecasts are never changed.',
    'हर अनुमान उस दिन से पहले सहेजा जाता है जिसका वह अनुमान है। असली AQI बाद में, अगले CPCB बुलेटिन से जोड़ा जाता है। सहेजे गए अनुमान कभी बदले नहीं जाते।'),
  liveCounts: entry((saved: number, withActual: number) => `Forecasts saved in this period: ${saved}. With a known actual AQI: ${withActual}.`,
    (saved: number, withActual: number) => `इस अवधि में सहेजे गए अनुमान: ${saved}। जिनका असली AQI पता है: ${withActual}।`),
  liveWaiting: entry((date: string) => `Waiting for the actual AQI for ${date}.`, (date: string) => `${date} के असली AQI का इंतज़ार है।`),
  liveChartLater: entry('A live chart appears once at least 2 days have an actual AQI.',
    'कम से कम 2 दिनों का असली AQI आने पर लाइव चार्ट दिखेगा।'),
  testTitle: entry('2026 test, not live', '2026 टेस्ट, लाइव नहीं'),
  testIntro: entry(
    'These predictions were made afterwards from saved data, once, with frozen settings. They show how the model would have done; they were not made in advance.',
    'ये अनुमान बाद में, सहेजे गए डेटा से, तय सेटिंग्स के साथ एक बार बनाए गए। ये दिखाते हैं कि मॉडल कैसा करता; ये पहले से नहीं बनाए गए थे।'),
  daysLabel: entry('Days shown', 'दिखाए गए दिन'),
  dayOption: entry((n: number) => `${n} days`, (n: number) => `${n} दिन`),
  seriesActual: entry('Actual AQI', 'असली AQI'),
  seriesPredicted: entry('Predicted', 'अनुमानित'),
  persistenceName: entry('Tomorrow = today', 'कल = आज'),
  showTable: entry('Show the numbers as a table', 'संख्याएँ तालिका में देखें'),
  colDate: entry('Date', 'तारीख़'),
  colError: entry('Model off by', 'मॉडल का अंतर'),
  notYetKnown: entry('not known yet', 'अभी पता नहीं'),
  chartLabel: entry(
    (city: string, n: number, from: string, to: string) =>
      `Line chart of predicted and actual AQI in ${city}, ${n} days from ${from} to ${to}. The same numbers are in the table below.`,
    (city: string, n: number, from: string, to: string) =>
      `${city} में अनुमानित और असली AQI का लाइन चार्ट, ${from} से ${to} तक ${n} दिन। यही संख्याएँ नीचे की तालिका में हैं।`),
  noRows: entry('No rows for this city in this period.', 'इस अवधि में इस शहर की कोई पंक्ति नहीं है।'),

  // ---- how good is it ----
  perfTitle: entry('How good is it?', 'यह कितना सही है?'),
  testPeriod: entry(
    (from: string, to: string, days: number, cities: number) =>
      `The 2026 test covers ${from} to ${to}: ${days} days in each of ${cities} cities, predicted afterwards and not live.`,
    (from: string, to: string, days: number, cities: number) =>
      `2026 टेस्ट ${from} से ${to} तक का है: ${cities} शहरों में से हर शहर के ${days} दिन, बाद में बनाए गए अनुमान, लाइव नहीं।`),
  maeHeadline: entry(
    (model: string, persistence: string) =>
      `On an average day in an average city, the model was off by ${model} AQI points. “Tomorrow = today” was off by ${persistence}.`,
    (model: string, persistence: string) =>
      `औसत शहर में औसत दिन पर मॉडल ${model} AQI अंक से चूका। “कल = आज” ${persistence} अंक से चूका।`),
  maeImprovement: entry(
    (gain: string, low: string, high: string) => `That is ${gain} points better, with a 95% range of ${low} to ${high}.`,
    (gain: string, low: string, high: string) => `यानी ${gain} अंक बेहतर; 95% दायरा ${low} से ${high}।`),
  perCityTitle: entry('Average error per city (lower is better)', 'हर शहर की औसत ग़लती (कम बेहतर है)'),
  colCity: entry('City', 'शहर'),
  colModel: entry('Model', 'मॉडल'),
  cityLoses: entry('model is worse here', 'यहाँ मॉडल ज़्यादा ग़लत'),
  alertsTitle: entry('Alerts in the 2026 test', '2026 टेस्ट में चेतावनियाँ'),
  alertsIntro: entry(
    (model: number, persistence: number) =>
      `The model gives an Alert above ${model}; “tomorrow = today” above ${persistence}. A day counts as an Alert day when the actual AQI is above 200 (Poor or worse).`,
    (model: number, persistence: number) =>
      `मॉडल ${model} से ऊपर चेतावनी देता है; “कल = आज” ${persistence} से ऊपर। असली AQI 200 से ऊपर (ख़राब या बदतर) हो तो वह चेतावनी वाला दिन गिना जाता है।`),
  colMethod: entry('Method', 'तरीका'),
  colCaught: entry('Alert days caught', 'पकड़े गए चेतावनी वाले दिन'),
  colFalse: entry('False alarms', 'ग़लत चेतावनियाँ'),
  ofText: entry((a: number, b: number) => `${a} of ${b}`, (a: number, b: number) => `${b} में से ${a}`),
  scopeAll: entry('All cities', 'सभी शहर'),
  scopeExDelhi: entry('All except Delhi', 'दिल्ली को छोड़कर सभी'),
  liveAccTitle: entry('Live accuracy', 'लाइव सटीकता'),
  liveTooFew: entry(
    (days: number, min: number) => `So far ${days} city-days have a known actual AQI. Live accuracy is shown once there are at least ${min}.`,
    (days: number, min: number) => `अब तक ${days} शहर-दिनों का असली AQI पता है। कम से कम ${min} होने पर लाइव सटीकता दिखाई जाएगी।`),
  liveResult: entry(
    (days: number, model: string, persistence: string) =>
      `Over ${days} live city-days, the model was off by ${model} AQI points on average; “tomorrow = today” by ${persistence}.`,
    (days: number, model: string, persistence: string) =>
      `${days} लाइव शहर-दिनों में मॉडल औसतन ${model} AQI अंक से चूका; “कल = आज” ${persistence} अंक से।`),
  weakTitle: entry('Where it is weak', 'कहाँ कमज़ोर है'),
  weakCity: entry(
    (city: string, model: string, persistence: string) =>
      `${city}: the model's average error (${model}) is larger than that of “tomorrow = today” (${persistence}).`,
    (city: string, model: string, persistence: string) =>
      `${city}: मॉडल की औसत ग़लती (${model}) “कल = आज” की ग़लती (${persistence}) से ज़्यादा है।`),
  weakAlerts: entry(
    (falseAlarms: number, alerts: number, missed: number, alertDays: number) =>
      `Outside Delhi, ${falseAlarms} of ${alerts} Alerts were false alarms, and ${missed} of ${alertDays} days above 200 were missed.`,
    (falseAlarms: number, alerts: number, missed: number, alertDays: number) =>
      `दिल्ली के बाहर ${alerts} में से ${falseAlarms} चेतावनियाँ ग़लत निकलीं, और 200 से ऊपर वाले ${alertDays} में से ${missed} दिन छूट गए।`),
  weakJumps: entry(
    (caught: number, days: number) =>
      `Sudden jumps outside Delhi (today 200 or below, tomorrow above 200): only ${caught} of ${days} were caught.`,
    (caught: number, days: number) =>
      `दिल्ली के बाहर अचानक उछाल (आज 200 या कम, कल 200 से ऊपर): ${days} में से सिर्फ़ ${caught} पकड़े गए।`),
  weakMonths: entry(
    (lost: number, of: number) => `In ${lost} of ${of} city-months, “tomorrow = today” had a smaller error than the model.`,
    (lost: number, of: number) => `${of} शहर-महीनों में से ${lost} में “कल = आज” की ग़लती मॉडल से कम रही।`),

  // ---- footer ----
  creditsTitle: entry('Data and credits', 'डेटा और श्रेय'),
  // the text around the links "CPCB" and "UrbanEmissions.info": [before, between, after]
  creditAqi: entry(
    ['AQI: daily bulletins from ', ', compiled by ', ' (GODL-India). Newer days are read from the same CPCB bulletins.'],
    ['AQI: ', ' के रोज़ाना बुलेटिन, ', ' द्वारा संकलित (GODL-India)। नए दिन इन्हीं CPCB बुलेटिन से पढ़े जाते हैं।']),
  // the text around the link "Open-Meteo.com": [before, after]
  creditWeather: entry(['Weather data by ', ' (CC BY 4.0).'], ['मौसम डेटा: ', ' (CC BY 4.0)।']),
  lastUpdated: entry((when: string) => `Forecasts last updated: ${when}.`, (when: string) => `अनुमान आख़िरी बार अपडेट हुए: ${when}।`),
  lastUpdatedUnknown: entry('Last update time not available.', 'आख़िरी अपडेट का समय उपलब्ध नहीं है।'),
  modelVersion: entry((v: string) => `Model version: ${v}.`, (v: string) => `मॉडल संस्करण: ${v}।`),
  disclaimer: entry(
    'A student project. Not an official forecast and not medical advice. For official air quality information, see CPCB.',
    'यह एक छात्र प्रोजेक्ट है। यह कोई आधिकारिक अनुमान या चिकित्सा सलाह नहीं है। आधिकारिक वायु गुणवत्ता जानकारी के लिए CPCB देखें।'),

  // ---- names the API sends in English ----
  category: {
    Good: entry('Good', 'अच्छा'),
    Satisfactory: entry('Satisfactory', 'संतोषजनक'),
    Moderate: entry('Moderate', 'मध्यम'),
    Poor: entry('Poor', 'ख़राब'),
    'Very Poor': entry('Very Poor', 'बहुत ख़राब'),
    Severe: entry('Severe', 'गंभीर'),
  } as Record<string, Entry<string>>,
  city: {
    Jaipur: entry('Jaipur', 'जयपुर'),
    Delhi: entry('Delhi', 'दिल्ली'),
    Mumbai: entry('Mumbai', 'मुंबई'),
    Kolkata: entry('Kolkata', 'कोलकाता'),
    Chennai: entry('Chennai', 'चेन्नई'),
    Bengaluru: entry('Bengaluru', 'बेंगलुरु'),
    Hyderabad: entry('Hyderabad', 'हैदराबाद'),
    Lucknow: entry('Lucknow', 'लखनऊ'),
    Patna: entry('Patna', 'पटना'),
    Ahmedabad: entry('Ahmedabad', 'अहमदाबाद'),
  } as Record<string, Entry<string>>,
  // ---- "Ask about the forecast" (the assistant; shown only when the API says it is switched on) ----
  askTitle: entry('Ask about the forecast', 'अनुमान के बारे में पूछें'),
  askIntro: entry(
    (provider: string) => `Answers are written by ${provider}, an AI service, and checked by code before they are shown. `
      + 'Your question is sent to Google, so do not type personal information such as your name, phone number or health details. '
      + 'This is not medical advice.',
    (provider: string) => `जवाब ${provider} नाम की AI सेवा लिखती है, और दिखाने से पहले कोड उन्हें जाँचता है। `
      + 'आपका सवाल Google को भेजा जाता है, इसलिए अपना नाम, फ़ोन नंबर या सेहत से जुड़ी निजी जानकारी न लिखें। '
      + 'यह डॉक्टरी सलाह नहीं है।',
  ),
  askLabel: entry('Your question', 'आपका सवाल'),
  askButton: entry('Ask', 'पूछें'),
  askExamplesLabel: entry('Or try one of these:', 'या इनमें से कोई पूछें:'),
  askExamples: entry(
    (city: string) => [`What will the AQI be in ${city} tomorrow?`, `Why is ${city}'s forecast like this?`,
      `Should children play outside in ${city} tomorrow?`],
    (city: string) => [`कल ${city} में AQI कितना रहेगा?`, `${city} का कल का अनुमान ऐसा क्यों है?`,
      `कल ${city} में बच्चों का बाहर खेलना ठीक है?`],
  ),
  // in the daytime the current forecast is today's, so the examples ask about today (Hindi: pending review)
  askExamplesToday: entry(
    (city: string) => [`What is the AQI forecast for ${city} today?`, `Why is ${city}'s forecast for today like this?`,
      `Can children play outside in ${city} today?`],
    (city: string) => [`आज ${city} में AQI कितना रहेगा?`, `${city} का आज का अनुमान ऐसा क्यों है?`,
      `आज ${city} में बच्चों का बाहर खेलना ठीक है?`],
    'pending',
  ),
  askCount: entry((n: number, max: number) => `${n} of ${max} characters`, (n: number, max: number) => `${max} में से ${n} अक्षर`),
  askLoading: entry('Getting an answer… This can take up to half a minute.', 'जवाब आ रहा है… इसमें आधा मिनट तक लग सकता है।'),
  askFromAi: entry((provider: string) => `Answer from the AI (${provider}), checked by code`,
    (provider: string) => `AI (${provider}) का जवाब, कोड से जाँचा हुआ`),
  askStandard: entry('Standard answer, built from the forecast data', 'तय जवाब, अनुमान के आँकड़ों से बना'),
  askWhyGuard: entry("The AI's reply did not pass the checks, so it is not shown.", 'AI का जवाब जाँच में पास नहीं हुआ, इसलिए वह नहीं दिखाया गया।'),
  askWhyFailed: entry('The AI could not answer just now.', 'AI से अभी जवाब नहीं मिल पाया।'),
  askWhyLimit: entry("Today's question limit has been reached, so the AI is not used.",
    'आज के सवालों की सीमा पूरी हो गई है, इसलिए AI का इस्तेमाल नहीं हुआ।'),
  askQuestionWas: entry('You asked:', 'आपका सवाल:'),
  askErrorTooMany: entry('Too many questions at once. Please wait a minute and ask again.', 'एक साथ बहुत सवाल हो गए। एक मिनट रुककर फिर पूछें।'),
  askErrorBad: entry('Please type a question first.', 'पहले एक सवाल लिखें।'),
  askErrorOff: entry('The assistant has just been switched off.', 'यह सुविधा अभी बंद कर दी गई है।'),
  askError: entry('No answer could be loaded. Please try again.', 'जवाब नहीं मिल सका। कृपया फिर से कोशिश करें।'),
  // Dates are built from these names (not from the browser), so every Hindi letter is in the font subset
  // and the spelling is the same in every browser.
  weekdays: entry(['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
    ['रविवार', 'सोमवार', 'मंगलवार', 'बुधवार', 'गुरुवार', 'शुक्रवार', 'शनिवार']),
  months: entry(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर']),
  monthsShort: entry(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
    ['जन॰', 'फ़र॰', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुल॰', 'अग॰', 'सित॰', 'अक्टू॰', 'नव॰', 'दिस॰']),
} as const;

/** Pick the language version of one entry. */
export function tr<T>(e: Entry<T>, lang: Lang): T {
  return e[lang];
}

/** Look up a name the API sends (city, category, reason group); show the API's own text if it is not in this file. */
export function trName(table: Record<string, Entry<string>>, name: string, lang: Lang): string {
  const e = table[name];
  return e ? e[lang] : name;
}

/** Hindi strings still waiting for review, with their path in this file. */
export function pendingHindi(): string[] {
  const out: string[] = [];
  const walk = (value: unknown, path: string) => {
    if (value && typeof value === 'object') {
      if ('hiReview' in value && (value as Entry<unknown>).hiReview === 'pending') out.push(path);
      else for (const [k, v] of Object.entries(value)) walk(v, path ? `${path}.${k}` : k);
    }
  };
  walk(strings, '');
  return out;
}
