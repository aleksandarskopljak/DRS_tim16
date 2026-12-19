from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, UTC
from threading import Barrier

import pytest

from sqlalchemy import delete, update

from app.extensions import db
from app.models import (
    User,
    UserRole,
    RoleRequest,
    RoleRequestStatus,
)


@pytest.fixture
def role_headers(client, account):
    credentials, _ = account

    response = client.post(
        "/api/auth/login",
        json=credentials
    )

    assert response.status_code == 200

    return {
        "Authorization": (
            f"Bearer {response.json['access_token']}"
        )
    }


def test_empty_history(client, role_headers):
    response = client.get(
        "/api/role-requests/me",
        headers=role_headers
    )

    assert response.status_code == 200
    assert response.json["role_requests"] == []


def test_create_role_request(
    client,
    account,
    role_headers
):
    _, user = account

    response = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert response.status_code == 201

    result = response.json["role_request"]

    assert result["id"] is not None
    assert result["user_id"] == user["id"]
    assert result["status"] == "PENDING"
    assert result["rejection_reason"] is None
    assert result["reviewed_at"] is None

    history = client.get(
        "/api/role-requests/me",
        headers=role_headers
    )

    assert history.status_code == 200
    assert len(history.json["role_requests"]) == 1
    assert history.json["role_requests"][0] == result


def test_duplicate_role_request(client, role_headers):
    first = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert first.status_code == 201

    second = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert second.status_code == 409

    assert second.json["error"]["code"] == (
        "ROLE_REQUEST_ALREADY_PENDING"
    )


def test_request_after_rejection(
    app,
    client,
    role_headers
):
    first = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert first.status_code == 201

    first_id = first.json["role_request"]["id"]

    with app.app_context(), db.engine.begin() as connection:
        connection.execute(
            update(RoleRequest)
            .where(RoleRequest.id == first_id)
            .values(
                status=RoleRequestStatus.REJECTED,
                rejection_reason="Nedovoljno iskustva.",
                reviewed_at=datetime.now(UTC)
            )
        )

    second = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert second.status_code == 201

    assert second.json["role_request"]["id"] != first_id

    history = client.get(
        "/api/role-requests/me",
        headers=role_headers
    )

    requests = history.json["role_requests"]

    assert len(requests) == 2
    assert requests[0]["status"] == "PENDING"
    assert requests[1]["status"] == "REJECTED"


def test_only_own_requests(
    app,
    client,
    account,
    role_headers,
    login_email
):
    credentials, _ = account

    second_credentials = {
        "email": login_email(),
        "password": credentials["password"]
    }

    registration = client.post(
        "/api/auth/register",
        json={
            **second_credentials,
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
        login = client.post(
            "/api/auth/login",
            json=second_credentials
        )

        assert login.status_code == 200

        second_headers = {
            "Authorization": (
                f"Bearer {login.json['access_token']}"
            )
        }

        created = client.post(
            "/api/role-requests",
            headers=second_headers
        )

        assert created.status_code == 201

        history = client.get(
            "/api/role-requests/me",
            headers=role_headers
        )

        assert history.status_code == 200
        assert history.json["role_requests"] == []

    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(
                delete(User).where(User.id == second_id)
            )


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/api/role-requests"),
        ("GET", "/api/role-requests/me"),
    ]
)
def test_requires_authentication(client, method, path):
    response = client.open(
        path,
        method=method
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "data",
    [
        {"user_id": 999},
        {"role": "ADMIN"},
        {"status": "APPROVED"},
        {"rejection_reason": "Test"},
    ]
)
def test_reject_additional_fields(
    client,
    role_headers,
    data
):
    response = client.post(
        "/api/role-requests",
        headers=role_headers,
        json=data
    )

    assert response.status_code == 400
    assert response.json["error"]["code"] == (
        "VALIDATION_ERROR"
    )


@pytest.mark.parametrize(
    "role,history_status",
    [
        (UserRole.AUTHOR, 200),
        (UserRole.ADMIN, 403),
    ]
)
def test_role_access(
    app,
    client,
    account,
    role_headers,
    role,
    history_status
):
    _, user = account

    created = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert created.status_code == 201

    with app.app_context(), db.engine.begin() as connection:
        connection.execute(
            update(User)
            .where(User.id == user["id"])
            .values(role=role)
        )

    response = client.post(
        "/api/role-requests",
        headers=role_headers
    )

    assert response.status_code == 403

    history = client.get(
        "/api/role-requests/me",
        headers=role_headers
    )

    assert history.status_code == history_status

    if role == UserRole.AUTHOR:
        assert len(history.json["role_requests"]) == 1


def test_request_too_large(client, role_headers):
    response = client.post(
        "/api/role-requests",
        headers=role_headers,
        data=b"x" * 4097,
        content_type="application/json"
    )

    assert response.status_code == 413


def test_parallel_requests(app, client, role_headers):
    barrier = Barrier(2)

    def submit():
        with app.test_client() as parallel_client:
            barrier.wait(timeout=10)

            response = parallel_client.post(
                "/api/role-requests",
                headers=role_headers
            )

            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(submit)
        second = executor.submit(submit)

        statuses = sorted([
            first.result(timeout=15),
            second.result(timeout=15),
        ])

    assert statuses == [201, 409]

    history = client.get(
        "/api/role-requests/me",
        headers=role_headers
    )

    assert history.status_code == 200
    assert len(history.json["role_requests"]) == 1