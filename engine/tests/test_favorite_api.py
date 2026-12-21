from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Favorite

from tests.test_rating_api import rating_context


LIST_PATH = "/api/users/me/favorites"


def _favorite_path(context):
    return context[0].rsplit("/", 1)[0] + "/favorite"


def _trail_id(context):
    return int(context[0].split("/")[-2])


def _assert_error(response, status, code):
    assert response.status_code == status
    assert response.json["error"]["code"] == code


def test_initial_favorite_status(client, rating_context):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    response = client.get(path, headers=headers)

    assert response.status_code == 200
    assert response.json == {
        "trail_id": _trail_id(rating_context),
        "is_favorite": False,
    }


def test_add_favorite(client, rating_context):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    response = client.post(path, headers=headers)

    assert response.status_code == 201
    assert response.json == {
        "trail_id": _trail_id(rating_context),
        "is_favorite": True,
    }

    status = client.get(path, headers=headers)

    assert status.status_code == 200
    assert status.json["is_favorite"] is True


def test_add_favorite_with_empty_json(
    client,
    rating_context,
):
    response = client.post(
        _favorite_path(rating_context),
        headers=rating_context[1]["hiker"],
        json={},
    )

    assert response.status_code == 201
    assert response.json["is_favorite"] is True


def test_duplicate_favorite_is_idempotent(
    app,
    client,
    rating_context,
):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    first = client.post(path, headers=headers)
    second = client.post(path, headers=headers)

    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json["is_favorite"] is True

    with app.app_context():
        favorites = db.session.scalars(
            select(Favorite).where(
                Favorite.trail_id == _trail_id(rating_context)
            )
        ).all()

        assert len(favorites) == 1


def test_remove_favorite(client, rating_context):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    assert client.post(
        path,
        headers=headers,
    ).status_code == 201

    response = client.delete(path, headers=headers)

    assert response.status_code == 204
    assert response.data == b""

    status = client.get(path, headers=headers)

    assert status.status_code == 200
    assert status.json["is_favorite"] is False


def test_remove_nonexistent_favorite(
    client,
    rating_context,
):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    response = client.delete(path, headers=headers)

    assert response.status_code == 204


def test_add_again_after_removal(
    client,
    rating_context,
):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    assert client.post(
        path,
        headers=headers,
    ).status_code == 201

    assert client.delete(
        path,
        headers=headers,
    ).status_code == 204

    response = client.post(path, headers=headers)

    assert response.status_code == 201
    assert response.json["is_favorite"] is True


def test_empty_favorites_list(client, rating_context):
    response = client.get(
        LIST_PATH,
        headers=rating_context[1]["hiker"],
    )

    assert response.status_code == 200
    assert response.json == {"trails": []}


def test_list_favorite_trails(client, rating_context):
    headers = rating_context[1]["hiker"]

    assert client.post(
        _favorite_path(rating_context),
        headers=headers,
    ).status_code == 201

    response = client.get(
        LIST_PATH,
        headers=headers,
    )

    assert response.status_code == 200

    trails = response.json["trails"]

    assert len(trails) == 1

    trail = trails[0]

    assert trail["id"] == _trail_id(rating_context)

    assert "name" in trail
    assert "mountain_range" in trail
    assert "difficulty" in trail
    assert "length_km" in trail
    assert "author" in trail
    assert "image" in trail
    assert "created_at" in trail


def test_favorites_are_private(client, rating_context):
    path = _favorite_path(rating_context)

    hiker = rating_context[1]["hiker"]
    other_author = rating_context[1]["other_author"]

    assert client.post(
        path,
        headers=hiker,
    ).status_code == 201

    response = client.get(
        LIST_PATH,
        headers=other_author,
    )

    assert response.status_code == 200
    assert response.json == {"trails": []}

    status = client.get(
        path,
        headers=other_author,
    )

    assert status.status_code == 200
    assert status.json["is_favorite"] is False


def test_users_can_favorite_same_trail(
    client,
    rating_context,
):
    path = _favorite_path(rating_context)

    hiker = rating_context[1]["hiker"]
    other_author = rating_context[1]["other_author"]

    assert client.post(
        path,
        headers=hiker,
    ).status_code == 201

    assert client.post(
        path,
        headers=other_author,
    ).status_code == 201

    assert len(
        client.get(
            LIST_PATH,
            headers=hiker,
        ).json["trails"]
    ) == 1

    assert len(
        client.get(
            LIST_PATH,
            headers=other_author,
        ).json["trails"]
    ) == 1


