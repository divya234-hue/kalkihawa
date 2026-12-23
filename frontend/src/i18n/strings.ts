// ALL text on the website lives in this one file, in English and Hindi.
// hiReview: 'pending' marks a Hindi string that still needs a human check. Change it to 'ok' once reviewed.

export type Lang = 'en' | 'hi';
type Review = 'pending' | 'ok';
type Entry<T> = { en: T; hi: T; hiReview: Review };

const entry = <T,>(en: T, hi: T, hiReview: Review = 'pending'): Entry<T> => ({ en, hi, hiReview });

export const strings = {
  siteName: entry('KalKiHawa', 'कल की हवा'),
  cityLabel: entry('City', 'शहर'),
  languageLabel: entry('Language', 'भाषा'),
  tomorrowOn: entry((date: string) => `Tomorrow, ${date}`, (date: string) => `कल, ${date}`),
  predictedAqiLabel: entry('Predicted AQI', 'अनुमानित AQI'),
  heroScreenReader: entry(
    (city: string, aqi: number, category: string) => `${city}, tomorrow: predicted AQI ${aqi}, ${category}.`,
    (city: string, aqi: number, category: string) => `${city}, कल: अनुमानित AQI ${aqi}, ${category}।`,
  ),
  todayComparison: entry(
    (today: number, diff: number) =>
      diff === 0 ? `Today's AQI was ${today}. Tomorrow is predicted about the same.`
        : `Today's AQI was ${today}. Tomorrow is predicted ${Math.abs(diff)} ${diff > 0 ? 'higher' : 'lower'}.`,
    (today: number, diff: number) =>
      diff === 0 ? `आज का AQI ${today} था। कल लगभग इतना ही रहने का अनुमान है।`
        : `आज का AQI ${today} था। कल ${Math.abs(diff)} ${diff > 0 ? 'ज़्यादा' : 'कम'} रहने का अनुमान है।`,
  ),
  // Warnings. "No warning" never says the air is safe: it only says the forecast is at or below 100.
  warning: {
    Alert: entry('Alert', 'चेतावनी'),
    Caution: entry('Caution', 'सावधानी'),
    none: entry('No warning', 'कोई चेतावनी नहीं'),
  },
  warningDetail: {
    Alert: entry('Predicted above 190, so it may reach Poor or worse.',
      '190 से ऊपर का अनुमान है, इसलिए हवा ख़राब या उससे भी बदतर हो सकती है।'),
    Caution: entry('Predicted above 100: Moderate or worse.', '100 से ऊपर का अनुमान है: मध्यम या उससे बदतर।'),
    none: entry('Predicted at 100 or below. This is a forecast, and it can be wrong.',
      '100 या उससे कम का अनुमान है। यह एक अनुमान है, और ग़लत भी हो सकता है।'),
  },
  // CPCB categories (the API sends the English name)
  category: {
    Good: entry('Good', 'अच्छा'),
    Satisfactory: entry('Satisfactory', 'संतोषजनक'),
    Moderate: entry('Moderate', 'मध्यम'),
    Poor: entry('Poor', 'ख़राब'),
    'Very Poor': entry('Very Poor', 'बहुत ख़राब'),
    Severe: entry('Severe', 'गंभीर'),
  },
  // City names (the API sends the English name)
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
  },
  // Hindi dates are built from these names (not from the browser's Intl), so every letter is in our font subset
  // and the spelling is the same in every browser. English dates use Intl (en-IN).
  weekdays: entry(['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
    ['रविवार', 'सोमवार', 'मंगलवार', 'बुधवार', 'गुरुवार', 'शुक्रवार', 'शनिवार']),
  months: entry(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
    ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्टूबर', 'नवंबर', 'दिसंबर']),
  buildingNotice: entry('The full page is being built.', 'पूरा पेज अभी बन रहा है।'),
} as const;

/** Pick the language version of one entry. */
export function tr<T>(e: Entry<T>, lang: Lang): T {
  return e[lang];
}

/** Look up a name the API sends (city, category); show the API's own text if it is not in this file. */
export function trName(table: Record<string, Entry<string>>, name: string, lang: Lang): string {
  const e = table[name];
  return e ? e[lang] : name;
}

/** Hindi strings still waiting for review, for the review list in the README later. */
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
