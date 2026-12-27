"""The assistant's three READ-ONLY tools: get_forecast, get_explanation, get_health_guidance.

They only read. Forecasts come from a "source": the read-only KalKiHawa API (ApiForecastSource), or saved API
responses in tests (DictForecastSource). Health guidance comes only from config/cpcb_health_statements.json.
The tools never run the model, never write anything and never call CPCB or Open-Meteo.
"""
import json
import math
import urllib.error
import urllib.parse
import urllib.request

from kalkihawa.config import ROOT, load_cities

HEALTH_FILE = ROOT / "config" / "cpcb_health_statements.json"
CITY_NAMES = [c["name"] for c in load_cities()]

NEXT_FORECAST_AT = "18:20 IST"   # tomorrow's forecast is made after about this time, as on the website
DAY = {"type": "string", "enum": ["today", "tomorrow"],
       "description": "The day the user asks about. Leave it out if the user names no day."}

# Tool descriptions in the common JSON-schema form that tool-calling LLM APIs accept.
TOOL_SPECS = [
    {"name": "get_forecast",
     "description": "The forecast for one KalKiHawa city, for TODAY or TOMORROW. It returns three separate things: "
                    "predicted_aqi, a FORECAST (a prediction) for forecast_for (today or tomorrow, on target_date); "
                    "measured_aqi, the latest MEASURED AQI from the CPCB bulletin of measured_on (a measurement, not "
                    "a forecast); and tomorrow_forecast, whether tomorrow's forecast is ready yet. In the daytime "
                    "only today's forecast exists (made yesterday evening); tomorrow's comes after about 18:20 IST. "
                    "The ONLY source of AQI numbers.",
     "input_schema": {"type": "object", "properties": {"city": {"type": "string", "enum": CITY_NAMES}, "day": DAY},
                      "required": ["city"]}},
    {"name": "get_explanation",
     "description": "The model's reasons for one city's forecast (the same day as get_forecast): the measured level "
                    "first, then the top 3 reasons, each pushing the predicted AQI up or down compared with the "
                    "measured AQI of measured_on. They are the model's reasons, not proven causes.",
     "input_schema": {"type": "object", "properties": {"city": {"type": "string", "enum": CITY_NAMES}, "day": DAY},
                      "required": ["city"]}},
    {"name": "get_health_guidance",
     "description": "CPCB's official health statement for an AQI category. The ONLY source of health text. "
                    "No diagnosis, no medicine advice.",
     "input_schema": {"type": "object", "properties": {"category": {"type": "string", "enum": [
         "Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"]}}, "required": ["category"]}},
]
# the API's status field always describes TOMORROW's forecast
TOMORROW_STATUS = {"ok": "ready", "not_yet": "not ready yet", "missing": "missing: none was saved"}


def is_tomorrows(forecast: dict) -> bool:
    """True only for a forecast whose target date is tomorrow (API field showing == "tomorrow")."""
    return bool(forecast.get("available")) and forecast.get("showing", "tomorrow") == "tomorrow"


class SourceUnavailable(Exception):
    """The forecast source (the API) could not be reached."""


class DictForecastSource:
    """Saved /api/v1/forecast responses, by city. Used in tests and in the question checks. Per city either one
    response (its "showing" field says which day it is for), or {"today": ..., "tomorrow": ...}: both days, as the
    API gives them with ?day=today and ?day=tomorrow."""

    def __init__(self, forecasts: dict):
        self._forecasts = forecasts

    def forecast(self, city: str, day: str = None) -> dict:
        if city not in self._forecasts:
            raise SourceUnavailable(city)
        saved = self._forecasts[city]
        if "showing" not in saved:   # both days saved
            if day:
                return saved[day]
            return saved["tomorrow"] if saved["tomorrow"].get("available") else saved["today"]
        if day is None or saved.get("showing") == day:
            return saved
        # one saved response, for the other day: nothing for the day asked
        status = "ok" if saved.get("showing") == "tomorrow" else saved.get("status")
        return {"city": city, "showing": "none", "available": False, "status": status,
                "today": saved.get("today"), "tomorrow": saved.get("tomorrow"),
                "last_available_target_date": saved.get("last_available_target_date")}


class ApiForecastSource:
    """Reads /api/v1/forecast from the read-only KalKiHawa API (GET only)."""

    def __init__(self, base_url: str, timeout: float = 5.0):
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def forecast(self, city: str, day: str = None) -> dict:
        url = f"{self._base}/forecast?city={urllib.parse.quote(city)}" + (f"&day={day}" if day else "")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="GET"), timeout=self._timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            raise SourceUnavailable(type(error).__name__) from error


def find_city(name: str):
    """Official city name for a name in any case, or None."""
    for city in CITY_NAMES:
        if city.lower() == str(name).strip().lower():
            return city
    return None


def load_health() -> dict:
    return json.loads(HEALTH_FILE.read_text(encoding="utf-8"))


