"""Live-data helpers, tested with saved sample answers (never the real websites)."""
import pandas as pd

from kalkihawa import http_client, weather_data
from kalkihawa.config import WEATHER_LEAD, WEATHER_VARIABLES


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


def sample_answer(times, day1_values, latest_values):
    """An Open-Meteo-shaped answer: every variable gets the same number in an hour, for simplicity."""
    hourly = {"time": times}
    for v in WEATHER_VARIABLES:
        hourly[v + WEATHER_LEAD] = list(day1_values)
        hourly[v] = list(latest_values)
    return {"hourly": hourly}


def test_hours_equal_to_latest_forecast_are_flagged(monkeypatch):
    times = ["2026-12-24T10:00", "2026-12-24T11:00", "2026-12-24T12:00"]
    answer = sample_answer(times, day1_values=[1.0, 5.0, 6.0], latest_values=[2.0, 5.0, 6.0])
    seen = {}

    def fake_get(url, params=None, timeout=None, total_seconds=None):
        seen.update(params)
        return FakeResponse(answer)

    monkeypatch.setattr(weather_data.http_client, "get", fake_get)
    df = weather_data.fetch_live_forecast(26.9, 75.8, "2026-12-24")
    assert list(df["same_as_latest"]) == [False, True, True]
    assert list(df["temperature_2m"]) == [1.0, 5.0, 6.0]  # the _previous_day1 values are kept
    assert seen["start_date"] == "2026-12-22" and seen["end_date"] == "2026-12-24"
    assert "temperature_2m_previous_day1" in seen["hourly"] and "temperature_2m," in seen["hourly"] + ","


def test_live_window_with_a_missing_hour_gives_no_weather(monkeypatch):
    times = pd.date_range("2026-12-23 16:00", "2026-12-24 12:00", freq="h").strftime("%Y-%m-%dT%H:%M").tolist()
    values = [10.0] * len(times)
    values[5] = None  # one hour missing from the forecast
    monkeypatch.setattr(weather_data.http_client, "get",
                        lambda *a, **k: FakeResponse(sample_answer(times, values, [11.0] * len(times))))
    w = weather_data.summarise_window(weather_data.fetch_live_forecast(26.9, 75.8, "2026-12-24"), "2026-12-24")
    assert w["weather_hours"] == 20
    assert pd.isna(w["temp_mean"])  # never filled in


def test_http_retries_only_temporary_problems():
    assert http_client.TEMPORARY_STATUS == {429, 500, 502, 503, 504}
    assert http_client.ATTEMPTS == 4 and http_client.BASE_WAIT == 2
