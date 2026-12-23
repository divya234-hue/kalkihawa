"""Turn an AQI number into its CPCB category."""
from kalkihawa.config import ALERT_THRESHOLD, CATEGORIES


def aqi_category(aqi: float) -> str:
    """Return the CPCB category name for an AQI value (0-500)."""
    if aqi < 0 or aqi > 500:
        raise ValueError(f"AQI must be between 0 and 500, got {aqi}")
    value = round(aqi)  # bulletins report whole numbers; 50.4 -> Good, 50.6 -> Satisfactory
    for low, high, name in CATEGORIES:
        if low <= value <= high:
            return name
    raise ValueError(f"No category for AQI {aqi}")  # unreachable if CATEGORIES covers 0-500


def is_alert(aqi: float) -> bool:
    """True when AQI is above the alert threshold (i.e. Poor or worse)."""
    return aqi > ALERT_THRESHOLD
