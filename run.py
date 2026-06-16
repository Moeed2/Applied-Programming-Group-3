"""Entry point for running the WeatherFit backend locally.

Usage::

    python run.py

Reads configuration from environment variables (see ``.env.example``).
"""

from __future__ import annotations

import os

from weatherfit import create_app

app = create_app()

if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(debug=debug)
