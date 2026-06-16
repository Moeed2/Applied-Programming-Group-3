"""Weather forecast endpoint.

Exposes the cleaned forecast from :mod:`weatherfit.weather` over HTTP at
``GET /api/weather``.
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from .weather import WeatherError, get_forecast

bp = Blueprint("forecast", __name__, url_prefix="/api")


@bp.errorhandler(WeatherError)
def _handle_weather_error(exc: WeatherError):
    """Turn a weather/geocoding failure into a 502 response."""
    return jsonify({"error": str(exc)}), 502


@bp.get("/weather")
def weather():
    """Return the cleaned forecast for a location.

    Query parameters: ``location`` (required), optional ``start_date`` and
    ``end_date`` as ISO ``YYYY-MM-DD``.
    """
    location = request.args.get("location")
    if not location:
        return jsonify({"error": "'location' query parameter is required"}), 400

    forecast = get_forecast(
        location,
        request.args.get("start_date"),
        request.args.get("end_date"),
    )
    return jsonify(forecast), 200
