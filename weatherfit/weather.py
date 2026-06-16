"""Weather data from the free Open-Meteo API.

Turns a place name into coordinates, fetches the daily forecast, and reduces it
to a small fixed shape: only the fields we use, rounded, plus a derived
``condition`` label for the recommendation logic.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import requests

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# Network timeout (seconds) so a slow upstream never hangs a request forever.
_TIMEOUT = 10


class WeatherError(Exception):
    """Raised when weather data cannot be retrieved or understood."""


def geocode(location: str) -> dict[str, Any]:
    """Resolve a place name to coordinates using Open-Meteo's geocoding API.

    Returns a dict with ``name``, ``latitude`` and ``longitude``.
    Raises :class:`WeatherError` if the location is unknown or the request
    fails.
    """
    try:
        response = requests.get(
            GEOCODE_URL,
            params={"name": location, "count": 1},
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:  # network/HTTP problems
        raise WeatherError(f"Could not reach geocoding service: {exc}") from exc

    results = payload.get("results")
    if not results:
        raise WeatherError(f"Unknown location: {location!r}")

    top = results[0]
    return {
        "name": top["name"],
        "latitude": top["latitude"],
        "longitude": top["longitude"],
    }


def fetch_raw_forecast(
    latitude: float,
    longitude: float,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    """Fetch the raw daily forecast JSON from Open-Meteo for a date range."""
    try:
        response = requests.get(
            FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "daily": (
                    "temperature_2m_max,temperature_2m_min,"
                    "precipitation_sum,wind_speed_10m_max"
                ),
                "timezone": "auto",
                "start_date": start_date,
                "end_date": end_date,
            },
            timeout=_TIMEOUT,
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise WeatherError(f"Could not reach forecast service: {exc}") from exc


def classify_condition(temp_avg: float, precipitation_mm: float) -> str:
    """Map temperature and rainfall to a condition label.

    Returns one of ``rainy``, ``cold``, ``mild``, ``warm`` or ``hot``.
    """
    if precipitation_mm >= 1.0:
        return "rainy"
    if temp_avg < 5:
        return "cold"
    if temp_avg < 18:
        return "mild"
    if temp_avg < 26:
        return "warm"
    return "hot"


def clean_daily_forecast(raw: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn a raw Open-Meteo response into a clean list of daily forecasts.

    Each returned day has: ``date``, ``temp_min``, ``temp_max``, ``temp_avg``,
    ``precipitation_mm``, ``wind_kmh`` (all rounded to one decimal) and an
    enriched ``condition`` label.

    Raises :class:`WeatherError` if the expected ``daily`` block is missing.
    """
    daily = raw.get("daily")
    if not daily or "time" not in daily:
        raise WeatherError("Forecast response did not contain daily data")

    days: list[dict[str, Any]] = []
    for index, day in enumerate(daily["time"]):
        temp_max = round(float(daily["temperature_2m_max"][index]), 1)
        temp_min = round(float(daily["temperature_2m_min"][index]), 1)
        temp_avg = round((temp_max + temp_min) / 2, 1)
        precipitation = round(float(daily["precipitation_sum"][index]), 1)
        wind = round(float(daily["wind_speed_10m_max"][index]), 1)
        days.append(
            {
                "date": day,
                "temp_min": temp_min,
                "temp_max": temp_max,
                "temp_avg": temp_avg,
                "precipitation_mm": precipitation,
                "wind_kmh": wind,
                "condition": classify_condition(temp_avg, precipitation),
            }
        )
    return days


def get_forecast(
    location: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict[str, Any]:
    """Geocode ``location`` and return a cleaned, enriched forecast.

    When no dates are given, today's forecast is returned. The result has the
    resolved ``location`` name and a ``days`` list (see
    :func:`clean_daily_forecast`).
    """
    today = date.today().isoformat()
    start_date = start_date or today
    end_date = end_date or start_date

    place = geocode(location)
    raw = fetch_raw_forecast(
        place["latitude"], place["longitude"], start_date, end_date
    )
    return {
        "location": place["name"],
        "days": clean_daily_forecast(raw),
    }
