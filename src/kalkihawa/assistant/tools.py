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

# Tool descriptions in the common JSON-schema form that tool-calling LLM APIs accept.
TOOL_SPECS = [
    {"name": "get_forecast",
     "description": "Tomorrow's forecast for one KalKiHawa city: predicted_aqi (a forecast for target_date, which is "
                    "TOMORROW), its category and warning, and aqi_today (today's MEASURED AQI from today's CPCB bulletin, "
                    "not a forecast). The ONLY source of AQI numbers.",
     "input_schema": {"type": "object", "properties": {"city": {"type": "string", "enum": CITY_NAMES}},
                      "required": ["city"]}},
    {"name": "get_explanation",
     "description": "The model's reasons for tomorrow's forecast in one city: today's level, then the top 3 reasons, "
                    "each pushing AQI up or down compared with today. They are the model's reasons, not proven causes.",
     "input_schema": {"type": "object", "properties": {"city": {"type": "string", "enum": CITY_NAMES}},
                      "required": ["city"]}},
    {"name": "get_health_guidance",
     "description": "CPCB's official health statement for an AQI category. The ONLY source of health text. "
                    "No diagnosis, no medicine advice.",
     "input_schema": {"type": "object", "properties": {"category": {"type": "string", "enum": [
         "Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"]}}, "required": ["category"]}},
]


def is_tomorrows(forecast: dict) -> bool:
    """True only for a forecast whose target date is tomorrow (API field showing == "tomorrow")."""
    return bool(forecast.get("available")) and forecast.get("showing", "tomorrow") == "tomorrow"


class SourceUnavailable(Exception):
    """The forecast source (the API) could not be reached."""


class DictForecastSource:
    """Saved /api/v1/forecast responses, by city. Used in tests and in the 50-question check."""

    def __init__(self, forecasts: dict):
        self._forecasts = forecasts

    def forecast(self, city: str) -> dict:
        if city not in self._forecasts:
            raise SourceUnavailable(city)
        return self._forecasts[city]


class ApiForecastSource:
    """Reads /api/v1/forecast from the read-only KalKiHawa API (GET only)."""

    def __init__(self, base_url: str, timeout: float = 5.0):
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def forecast(self, city: str) -> dict:
        url = f"{self._base}/forecast?city={urllib.parse.quote(city)}"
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

    def get_forecast(self, city: str) -> dict:
        official = find_city(city)
        if official is None:
            return {"error": "unknown_city", "supported_cities": CITY_NAMES}
        f = self._source.forecast(official)
        # the assistant only talks about TOMORROW: today's forecast (shown on the website in the daytime)
        # counts as "no forecast for tomorrow yet", so it can never be called tomorrow's
        if not is_tomorrows(f):
            return {"city": official, "available": False, "forecast_for": "tomorrow", "tomorrow": f.get("tomorrow"),
                    "last_available_target_date": f.get("last_available_target_date"),
                    "note": "There is no forecast for tomorrow yet. Give no AQI number for this city."}
        # every number says which day it is about, so the LLM cannot mix up today and tomorrow
        return {"city": official, "available": True, "forecast_for": "tomorrow", "target_date": f["target_date"],
                # whole number, rounded like the website (Math.round: halves go up; Python's round() would give
                # 150.5 -> 150 because it rounds halves to even)
                "predicted_aqi": math.floor(f["predicted_aqi"] + 0.5),
                "predicted_aqi_is": "the FORECAST for tomorrow (target_date)",
                "category": f["category"], "warning_level": f["warning"]["level"],
                "today_date": f["bulletin_date"], "aqi_today": f["aqi_today"],
                "aqi_today_is": "today's MEASURED AQI from today's CPCB bulletin (today_date), not a forecast",
                "model_version": f["model_version"]}

    def get_explanation(self, city: str) -> dict:
        official = find_city(city)
        if official is None:
            return {"error": "unknown_city", "supported_cities": CITY_NAMES}
        f = self._source.forecast(official)
        if not is_tomorrows(f):
            return {"city": official, "available": False}
        e = f["explanation"]
        reasons = [e["todays_level"]] + e["top_reasons"]
        return {"city": official, "available": True, "note": e["note"],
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
            return self.get_forecast(arguments.get("city", ""))
        if name == "get_explanation":
            return self.get_explanation(arguments.get("city", ""))
        if name == "get_health_guidance":
            return self.get_health_guidance(arguments.get("category", ""))
        return {"error": "unknown_tool", "tools": [t["name"] for t in TOOL_SPECS]}
