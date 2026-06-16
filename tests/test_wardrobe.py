"""Integration tests for the wardrobe CRUD and filter endpoints.

Covers success paths, validation failures, not-found cases and the three
required query filters (type, warmth, text search).
"""

from __future__ import annotations


def _create(client, **overrides):
    """POST a valid item (with optional overrides) and return the response."""
    payload = {
        "name": "Blue Hoodie",
        "type": "top",
        "warmth": 3,
        "water_resistant": False,
        "formality": 2,
        "tags": "casual,cotton",
    }
    payload.update(overrides)
    return client.post("/api/wardrobe", json=payload)


# --- Create -----------------------------------------------------------------

def test_create_item_returns_201_and_id(client, sample_item):
    response = client.post("/api/wardrobe", json=sample_item)
    assert response.status_code == 201
    body = response.get_json()
    assert body["id"] >= 1
    assert body["name"] == "Blue Hoodie"
    assert body["water_resistant"] is False


def test_create_item_missing_name_returns_400(client):
    response = _create(client, name="")
    assert response.status_code == 400
    assert "name" in response.get_json()["error"]


def test_create_item_invalid_type_returns_400(client):
    response = _create(client, type="hat")
    assert response.status_code == 400


def test_create_item_warmth_out_of_range_returns_400(client):
    response = _create(client, warmth=9)
    assert response.status_code == 400


def test_create_item_non_boolean_water_resistant_returns_400(client):
    response = _create(client, water_resistant="yes")
    assert response.status_code == 400


def test_create_item_empty_body_returns_400(client):
    response = client.post("/api/wardrobe", json=None)
    assert response.status_code == 400


# --- Read -------------------------------------------------------------------

def test_list_empty_wardrobe(client):
    response = client.get("/api/wardrobe")
    assert response.status_code == 200
    assert response.get_json() == []


def test_get_single_item(client, sample_item):
    item_id = client.post("/api/wardrobe", json=sample_item).get_json()["id"]
    response = client.get(f"/api/wardrobe/{item_id}")
    assert response.status_code == 200
    assert response.get_json()["id"] == item_id


def test_get_missing_item_returns_404(client):
    response = client.get("/api/wardrobe/999")
    assert response.status_code == 404


# --- Filters ----------------------------------------------------------------

def test_filter_by_type(client):
    _create(client, name="Tee", type="top")
    _create(client, name="Jeans", type="bottom")
    response = client.get("/api/wardrobe?type=bottom")
    body = response.get_json()
    assert len(body) == 1
    assert body[0]["name"] == "Jeans"


def test_filter_by_warmth(client):
    _create(client, name="Light", warmth=1)
    _create(client, name="Heavy", warmth=5)
    response = client.get("/api/wardrobe?warmth=5")
    body = response.get_json()
    assert len(body) == 1
    assert body[0]["name"] == "Heavy"


def test_text_search_matches_name_and_tags(client):
    _create(client, name="Rain Jacket", type="outerwear", tags="waterproof")
    _create(client, name="Sun Hat", type="accessory", tags="summer")
    by_name = client.get("/api/wardrobe?q=rain").get_json()
    assert len(by_name) == 1 and by_name[0]["name"] == "Rain Jacket"
    by_tag = client.get("/api/wardrobe?q=summer").get_json()
    assert len(by_tag) == 1 and by_tag[0]["name"] == "Sun Hat"


def test_filters_combine(client):
    _create(client, name="Warm Top", type="top", warmth=5)
    _create(client, name="Warm Bottom", type="bottom", warmth=5)
    response = client.get("/api/wardrobe?type=top&warmth=5")
    body = response.get_json()
    assert len(body) == 1
    assert body[0]["name"] == "Warm Top"


# --- Update -----------------------------------------------------------------

def test_update_item(client, sample_item):
    item_id = client.post("/api/wardrobe", json=sample_item).get_json()["id"]
    updated = dict(sample_item, name="Green Hoodie", warmth=4)
    response = client.put(f"/api/wardrobe/{item_id}", json=updated)
    assert response.status_code == 200
    body = response.get_json()
    assert body["name"] == "Green Hoodie"
    assert body["warmth"] == 4


def test_update_missing_item_returns_404(client, sample_item):
    response = client.put("/api/wardrobe/999", json=sample_item)
    assert response.status_code == 404


def test_update_with_invalid_data_returns_400(client, sample_item):
    item_id = client.post("/api/wardrobe", json=sample_item).get_json()["id"]
    response = client.put(f"/api/wardrobe/{item_id}", json={"name": "x"})
    assert response.status_code == 400


# --- Delete -----------------------------------------------------------------

def test_delete_item(client, sample_item):
    item_id = client.post("/api/wardrobe", json=sample_item).get_json()["id"]
    response = client.delete(f"/api/wardrobe/{item_id}")
    assert response.status_code == 204
    assert client.get(f"/api/wardrobe/{item_id}").status_code == 404


def test_delete_missing_item_returns_404(client):
    response = client.delete("/api/wardrobe/999")
    assert response.status_code == 404


# --- Persistence ------------------------------------------------------------

def test_data_persists_across_app_instances(app, sample_item, tmp_path):
    """Items written by one app instance are readable by a new one."""
    from weatherfit import create_app

    app.test_client().post("/api/wardrobe", json=sample_item)
    # A fresh app pointing at the same DB file should see the saved item.
    second = create_app({"TESTING": True, "DB_PATH": app.config["DB_PATH"]})
    response = second.test_client().get("/api/wardrobe")
    assert len(response.get_json()) == 1
