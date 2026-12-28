"""Response models: every endpoint answers with exactly these fields (FastAPI checks it and documents it at /docs)."""
from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

Direction = Literal["up", "down", "none"]
WarningLevel = Literal["none", "Caution", "Alert"]


class City(BaseModel):
    name: str
    state: str
    latitude: float
    longitude: float


class CitiesResponse(BaseModel):
    count: int
    cities: list[City]


class JobRun(BaseModel):
    bulletin_date: date
    finished_at: datetime
    status: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    api: Literal["ok"]
    database: Literal["ok", "down"]
    model_version: str
    last_successful_job: Optional[JobRun]
    last_job: Optional[JobRun]
    checked_at: datetime


class Reason(BaseModel):
    group: str              # e.g. "wind_speed": the website turns this into Hindi or English
    kind: Literal["todays_level", "recent_aqi", "weather", "season", "city"]
    direction: Direction    # pushes tomorrow's AQI up or down compared with today
    size: float             # AQI points, always >= 0
    wording_en: str


class Explanation(BaseModel):
    note: str
    todays_level: Reason    # kept apart from the other reasons
    top_reasons: list[Reason]
    model_base: float
    other_reasons_total: float
    predicted_change: float  # model_base + todays_level + top_reasons + other_reasons_total (signed)


class WarningInfo(BaseModel):
    level: WarningLevel
    message_en: str
    rule: str


class MeasuredToday(BaseModel):
    """Today's MEASURED AQI: the CPCB bulletin of today, once the daily job has saved it (in the evening).
    A measurement, never a forecast."""
    date: date
    aqi: int
    category: str
    source: str = "CPCB daily AQI bulletin"


Showing = Literal["tomorrow", "today", "none"]


class Forecast(BaseModel):
    city: str
    # which forecast is shown: tomorrow's as soon as it exists, otherwise today's (made yesterday evening),
    # otherwise none. A forecast for a date before today is never shown.
    showing: Showing
    available: bool                       # true when a forecast is shown (showing is "tomorrow" or "today")
    stale: bool                           # true when no current forecast exists (showing is "none")
    status: Literal["ok", "not_yet", "missing"]   # about TOMORROW's forecast: saved, not yet, or missed
    message_en: str
    today: date
    tomorrow: date
    last_available_target_date: Optional[date]
    target_date: Optional[date] = None
    bulletin_date: Optional[date] = None  # the CPCB bulletin the forecast was made from; aqi_today is its value
    predicted_aqi: Optional[float] = None
    category: Optional[str] = None
    warning: Optional[WarningInfo] = None
    aqi_today: Optional[int] = None
    explanation: Optional[Explanation] = None
    created_at: Optional[datetime] = None
    is_live: Optional[bool] = None        # false = saved after 21:00 IST (late; not counted in live accuracy)
    weather_hours_not_day1: Optional[int] = None
    # today's measured AQI (today's CPCB bulletin), when it is saved; null in the daytime, before the bulletin
    measured_today: Optional[MeasuredToday] = None
    model_version: str


class OverviewItem(BaseModel):
    city: str
    showing: Showing                      # the same rule as /forecast
    available: bool
    target_date: Optional[date]
    bulletin_date: Optional[date]         # aqi_today is the AQI in this bulletin
    predicted_aqi: Optional[float]
    category: Optional[str]
    warning_level: Optional[WarningLevel]
    aqi_today: Optional[int]
    last_available_target_date: Optional[date]


class OverviewResponse(BaseModel):
    today: date
    tomorrow: date
    showing_tomorrow: int
    showing_today: int
    showing_none: int
    note: str
    cities: list[OverviewItem]   # tomorrow's first, then today's, then none; each group worst first


class HistoryRow(BaseModel):
    source: Literal["live", "test_2026"]
    target_date: date
    predicted_aqi: float
    actual_aqi: Optional[int]     # None until the bulletin for that day is published
    persistence_aqi: int          # "tomorrow = today"


class HistoryResponse(BaseModel):
    city: str
    days: int
    live: list[HistoryRow]
    test_2026: list[HistoryRow]
    note: str


class LiveCityAccuracy(BaseModel):
    city: str
    days: int
    model_mae: float
    persistence_mae: float


class LiveAccuracy(BaseModel):
    days: int
    cities: int
    avg_city_model_mae: Optional[float]
    avg_city_persistence_mae: Optional[float]
    per_city: list[LiveCityAccuracy]
    note: str


class PerformanceResponse(BaseModel):
    model_version: str
    live: LiveAccuracy
    test_2026: dict[str, Any]     # the committed summary of the locked test, including its weaknesses


class MonitoringAccuracy(BaseModel):
    city_days: int                    # live predictions whose actual AQI is known (late ones never count)
    cities: int
    model_mae: Optional[float]
    persistence_mae: Optional[float]  # "tomorrow = today"
    verdict: Literal["too few to judge", "model better", "model worse", "tie"]


class MonitoringCity(BaseModel):
    city: str
    city_days: int
    model_mae: Optional[float]
    persistence_mae: Optional[float]
    verdict: Literal["too few to judge", "model better", "model worse", "tie"]


class MissedDay(BaseModel):
    city: str
    bulletin_date: date
    target_date: date
    reason: str


class MonitoringMissed(BaseModel):
    total: int
    last_30_days: int
    recent: list[MissedDay]


class MonitoringLate(BaseModel):
    job_runs_after_21: int
    late_predictions: int


class MonitoringWeatherLead(BaseModel):
    predictions: int
    share_of_hours_not_day1: Optional[float]
    average_hours_not_day1: Optional[float]
    normal_hours_not_day1: int
    predictions_above_normal: int


class MonitoringResponse(BaseModel):
    model_version: str
    today: date
    min_city_days_to_judge: int
    live_all_time: MonitoringAccuracy
    live_last_30_days: MonitoringAccuracy
    per_city: list[MonitoringCity]
    missed: MonitoringMissed
    late: MonitoringLate
    weather_lead: MonitoringWeatherLead
    job_runs: int
    warnings: list[str]
    note: str


# ---------------- the assistant (switched off unless ASSISTANT_ENABLED is set) ----------------
ASSISTANT_MAX_QUESTION_CHARS = 300


class AssistantStatus(BaseModel):
    enabled: bool
    max_question_chars: int
    # counts since the API last started (Render restarts it often), so the per-visitor limit can be checked
    visitors_today: int
    questions_today: int
    provider: Optional[str]          # who writes the AI answers ("Google Gemini"), None while switched off
    note: str


class AssistantQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=ASSISTANT_MAX_QUESTION_CHARS)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the question is empty")
        return value.strip()


class AssistantAnswer(BaseModel):
    answer: str
    source: Literal["ai", "standard"]   # ai: the LLM's own reply, checked by the guard; standard: the fixed answer
    # why a standard answer: guard = the LLM's reply failed a check; llm_failed = the LLM (or the data) was not
    # available; limit = a daily question limit was reached
    why: Literal["ai", "guard", "llm_failed", "limit"]
    language: Literal["en", "hi", "hinglish"]
    provider: Optional[str]
