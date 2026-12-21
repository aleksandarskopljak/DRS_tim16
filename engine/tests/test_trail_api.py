import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Trail, UserRole


@pytest.fixture
def author(member):
    return member(UserRole.AUTHOR)


@pytest.fixture
def trail(client, author, trail_data):
    response = client.post("/api/trails", headers=author[0], json=trail_data)
    assert response.status_code == 201
    return response.json["trail"]


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.json["error"]["code"] == code


def test_author_creates_trail(client, author, trail_data):
    headers, user_id = author

    response = client.post("/api/trails", headers=headers, json=trail_data)

    assert response.status_code == 201
    assert response.cache_control.no_store
    assert response.json["message"]
    created = response.json["trail"]
    assert {field: created[field] for field in trail_data} == trail_data
    assert created["author"] == {"id": user_id, "first_name": "Marko", "last_name": "Marković"}
    assert created["image"] is None

    details = client.get(f"/api/trails/{created['id']}", headers=headers)
    assert details.status_code == 200
    assert details.json["trail"] == created


def test_flags_default_to_false(client, author, trail_data):
    flags = ("is_marked", "has_water_source", "has_mountain_hut", "kid_friendly", "pet_friendly")
    data = {key: value for key, value in trail_data.items() if key not in flags}

    response = client.post("/api/trails", headers=author[0], json=data)

    assert response.status_code == 201
    assert [response.json["trail"][flag] for flag in flags] == [False] * 5


@pytest.mark.parametrize("role", [UserRole.HIKER, UserRole.ADMIN])
def test_only_author_creates_trail(client, member, trail_data, role):
    headers, _ = member(role)

    assert_error(client.post("/api/trails", headers=headers, json=trail_data), 403, "FORBIDDEN")
    assert_error(client.get("/api/trails/me", headers=headers), 403, "FORBIDDEN")


@pytest.mark.parametrize("field", ["author_id", "id", "image", "created_at", "unknown"])
def test_reject_unknown_fields(client, author, trail, trail_data, field):
    headers, _ = author

    created = client.post("/api/trails", headers=headers, json={**trail_data, field: 1})
    assert_error(created, 400, "VALIDATION_ERROR")
    assert set(created.json["error"]["fields"]) == {"body"}

    updated = client.patch(f"/api/trails/{trail['id']}", headers=headers, json={field: 1})
    assert_error(updated, 400, "VALIDATION_ERROR")
    assert set(updated.json["error"]["fields"]) == {"body"}


@pytest.mark.parametrize(
    "field,value",
    [
        ("name", "   "),
        ("name", "a" * 151),
        ("name", "Mid\x00žor"),
        ("name", 5),
        ("mountain_range", ""),
        ("mountain_range", "a" * 151),
        ("equipment", None),
        ("equipment", "a" * 2001),
        ("route_description", ""),
        ("route_description", "a" * 10001),
        ("trail_type", "LOOP"),
        ("trail_type", []),
        ("difficulty", "EXTREME"),
        ("recommended_season", "summer"),
        ("recommended_time_of_day", None),
        ("length_km", 0),
        ("length_km", -1),
        ("length_km", 0.001),
        ("length_km", 10000),
        ("length_km", "12"),
        ("length_km", True),
        ("elevation_gain_m", -1),
        ("elevation_gain_m", 9001),
        ("elevation_gain_m", 1.5),
        ("elevation_gain_m", True),
        ("highest_point_m", -501),
        ("highest_point_m", 9001),
        ("highest_point_lat", 90.1),
        ("highest_point_lat", -90.1),
        ("highest_point_lng", 180.1),
        ("highest_point_lng", -180.1),
        ("highest_point_lng", None),
        ("estimated_duration_minutes", 0),
        ("estimated_duration_minutes", 10081),
        ("max_group_size", 0),
        ("max_group_size", 1001),
        ("is_marked", 1),
        ("has_water_source", "true"),
        ("has_mountain_hut", None),
        ("kid_friendly", 0),
        ("pet_friendly", "false"),
    ]
)
def test_validate_fields(client, author, trail, trail_data, field, value):
    headers, _ = author
    path = f"/api/trails/{trail['id']}"

    for response in (
        client.post("/api/trails", headers=headers, json={**trail_data, field: value}),
        client.patch(path, headers=headers, json={field: value}),
    ):
        assert_error(response, 400, "VALIDATION_ERROR")
        assert set(response.json["error"]["fields"]) == {field}

    assert client.get(path, headers=headers).json["trail"] == trail


def test_report_all_missing_fields(client, author, trail_data):
    response = client.post("/api/trails", headers=author[0], json={})

    assert_error(response, 400, "VALIDATION_ERROR")
    flags = {"is_marked", "has_water_source", "has_mountain_hut", "kid_friendly", "pet_friendly"}
    assert set(response.json["error"]["fields"]) == set(trail_data) - flags


