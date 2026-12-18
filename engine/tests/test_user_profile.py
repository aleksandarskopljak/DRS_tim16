import pytest

from sqlalchemy import delete, update

from app.extensions import db
from app.models import User, UserRole


@pytest.fixture
def profile_headers(client, account):
    credentials, _ = account

    response = client.post(
        "/api/auth/login",
        json=credentials
    )

    assert response.status_code == 200

    token = response.json["access_token"]

    return {
        "Authorization": f"Bearer {token}"
    }


def test_get_profile(client, account, profile_headers):
    _, user = account

    response = client.get(
        "/api/users/me",
        headers=profile_headers
    )

    assert response.status_code == 200

    profile = response.json["user"]

    assert profile["id"] == user["id"]
    assert profile["email"] == user["email"]
    assert profile["role"] == "HIKER"
    assert profile["date_of_birth"] == "2000-02-29"
    assert profile["country"] == "Srbija"
    assert profile["street"] == "Glavna"
    assert profile["street_number"] == "12A"

    assert "password_hash" not in profile
    assert "password" not in profile


def test_update_profile(client, profile_headers):
    response = client.patch(
        "/api/users/me",
        headers=profile_headers,
        json={
            "first_name": "  Marko  ",
            "street_number": "42"
        }
    )

    assert response.status_code == 200

    profile = response.json["user"]

    assert profile["first_name"] == "Marko"
    assert profile["street_number"] == "42"
    assert profile["role"] == "HIKER"

    check = client.get(
        "/api/users/me",
        headers=profile_headers
    )

    assert check.status_code == 200
    assert check.json["user"]["first_name"] == "Marko"
    assert check.json["user"]["street_number"] == "42"


def test_change_email(
    app,
    client,
    account,
    profile_headers,
    login_email
):
    _, user = account
    new_email = login_email()

    try:
        response = client.patch(
            "/api/users/me",
            headers=profile_headers,
            json={"email": new_email}
        )

        assert response.status_code == 200
        assert response.json["user"]["email"] == new_email

        check = client.get(
            "/api/users/me",
            headers=profile_headers
        )

        assert check.status_code == 200
        assert check.json["user"]["email"] == new_email

    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(
                delete(User).where(User.id == user["id"])
            )


def test_duplicate_email(
    app,
    client,
    account,
    profile_headers,
    login_email
):
    credentials, user = account
    second_email = login_email()

    registration = client.post(
        "/api/auth/register",
        json={
            "email": second_email,
            "password": credentials["password"],
            "first_name": "Petar",
            "last_name": "Petrovic",
            "date_of_birth": "2000-01-01",
            "gender": "MALE",
            "country": "Srbija",
            "street": "Testna",
            "street_number": "10",
        }
    )

    assert registration.status_code == 201

    second_id = registration.json["user"]["id"]

    try:
        response = client.patch(
            "/api/users/me",
            headers=profile_headers,
            json={"email": second_email}
        )

        assert response.status_code == 409

        assert (
            response.json["error"]["code"]
            == "EMAIL_ALREADY_EXISTS"
        )

        check = client.get(
            "/api/users/me",
            headers=profile_headers
        )

        assert check.json["user"]["email"] == user["email"]

    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(
                delete(User).where(User.id == second_id)
            )


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"first_name": ""},
        {"email": "invalid-email"},
        {"date_of_birth": "2999-01-01"},
        {"gender": "INVALID"},
        {"role": "ADMIN"},
        {"password": "NewPassword123"},
        {"user_id": 999},
    ]
)
def test_invalid_profile_update(
    client,
    profile_headers,
    data
):
    response = client.patch(
        "/api/users/me",
        headers=profile_headers,
        json=data
    )

    assert response.status_code == 400
    assert response.json["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("method", ["GET", "PATCH"])
def test_profile_requires_authentication(client, method):
    response = client.open(
        "/api/users/me",
        method=method,
        json={"first_name": "Marko"}
    )

    assert response.status_code == 401


def test_admin_profile_forbidden(
    app,
    client,
    account,
    profile_headers
):
    _, user = account

    with app.app_context(), db.engine.begin() as connection:
        connection.execute(
            update(User)
            .where(User.id == user["id"])
            .values(role=UserRole.ADMIN)
        )

    response = client.get(
        "/api/users/me",
        headers=profile_headers
    )

    assert response.status_code == 403

    response = client.patch(
        "/api/users/me",
        headers=profile_headers,
        json={"first_name": "Marko"}
    )

    assert response.status_code == 403


def test_author_can_update_profile(
    app,
    client,
    account,
    profile_headers
):
    _, user = account

    with app.app_context(), db.engine.begin() as connection:
        connection.execute(
            update(User)
            .where(User.id == user["id"])
            .values(role=UserRole.AUTHOR)
        )

    response = client.get(
        "/api/users/me",
        headers=profile_headers
    )

    assert response.status_code == 200

    response = client.patch(
        "/api/users/me",
        headers=profile_headers,
        json={"first_name": "Nikola"}
    )

    assert response.status_code == 200
    assert response.json["user"]["first_name"] == "Nikola"
    assert response.json["user"]["role"] == "AUTHOR"