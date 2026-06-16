"""Shared pytest fixtures for the WeatherFit backend tests."""

from __future__ import annotations

import os
import sys
from typing import Any

import pytest

# Make the project root importable so ``import weatherfit`` works.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask  # noqa: E402
from flask.testing import FlaskClient  # noqa: E402

from weatherfit import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path) -> Flask:
    """Create an app backed by a throwaway SQLite file for each test."""
    db_path = tmp_path / "test.db"
    return create_app({"TESTING": True, "DB_PATH": str(db_path)})


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    """A Flask test client for making requests."""
    return app.test_client()


@pytest.fixture
def sample_item() -> dict[str, Any]:
    """A valid wardrobe-item payload used across tests."""
    return {
        "name": "Blue Hoodie",
        "type": "top",
        "warmth": 3,
        "water_resistant": False,
        "formality": 2,
        "tags": "casual,cotton",
    }