@pytest.mark.parametrize("body", [b"", b"{", b"[]", b"null", b'"text"'])
def test_reject_invalid_body(client, author, trail, body):
    headers, _ = author

    for method, path in (("POST", "/api/trails"), ("PATCH", f"/api/trails/{trail['id']}")):
        response = client.open(path, method=method, headers=headers, data=body, content_type="application/json")
        assert_error(response, 400, "VALIDATION_ERROR")


def test_reject_empty_update(client, author, trail):
    response = client.patch(f"/api/trails/{trail['id']}", headers=author[0], json={})

    assert_error(response, 400, "VALIDATION_ERROR")
    assert set(response.json["error"]["fields"]) == {"body"}


def test_reject_too_large_json(client, author, trail):
    headers, _ = author
    body = b" " * 65537

    for method, path in (("POST", "/api/trails"), ("PATCH", f"/api/trails/{trail['id']}")):
        response = client.open(path, method=method, headers=headers, data=body, content_type="application/json")
        assert_error(response, 413, "REQUEST_TOO_LARGE")


def test_owner_updates_trail(client, author, trail):
    headers, _ = author
    changes = {"name": "  Rtanj  ", "length_km": 8.5, "kid_friendly": True}

    response = client.patch(f"/api/trails/{trail['id']}", headers=headers, json=changes)

    assert response.status_code == 200
    updated = response.json["trail"]
    assert updated["updated_at"] >= trail["updated_at"]
    assert updated == {
        **trail, **changes, "name": "Rtanj", "updated_at": updated["updated_at"]
    }
    assert client.get(f"/api/trails/{trail['id']}", headers=headers).json["trail"] == updated


def test_owner_deletes_trail(client, author, trail):
    headers, _ = author
    path = f"/api/trails/{trail['id']}"

    response = client.delete(path, headers=headers)

    assert response.status_code == 204
    assert response.data == b""
    assert_error(client.get(path, headers=headers), 404, "TRAIL_NOT_FOUND")
    assert_error(client.delete(path, headers=headers), 404, "TRAIL_NOT_FOUND")


@pytest.mark.parametrize("role", [UserRole.HIKER, UserRole.AUTHOR, UserRole.ADMIN])
def test_others_read_but_cannot_change(client, member, trail, role):
    headers, _ = member(role)
    path = f"/api/trails/{trail['id']}"

    assert_error(client.patch(path, headers=headers, json={"name": "Tuđa"}), 403, "FORBIDDEN")
    assert_error(client.delete(path, headers=headers), 403, "FORBIDDEN")

    response = client.get(path, headers=headers)
    assert response.status_code == 200
    assert response.json["trail"] == trail


@pytest.mark.parametrize("trail_id", [0, 2**31 - 1, 2**31])
def test_missing_trail(client, author, trail_id):
    headers, _ = author
    path = f"/api/trails/{trail_id}"

    assert_error(client.get(path, headers=headers), 404, "TRAIL_NOT_FOUND")
    assert_error(client.patch(path, headers=headers, json={"name": "Rtanj"}), 404, "TRAIL_NOT_FOUND")
    assert_error(client.delete(path, headers=headers), 404, "TRAIL_NOT_FOUND")


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/trails"),
        ("GET", "/api/trails/me"),
        ("POST", "/api/trails"),
        ("GET", "/api/trails/1"),
        ("PATCH", "/api/trails/1"),
        ("DELETE", "/api/trails/1"),
    ]
)
def test_requires_authentication(client, method, path):
    assert client.open(path, method=method).status_code == 401


def test_list_trails(client, author, trail, trail_data, member):
    headers, user_id = author
    other_headers, other_id = member(UserRole.AUTHOR)
    other = client.post("/api/trails", headers=other_headers, json=trail_data).json["trail"]

    response = client.get("/api/trails", headers=headers)

    assert response.status_code == 200
    assert response.cache_control.no_store
    listed = [item for item in response.json["trails"] if item["author"]["id"] in (user_id, other_id)]
    assert [item["id"] for item in listed] == [other["id"], trail["id"]]
    assert set(listed[1]) == {
        "id", "name", "mountain_range", "trail_type", "difficulty", "length_km", "elevation_gain_m",
        "estimated_duration_minutes", "image", "author", "created_at",
    }
    assert listed[1] == {key: trail[key] for key in listed[1]}

    mine = client.get("/api/trails/me", headers=headers)
    assert mine.status_code == 200
    assert mine.json["trails"] == [listed[1]]


def test_deleting_author_removes_trails(app, client, author, trail, member):
    _, author_id = author
    admin_headers, _ = member(UserRole.ADMIN)

    response = client.delete(f"/api/admin/users/{author_id}", headers=admin_headers)

    assert response.status_code == 204
    assert_error(client.get(f"/api/trails/{trail['id']}", headers=admin_headers), 404, "TRAIL_NOT_FOUND")
    with app.app_context(), db.engine.connect() as connection:
        assert connection.scalar(select(Trail.id).where(Trail.id == trail["id"])) is None