class Tools:
    """The three tools, bound to a forecast source. Every result is a plain dict (what the LLM sees)."""

    def __init__(self, source):
        self._source = source
        self._health = load_health()

    def _find(self, city: str, day: str):
        """(the forecast to use, the day asked for). The day asked for if it exists. Tomorrow asked before it is
        ready: today's (the answer must say so). Today asked but only tomorrow's exists: tomorrow's (same).
        No day: the website's rule, tomorrow's if it exists, else today's."""
        day = day if day in ("today", "tomorrow") else None
        f = self._source.forecast(city, day)
        if day and not f.get("available"):
            other = self._source.forecast(city, "today" if day == "tomorrow" else "tomorrow")
            if other.get("available"):
                return other, day
        return f, day

    def get_forecast(self, city: str, day: str = None) -> dict:
        official = find_city(city)
        if official is None:
            return {"error": "unknown_city", "supported_cities": CITY_NAMES}
        f, asked = self._find(official, day)
        tomorrow_status = TOMORROW_STATUS.get(f.get("status"), "not ready yet")
        if not f.get("available"):
            out = {"city": official, "available": False, "today": f.get("today"), "tomorrow": f.get("tomorrow"),
                   "tomorrow_forecast": tomorrow_status, "today_forecast": "none",
                   "last_available_target_date": f.get("last_available_target_date"),
                   "note": "There is no forecast for this city for today or tomorrow. Give no AQI number for it."}
            if f.get("status") == "not_yet":
                out["tomorrow_forecast_arrives"] = f"after about {NEXT_FORECAST_AT}"
            return out
        shown = f["showing"]   # "today" or "tomorrow": the day this forecast is FOR
        made = "yesterday evening" if shown == "today" else "this evening"
        bulletin = f["bulletin_date"]
        # three separate things, each saying what it is: a prediction for one day, a measurement with its date,
        # and whether tomorrow's forecast is ready
        out = {"city": official, "available": True, "forecast_for": shown, "target_date": f["target_date"],
               # whole number, rounded like the website (Math.round: halves go up; Python's round() would give
               # 150.5 -> 150 because it rounds halves to even)
               "predicted_aqi": math.floor(f["predicted_aqi"] + 0.5),
               "predicted_aqi_is": f"a FORECAST for {shown.upper()} ({f['target_date']}), made {made}; a "
                                   "prediction, not a measurement",
               "category": f["category"], "warning_level": f["warning"]["level"],
               "measured_aqi": f["aqi_today"], "measured_on": bulletin,
               "measured_aqi_is": f"the latest MEASURED AQI, from the CPCB bulletin of {bulletin}; a measurement, "
                                  "not a forecast" + (" (today's bulletin)" if bulletin == f["today"] else
                                                      " (NOT today: the newest bulletin so far is from that date)"),
               "today": f["today"], "tomorrow_forecast": tomorrow_status, "model_version": f["model_version"]}
        if f.get("status") == "not_yet":
            out["tomorrow_forecast_arrives"] = f"after about {NEXT_FORECAST_AT}"
        if asked and asked != shown:
            out["asked_for"] = asked
            out["note"] = (f"Tomorrow's forecast is not ready yet: say so first (it arrives after about "
                           f"{NEXT_FORECAST_AT}), then give this clearly as TODAY's forecast."
                           if asked == "tomorrow" else
                           "There is no forecast for today: say so, then give this clearly as TOMORROW's forecast.")
        return out

    def get_explanation(self, city: str, day: str = None) -> dict:
        official = find_city(city)
        if official is None:
            return {"error": "unknown_city", "supported_cities": CITY_NAMES}
        f, _ = self._find(official, day)
        if not f.get("available"):
            return {"city": official, "available": False}
        e = f["explanation"]
        reasons = [e["todays_level"]] + e["top_reasons"]
        return {"city": official, "available": True, "forecast_for": f["showing"], "target_date": f["target_date"],
                "compared_with": f"the measured AQI of {f['bulletin_date']} (CPCB bulletin)",
                "measured_on": f["bulletin_date"], "note": e["note"],
                "reasons": [{"group": r["group"], "direction": r["direction"], "size": r["size"]} for r in reasons]}

    def get_health_guidance(self, category: str) -> dict:
        statement = self._health["statements"].get(category)
        if statement is None:
            return {"error": "unknown_category", "categories": list(self._health["statements"])}
        return {"category": category, "range": statement["range"], "statement_en": statement["en"],
                "statement_hi": statement["hi"], "source": self._health["source"]["document"],
                "publisher": self._health["source"]["publisher"]}

    def call(self, name: str, arguments: dict) -> dict:
        """Run a tool by name. Only these three exist; anything else is refused."""
        if name == "get_forecast":
            return self.get_forecast(arguments.get("city", ""), arguments.get("day"))
        if name == "get_explanation":
            return self.get_explanation(arguments.get("city", ""), arguments.get("day"))
        if name == "get_health_guidance":
            return self.get_health_guidance(arguments.get("category", ""))
        return {"error": "unknown_tool", "tools": [t["name"] for t in TOOL_SPECS]}
