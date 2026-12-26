"""Turn a prediction's saved SHAP values into "the model's reasons".

The model predicts the CHANGE from today. So each SHAP value says how much a feature pushes tomorrow's AQI
up or down compared with today. Features are added up into groups (e.g. wind speed mean + its change),
which is allowed because SHAP values add up: base + all values = predicted change.
Today's own level is kept apart from the other reasons. These are the model's reasons, not proven causes.
"""

GROUP_OF_FEATURE = {
    "aqi_today": "todays_level",
    "aqi_lag1": "recent_aqi", "aqi_lag2": "recent_aqi", "aqi_lag6": "recent_aqi",
    "aqi_mean7": "recent_aqi", "aqi_max7": "recent_aqi", "aqi_change1": "recent_aqi",
    "temp_mean": "temperature", "temp_change": "temperature",
    "humidity_mean": "humidity", "humidity_change": "humidity",
    "wind_speed_mean": "wind_speed", "wind_speed_change": "wind_speed",
    "wind_dir_sin": "wind_direction", "wind_dir_cos": "wind_direction",
    "precip_total": "rain", "precip_change": "rain",
    "doy_sin": "season", "doy_cos": "season",
    "city": "city",
}
KIND_OF_GROUP = {
    "todays_level": "todays_level", "recent_aqi": "recent_aqi", "season": "season", "city": "city",
    "temperature": "weather", "humidity": "weather", "wind_speed": "weather", "wind_direction": "weather",
    "rain": "weather",
}
LABEL_EN = {
    "todays_level": "Today's AQI level", "recent_aqi": "AQI of the last 7 days", "temperature": "Forecast temperature",
    "humidity": "Forecast humidity", "wind_speed": "Forecast wind speed", "wind_direction": "Forecast wind direction",
    "rain": "Forecast rain", "season": "Time of year", "city": "The city itself",
}
ADD_UP_TOLERANCE = 0.05  # saved values are rounded to 4 decimals, so the sum may be off by a tiny amount


def group_values(shap_values: dict) -> dict:
    """Sum the SHAP values of each group. An unknown feature name is an error, so nothing is silently dropped."""
    unknown = set(shap_values) - set(GROUP_OF_FEATURE)
    if unknown:
        raise ValueError(f"unknown SHAP features: {sorted(unknown)}")
    groups = {}
    for feature, value in shap_values.items():
        group = GROUP_OF_FEATURE[feature]
        groups[group] = groups.get(group, 0.0) + float(value)
    return groups


def reason(group: str, value: float, base_day: str = None) -> dict:
    """base_day: the bulletin date the forecast started from, when that is not today (today's forecast,
    made yesterday evening). Then the wording compares with that date instead of with "today"."""
    size = round(abs(value), 1)
    direction = "none" if size == 0 else ("up" if value > 0 else "down")
    label = f"The AQI level on {base_day}" if (group == "todays_level" and base_day) else LABEL_EN[group]
    compared = f"compared with {base_day}" if base_day else "compared with today"
    wording = (f"{label} has almost no effect {compared}" if direction == "none"
               else f"{label} pushes AQI {direction} by {size:.1f} {compared}")
    return {"group": group, "kind": KIND_OF_GROUP[group], "direction": direction, "size": size, "wording_en": wording}


def explain(shap_values: dict, shap_base: float, predicted_change: float, top: int = 3, base_day: str = None) -> dict:
    groups = group_values(shap_values)
    total = shap_base + sum(groups.values())
    if abs(total - predicted_change) > ADD_UP_TOLERANCE:
        raise ValueError("saved SHAP values do not add up to the predicted change")
    todays = groups.pop("todays_level", 0.0)
    ranked = sorted(groups.items(), key=lambda item: abs(item[1]), reverse=True)
    shown = ranked[:top]
    return {
        "todays_level": reason("todays_level", todays, base_day),
        "top_reasons": [reason(g, v, base_day) for g, v in shown],
        # the rest, so that base + today's level + top reasons + the rest = predicted change
        "model_base": round(shap_base, 2),
        "other_reasons_total": round(sum(v for _, v in ranked[top:]), 2),
        "predicted_change": round(predicted_change, 2),
    }
