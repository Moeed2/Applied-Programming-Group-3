"""SQLite storage for WeatherFit.

Owns the per-request database connection and the schema. All SQL lives here.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from flask import Flask, current_app, g

# Schema for the single ``items`` table that backs the user's wardrobe.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT    NOT NULL,
    type            TEXT    NOT NULL,
    warmth          INTEGER NOT NULL,
    water_resistant INTEGER NOT NULL,
    formality       INTEGER NOT NULL,
    tags            TEXT    NOT NULL DEFAULT ''
);
"""


def get_db() -> sqlite3.Connection:
    """Return the SQLite connection bound to the current request.

    The connection is created lazily on first use and cached on Flask's ``g``
    object so that repeated calls within a request reuse the same connection.
    Rows are returned as :class:`sqlite3.Row` so they behave like dictionaries.
    """
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DB_PATH"])
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(exception: BaseException | None = None) -> None:
    """Close the request-scoped connection, if one was opened.

    Registered as a teardown handler so every request cleans up after itself
    and the server keeps no open database state between requests.
    """
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app: Flask) -> None:
    """Create database tables if they do not already exist.

    Runs inside an application context so it can use the same connection
    machinery as normal requests.
    """
    with app.app_context():
        get_db().executescript(_SCHEMA)
        get_db().commit()


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a wardrobe-item row into a JSON-serialisable dictionary.

    The ``water_resistant`` column is stored as an integer (0/1) but exposed to
    API clients as a proper boolean.
    """
    return {
        "id": row["id"],
        "name": row["name"],
        "type": row["type"],
        "warmth": row["warmth"],
        "water_resistant": bool(row["water_resistant"]),
        "formality": row["formality"],
        "tags": row["tags"],
    }
