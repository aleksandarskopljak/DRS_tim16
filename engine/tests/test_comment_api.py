import pytest

from tests.test_rating_api import rating_context


@pytest.fixture
def comment_context(rating_context):
    rating_path, headers = rating_context

    trail_path = rating_path.rsplit("/", 1)[0]

    return f"{trail_path}/comments", headers


def add_comment(client, path, headers, content="Test komentar"):
    response = client.post(
        path,
        headers=headers,
        json={"content": content},
    )

    assert response.status_code == 201

    return response.json["comment"]


def test_empty_comments(client, comment_context):
    path, headers = comment_context

    response = client.get(
        path,
        headers=headers["hiker"],
    )

    assert response.status_code == 200
    assert response.json["comments"] == []
    assert "no-store" in response.headers["Cache-Control"]


def test_create_comment(client, comment_context):
    path, headers = comment_context

    comment = add_comment(
        client,
        path,
        headers["hiker"],
        "  Odlicna staza!  ",
    )

    assert comment["content"] == "Odlicna staza!"
    assert comment["id"] > 0
    assert comment["author"]["id"] == comment["user_id"]

    assert set(comment["author"]) == {
        "id",
        "first_name",
        "last_name",
    }

    assert comment["created_at"] is not None
    assert comment["updated_at"] is not None


def test_multiple_comments(client, comment_context):
    path, headers = comment_context

    first = add_comment(
        client,
        path,
        headers["hiker"],
        "Prvi komentar",
    )

    second = add_comment(
        client,
        path,
        headers["hiker"],
        "Drugi komentar",
    )

    response = client.get(
        path,
        headers=headers["hiker"],
    )

    assert response.status_code == 200

    comments = response.json["comments"]

    assert len(comments) == 2
    assert comments[0]["id"] == second["id"]
    assert comments[1]["id"] == first["id"]


def test_update_own_comment(client, comment_context):
    path, headers = comment_context

    comment = add_comment(
        client,
        path,
        headers["hiker"],
    )

    response = client.patch(
        f"/api/comments/{comment['id']}",
        headers=headers["hiker"],
        json={"content": "Izmijenjen komentar"},
    )

    assert response.status_code == 200

    updated = response.json["comment"]

    assert updated["id"] == comment["id"]
    assert updated["content"] == "Izmijenjen komentar"
    assert updated["created_at"] == comment["created_at"]


def test_delete_own_comment(client, comment_context):
    path, headers = comment_context

    comment = add_comment(
        client,
        path,
        headers["hiker"],
    )

    response = client.delete(
        f"/api/comments/{comment['id']}",
        headers=headers["hiker"],
    )

    assert response.status_code == 204
    assert response.data == b""

    result = client.get(
        path,
        headers=headers["hiker"],
    )

    assert result.json["comments"] == []


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_cannot_modify_other_users_comment(
    client, comment_context, method
):
    path, headers = comment_context

    comment = add_comment(
        client,
        path,
        headers["hiker"],
    )

    for role in ["owner", "other_author"]:
        response = client.open(
            f"/api/comments/{comment['id']}",
            method=method,
            headers=headers[role],
            json={"content": "Nedozvoljena izmena"},
        )

        assert response.status_code == 403

    result = client.get(
        path,
        headers=headers["hiker"],
    )

    assert len(result.json["comments"]) == 1
    assert (
        result.json["comments"][0]["content"]
        == comment["content"]
    )


def test_owner_permissions(client, comment_context):
    path, headers = comment_context

    add_comment(
        client,
        path,
        headers["hiker"],
    )

    response = client.post(
        path,
        headers=headers["owner"],
        json={"content": "Moja staza"},
    )

    assert response.status_code == 403

    result = client.get(
        path,
        headers=headers["owner"],
    )

    assert result.status_code == 200
    assert len(result.json["comments"]) == 1


def test_other_author_can_comment(
    client, comment_context
):
    path, headers = comment_context

    comment = add_comment(
        client,
        path,
        headers["other_author"],
        "Komentar drugog autora",
    )

    assert comment["content"] == "Komentar drugog autora"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"content": None},
        {"content": 123},
        {"content": True},
        {"content": ""},
        {"content": " \t\n "},
        {"content": "a" * 2001},
        {"content": "test\x00comment"},
        {"content": "Test", "user_id": 1},
        [],
    ],
)
@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_invalid_comment(
    client, comment_context, payload, method
):
    path, headers = comment_context

    if method == "PATCH":
        comment = add_comment(
            client,
            path,
            headers["hiker"],
        )

        path = f"/api/comments/{comment['id']}"

    response = client.open(
        path,
        method=method,
        headers=headers["hiker"],
        json=payload,
    )

    assert response.status_code == 400
    assert (
        response.json["error"]["code"]
        == "VALIDATION_ERROR"
    )


@pytest.mark.parametrize(
    "method", ["GET", "POST", "PATCH", "DELETE"]
)
def test_authentication_required(
    client, comment_context, method
):
    path, _ = comment_context

    if method in ("PATCH", "DELETE"):
        path = "/api/comments/1"

    response = client.open(
        path,
        method=method,
        json={"content": "Test"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "method", ["GET", "POST", "PATCH", "DELETE"]
)
def test_admin_forbidden(
    client, comment_context, method
):
    path, headers = comment_context

    if method in ("PATCH", "DELETE"):
        path = "/api/comments/1"

    response = client.open(
        path,
        method=method,
        headers=headers["admin"],
        json={"content": "Test"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_missing_trail(client, comment_context, method):
    _, headers = comment_context

    response = client.open(
        "/api/trails/2147483648/comments",
        method=method,
        headers=headers["hiker"],
        json={"content": "Test"},
    )

    assert response.status_code == 404
    assert (
        response.json["error"]["code"]
        == "TRAIL_NOT_FOUND"
    )


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_missing_comment(
    client, comment_context, method
):
    _, headers = comment_context

    response = client.open(
        "/api/comments/2147483648",
        method=method,
        headers=headers["hiker"],
        json={"content": "Test"},
    )

    assert response.status_code == 404
    assert (
        response.json["error"]["code"]
        == "COMMENT_NOT_FOUND"
    )


def test_maximum_unicode_comment(
    client, comment_context
):
    path, headers = comment_context

    content = "\U0001F600" * 2000

    comment = add_comment(
        client,
        path,
        headers["hiker"],
        content,
    )

    assert comment["content"] == content
    assert len(comment["content"]) == 2000


def test_oversized_request(client, comment_context):
    path, headers = comment_context

    response = client.post(
        path,
        headers=headers["hiker"],
        json={"content": "a" * 40000},
    )

    assert response.status_code == 413
    assert (
        response.json["error"]["code"]
        == "REQUEST_TOO_LARGE"
    )