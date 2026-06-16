"""Tests for the weather service: cleaning, enrichment and fetching.

The pure cleaning/classification functions are tested directly. Network calls
are exercised through a fake ``requests`` response so no real HTTP happens.
"""

from __future__ import annotations

from typing import Any

import pytest

from weatherfit import weather


class FakeResponse:
    """Minimal stand-in for a ``requests.Response``."""

    def __init__(self, payload: dict[str, Any]):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


RAW_FORECAST = {
    "daily": {
        "time": ["2026-06-13", "2026-06-14"],
        "temperature_2m_max": [21.456, 8.0],
        "temperature_2m_min": [12.345, 2.0],
        "precipitation_sum": [0.04, 5.27],
        "wind_speed_10m_max": [15.55, 30.0],
    }
}


# --- Cleaning ---------------------------------------------------------------

def test_clean_selects_fields_and_rounds():
    days = weather.clean_daily_forecast(RAW_FORECAST)
    first = days[0]
    assert set(first) == {
        "date", "temp_min", "temp_max", "temp_avg",
        "precipitation_mm", "wind_kmh", "condition",
    }
    assert first["temp_max"] == 21.5  # rounded to 1 decimal
    assert first["temp_min"] == 12.3
    assert first["wind_kmh"] == 15.6


def test_clean_handles_multiple_days():
    days = weather.clean_daily_forecast(RAW_FORECAST)
    assert len(days) == 2


def test_clean_missing_daily_block_raises():
    with pytest.raises(weather.WeatherError):
        weather.clean_daily_forecast({"foo": "bar"})


# --- Enrichment (condition classification) ----------------------------------

@pytest.mark.parametrize(
    "temp_avg,precip,expected",
    [
        (10.0, 2.0, "rainy"),   # rain dominates regardless of temperature
        (2.0, 0.0, "cold"),
        (12.0, 0.0, "mild"),
        (22.0, 0.0, "warm"),
        (30.0, 0.0, "hot"),
        (5.0, 0.99, "mild"),    # just below the rain threshold
    ],
)
def test_classify_condition(temp_avg, precip, expected):
    assert weather.classify_condition(temp_avg, precip) == expected


# --- Fetching (with fakes) --------------------------------------------------

def test_geocode_unknown_location_raises(monkeypatch):
    monkeypatch.setattr(
        weather.requests, "get", lambda *a, **k: FakeResponse({"results": []})
    )
    with pytest.raises(weather.WeatherError):
        weather.geocode("Nowheresville")


def test_get_forecast_combines_geocode_and_clean(monkeypatch):
    def fake_get(url: str, **kwargs: Any) -> FakeResponse:
        if "geocoding" in url:
            return FakeResponse(
                {"results": [{"name": "Amsterdam", "latitude": 52.4, "longitude": 4.9}]}
            )
        return FakeResponse(RAW_FORECAST)

    monkeypatch.setattr(weather.requests, "get", fake_get)
    forecast = weather.get_forecast("Amsterdam")
    assert forecast["location"] == "Amsterdam"
    assert forecast["days"][0]["condition"] == "mild"


# --- Endpoint ---------------------------------------------------------------

def test_weather_endpoint_requires_location(client):
    assert client.get("/api/weather").status_code == 400


def test_weather_endpoint_handles_upstream_error(client, monkeypatch):
    def boom(*args, **kwargs):
        raise weather.WeatherError("upstream down")

    monkeypatch.setattr("weatherfit.forecast.get_forecast", boom)
    assert client.get("/api/weather?location=oslo").status_code == 502