def test_removing_favorite_does_not_affect_other_user(
    client,
    rating_context,
):
    path = _favorite_path(rating_context)

    hiker = rating_context[1]["hiker"]
    other_author = rating_context[1]["other_author"]

    assert client.post(
        path,
        headers=hiker,
    ).status_code == 201

    assert client.post(
        path,
        headers=other_author,
    ).status_code == 201

    assert client.delete(
        path,
        headers=other_author,
    ).status_code == 204

    response = client.get(path, headers=hiker)

    assert response.status_code == 200
    assert response.json["is_favorite"] is True

    response = client.get(path, headers=other_author)

    assert response.status_code == 200
    assert response.json["is_favorite"] is False


def test_owner_can_check_favorite_status(
    client,
    rating_context,
):
    response = client.get(
        _favorite_path(rating_context),
        headers=rating_context[1]["owner"],
    )

    assert response.status_code == 200
    assert response.json["is_favorite"] is False


@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_owner_cannot_modify_own_favorite(
    client,
    rating_context,
    method,
):
    response = client.open(
        _favorite_path(rating_context),
        method=method,
        headers=rating_context[1]["owner"],
    )

    _assert_error(response, 403, "FORBIDDEN")


@pytest.mark.parametrize(
    ("method", "use_list"),
    [
        ("GET", False),
        ("POST", False),
        ("DELETE", False),
        ("GET", True),
    ],
)
def test_favorite_requires_authentication(
    client,
    rating_context,
    method,
    use_list,
):
    path = (
        LIST_PATH
        if use_list
        else _favorite_path(rating_context)
    )

    response = client.open(path, method=method)

    _assert_error(response, 401, "UNAUTHORIZED")


@pytest.mark.parametrize(
    ("method", "use_list"),
    [
        ("GET", False),
        ("POST", False),
        ("DELETE", False),
        ("GET", True),
    ],
)
def test_admin_cannot_use_favorites(
    client,
    rating_context,
    method,
    use_list,
):
    path = (
        LIST_PATH
        if use_list
        else _favorite_path(rating_context)
    )

    response = client.open(
        path,
        method=method,
        headers=rating_context[1]["admin"],
    )

    _assert_error(response, 403, "FORBIDDEN")


@pytest.mark.parametrize(
    "method",
    ["GET", "POST", "DELETE"],
)
@pytest.mark.parametrize(
    "trail_id",
    [0, 2147483648],
)
def test_invalid_trail_id(
    client,
    rating_context,
    method,
    trail_id,
):
    response = client.open(
        f"/api/trails/{trail_id}/favorite",
        method=method,
        headers=rating_context[1]["hiker"],
    )

    _assert_error(response, 404, "TRAIL_NOT_FOUND")


@pytest.mark.parametrize(
    "payload",
    [
        {"user_id": 1},
        {"trail_id": 1},
        {"is_favorite": True},
        {"unexpected": "value"},
        [],
        "invalid",
        123,
    ],
)
def test_rejects_unexpected_request_body(
    client,
    rating_context,
    payload,
):
    response = client.post(
        _favorite_path(rating_context),
        headers=rating_context[1]["hiker"],
        json=payload,
    )

    _assert_error(response, 400, "VALIDATION_ERROR")


def test_rejects_malformed_json(client, rating_context):
    response = client.post(
        _favorite_path(rating_context),
        headers=rating_context[1]["hiker"],
        data="{invalid",
        content_type="application/json",
    )

    _assert_error(response, 400, "VALIDATION_ERROR")


def test_rejects_oversized_request(
    client,
    rating_context,
):
    response = client.post(
        _favorite_path(rating_context),
        headers=rating_context[1]["hiker"],
        json={"data": "x" * 5000},
    )

    _assert_error(response, 413, "REQUEST_TOO_LARGE")


def test_favorite_responses_are_not_cached(
    client,
    rating_context,
):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    responses = [
        client.get(path, headers=headers),
        client.post(path, headers=headers),
        client.get(LIST_PATH, headers=headers),
        client.delete(path, headers=headers),
    ]

    assert [
        response.status_code
        for response in responses
    ] == [200, 201, 200, 204]

    for response in responses:
        assert response.cache_control.no_store is True


def test_concurrent_favorite_requests(
    app,
    rating_context,
):
    path = _favorite_path(rating_context)
    headers = rating_context[1]["hiker"]

    def add_favorite():
        with app.test_client() as thread_client:
            response = thread_client.post(
                path,
                headers=headers,
            )

            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(add_favorite)
        second = executor.submit(add_favorite)

        statuses = sorted([
            first.result(timeout=15),
            second.result(timeout=15),
        ])

    assert statuses == [200, 201]

    with app.app_context():
        favorites = db.session.scalars(
            select(Favorite).where(
                Favorite.trail_id == _trail_id(rating_context)
            )
        ).all()

        assert len(favorites) == 1