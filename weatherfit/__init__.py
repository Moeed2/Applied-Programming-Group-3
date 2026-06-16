"""Application package for the WeatherFit backend.

Defines :func:`create_app`, the factory that builds the Flask app, sets up the
database and registers the API blueprints.
"""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from flask import Flask, jsonify

from . import db, forecast, wardrobe


def create_app(config: dict[str, Any] | None = None) -> Flask:
    """Build and configure the Flask app.

    Config is read from the ``config`` argument (used by the tests), then from
    environment variables (loaded from a ``.env`` file if present), then from
    defaults.
    """
    load_dotenv()
    app = Flask(__name__)
    app.config["DB_PATH"] = os.environ.get("WEATHERFIT_DB", "weatherfit.db")
    if config:
        app.config.update(config)

    app.teardown_appcontext(db.close_db)

    app.register_blueprint(wardrobe.bp)
    app.register_blueprint(forecast.bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"}), 200

    db.init_db(app)
    return app
