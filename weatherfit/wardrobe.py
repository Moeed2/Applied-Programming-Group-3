"""RESTful wardrobe endpoints (CRUD + filtering).

All routes live under ``/api/wardrobe`` and use nouns + HTTP verbs:

* ``GET    /api/wardrobe``       list / filter items
* ``POST   /api/wardrobe``       create an item
* ``GET    /api/wardrobe/<id>``  read one item
* ``PUT    /api/wardrobe/<id>``  update an item
* ``DELETE /api/wardrobe/<id>``  delete an item
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify, request

from .db import get_db, row_to_dict

bp = Blueprint("wardrobe", __name__, url_prefix="/api/wardrobe")

# Allowed values used for validation.
VALID_TYPES = {"top", "bottom", "outerwear", "footwear", "accessory"}
_MIN_LEVEL, _MAX_LEVEL = 1, 5


class ValidationError(Exception):
    """Raised when an incoming item payload is invalid."""


def validate_item(data: Any) -> dict[str, Any]:
    """Validate and normalise an incoming wardrobe-item payload.

    Returns a clean dict ready for storage. Raises :class:`ValidationError`
    with a helpful message when a field is missing or out of range.
    """
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object")

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValidationError("'name' is required and must be a non-empty string")

    item_type = data.get("type")
    if item_type not in VALID_TYPES:
        raise ValidationError(
            f"'type' must be one of {sorted(VALID_TYPES)}"
        )

    warmth = _validate_level(data.get("warmth"), "warmth")
    formality = _validate_level(data.get("formality"), "formality")

    water_resistant = data.get("water_resistant", False)
    if not isinstance(water_resistant, bool):
        raise ValidationError("'water_resistant' must be a boolean")

    tags = data.get("tags", "")
    if not isinstance(tags, str):
        raise ValidationError("'tags' must be a string")

    return {
        "name": name.strip(),
        "type": item_type,
        "warmth": warmth,
        "water_resistant": water_resistant,
        "formality": formality,
        "tags": tags.strip(),
    }


def _validate_level(value: Any, field: str) -> int:
    """Validate an integer level (warmth/formality) between 1 and 5."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"'{field}' must be an integer between 1 and 5")
    if not _MIN_LEVEL <= value <= _MAX_LEVEL:
        raise ValidationError(f"'{field}' must be between 1 and 5")
    return value


@bp.errorhandler(ValidationError)
def _handle_validation_error(exc: ValidationError):
    """Return a 400 response for any validation failure in this blueprint."""
    return jsonify({"error": str(exc)}), 400


@bp.get("")
def list_items():
    """List wardrobe items, optionally filtered.

    Supported query parameters (all optional, combinable):

    * ``type``   exact item type
    * ``warmth`` exact warmth level (1-5)
    * ``q``      case-insensitive substring search on name or tags
    """
    clauses: list[str] = []
    params: list[Any] = []

    item_type = request.args.get("type")
    if item_type:
        clauses.append("type = ?")
        params.append(item_type)

    warmth = request.args.get("warmth")
    if warmth:
        clauses.append("warmth = ?")
        params.append(warmth)

    query_text = request.args.get("q")
    if query_text:
        clauses.append("(LOWER(name) LIKE ? OR LOWER(tags) LIKE ?)")
        like = f"%{query_text.lower()}%"
        params.extend([like, like])

    sql = "SELECT * FROM items"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY id"

    rows = get_db().execute(sql, params).fetchall()
    return jsonify([row_to_dict(row) for row in rows]), 200


@bp.post("")
def create_item():
    """Create a new wardrobe item and return it with its assigned id."""
    item = validate_item(request.get_json(silent=True))
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO items (name, type, warmth, water_resistant, formality, tags)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            item["name"],
            item["type"],
            item["warmth"],
            int(item["water_resistant"]),
            item["formality"],
            item["tags"],
        ),
    )
    db.commit()
    row = db.execute(
        "SELECT * FROM items WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    return jsonify(row_to_dict(row)), 201


@bp.get("/<int:item_id>")
def get_item(item_id: int):
    """Return a single wardrobe item, or 404 if it does not exist."""
    row = get_db().execute(
        "SELECT * FROM items WHERE id = ?", (item_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(row_to_dict(row)), 200


@bp.put("/<int:item_id>")
def update_item(item_id: int):
    """Replace an existing wardrobe item, or 404 if it does not exist."""
    db = get_db()
    exists = db.execute(
        "SELECT 1 FROM items WHERE id = ?", (item_id,)
    ).fetchone()
    if exists is None:
        return jsonify({"error": "Item not found"}), 404

    item = validate_item(request.get_json(silent=True))
    db.execute(
        """
        UPDATE items
        SET name = ?, type = ?, warmth = ?, water_resistant = ?,
            formality = ?, tags = ?
        WHERE id = ?
        """,
        (
            item["name"],
            item["type"],
            item["warmth"],
            int(item["water_resistant"]),
            item["formality"],
            item["tags"],
            item_id,
        ),
    )
    db.commit()
    row = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    return jsonify(row_to_dict(row)), 200


@bp.delete("/<int:item_id>")
def delete_item(item_id: int):
    """Delete a wardrobe item, or 404 if it does not exist."""
    db = get_db()
    cursor = db.execute("DELETE FROM items WHERE id = ?", (item_id,))
    db.commit()
    if cursor.rowcount == 0:
        return jsonify({"error": "Item not found"}), 404
    return "", 204
