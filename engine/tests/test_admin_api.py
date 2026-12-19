from sqlalchemy import select

from app.models import EmailOutbox, RoleRequest, RoleRequestStatus

from app.services import admin_service

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from sqlalchemy import delete, update

from app.extensions import db
from app.models import User, UserRole


@pytest.fixture
def hiker_headers(client, account):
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


@pytest.fixture
def admin_session(app, client, account, login_email):
    credentials, _ = account

    admin_credentials = {
        "email": login_email(),
        "password": credentials["password"]
    }

    registration = client.post(
        "/api/auth/register",
        json={
            **admin_credentials,
            "first_name": "Test",
            "last_name": "Administrator",
            "date_of_birth": "2000-01-01",
            "gender": "MALE",
            "country": "Srbija",
            "street": "Testna",
            "street_number": "1",
        }
    )

    assert registration.status_code == 201

    admin_id = registration.json["user"]["id"]

    try:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(
                update(User)
                .where(User.id == admin_id)
                .values(role=UserRole.ADMIN)
            )

        login = client.post(
            "/api/auth/login",
            json=admin_credentials
        )

        assert login.status_code == 200

        headers = {
            "Authorization": (
                f"Bearer {login.json['access_token']}"
            )
        }

        yield headers, admin_id

    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(
                delete(User).where(User.id == admin_id)
            )


@pytest.fixture
def pending_request(client, hiker_headers):
    response = client.post(
        "/api/role-requests",
        headers=hiker_headers
    )

    assert response.status_code == 201

    return response.json["role_request"]["id"]


def test_list_users(client, account, admin_session):
    _, user = account
    headers, admin_id = admin_session

    response = client.get(
        "/api/admin/users",
        headers=headers
    )

    assert response.status_code == 200

    users = {
        item["id"]: item
        for item in response.json["users"]
    }

    assert user["id"] in users
    assert admin_id in users

    assert users[user["id"]]["role"] == "HIKER"
    assert users[admin_id]["role"] == "ADMIN"

    for item in users.values():
        assert "password_hash" not in item
        assert "password" not in item
        assert "profile_image" not in item


def test_list_role_requests(
    client,
    admin_session,
    pending_request
):
    headers, _ = admin_session

    response = client.get(
        "/api/admin/role-requests?status=PENDING",
        headers=headers
    )

    assert response.status_code == 200

    requests = {
        item["id"]: item
        for item in response.json["role_requests"]
    }

    assert pending_request in requests

    result = requests[pending_request]

    assert result["status"] == "PENDING"
    assert result["user"]["role"] == "HIKER"
    assert "email" in result["user"]

    rejected = client.get(
        "/api/admin/role-requests?status=REJECTED",
        headers=headers
    )

    assert rejected.status_code == 200

    assert all(
        item["id"] != pending_request
        for item in rejected.json["role_requests"]
    )


def test_invalid_status_filter(client, admin_session):
    headers, _ = admin_session

    response = client.get(
        "/api/admin/role-requests?status=INVALID",
        headers=headers
    )

    assert response.status_code == 400


def test_approve_role_request(
    client,
    admin_session,
    pending_request,
    hiker_headers
):
    headers, admin_id = admin_session

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/approve",
        headers=headers
    )

    assert response.status_code == 200

    result = response.json["role_request"]

    assert result["status"] == "APPROVED"
    assert result["reviewed_by_id"] == admin_id
    assert result["reviewed_at"] is not None
    assert result["user"]["role"] == "AUTHOR"
    assert result["rejection_reason"] is None

    me = client.get(
        "/api/auth/me",
        headers=hiker_headers
    )

    assert me.status_code == 200
    assert me.json["user"]["role"] == "AUTHOR"


def test_reject_role_request(
    client,
    admin_session,
    pending_request,
    hiker_headers
):
    headers, admin_id = admin_session

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/reject",
        headers=headers,
        json={
            "rejection_reason": "  Nedovoljno iskustva.  "
        }
    )

    assert response.status_code == 200

    result = response.json["role_request"]

    assert result["status"] == "REJECTED"
    assert result["reviewed_by_id"] == admin_id
    assert result["reviewed_at"] is not None

    assert result["rejection_reason"] == (
        "Nedovoljno iskustva."
    )

    assert result["user"]["role"] == "HIKER"

    new_request = client.post(
        "/api/role-requests",
        headers=hiker_headers
    )

    assert new_request.status_code == 201


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"rejection_reason": None},
        {"rejection_reason": "   "},
        {"rejection_reason": 123},
        {"rejection_reason": "x" * 1001},
        {"rejection_reason": "Test", "status": "APPROVED"},
    ]
)
def test_invalid_rejection(
    client,
    admin_session,
    pending_request,
    data
):
    headers, _ = admin_session

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/reject",
        headers=headers,
        json=data
    )

    assert response.status_code == 400


def test_already_reviewed_request(
    client,
    admin_session,
    pending_request
):
    headers, _ = admin_session

    path = f"/api/admin/role-requests/{pending_request}"

    first = client.post(
        f"{path}/approve",
        headers=headers
    )

    assert first.status_code == 200

    second = client.post(
        f"{path}/approve",
        headers=headers
    )

    assert second.status_code == 409

    assert second.json["error"]["code"] == (
        "ROLE_REQUEST_ALREADY_REVIEWED"
    )

    rejection = client.post(
        f"{path}/reject",
        headers=headers,
        json={"rejection_reason": "Test"}
    )

    assert rejection.status_code == 409


@pytest.mark.parametrize(
    "decision",
    ["approve", "reject"]
)
def test_missing_role_request(
    client,
    admin_session,
    decision
):
    headers, _ = admin_session

    data = (
        {"rejection_reason": "Test"}
        if decision == "reject"
        else {}
    )

    response = client.post(
        f"/api/admin/role-requests/2147483647/{decision}",
        headers=headers,
        json=data
    )

    assert response.status_code == 404


def test_delete_user(
    client,
    account,
    admin_session,
    pending_request,
    hiker_headers
):
    _, user = account
    headers, _ = admin_session

    response = client.delete(
        f"/api/admin/users/{user['id']}",
        headers=headers
    )

    assert response.status_code == 204

    me = client.get(
        "/api/auth/me",
        headers=hiker_headers
    )

    assert me.status_code == 401

    users = client.get(
        "/api/admin/users",
        headers=headers
    )

    assert all(
        item["id"] != user["id"]
        for item in users.json["users"]
    )

    requests = client.get(
        "/api/admin/role-requests",
        headers=headers
    )

    assert all(
        item["id"] != pending_request
        for item in requests.json["role_requests"]
    )

    repeated = client.delete(
        f"/api/admin/users/{user['id']}",
        headers=headers
    )

    assert repeated.status_code == 404


def test_admin_cannot_be_deleted(
    client,
    admin_session
):
    headers, admin_id = admin_session

    response = client.delete(
        f"/api/admin/users/{admin_id}",
        headers=headers
    )

    assert response.status_code == 403

    assert response.json["error"]["code"] == (
        "ADMIN_DELETION_NOT_ALLOWED"
    )


def test_delete_missing_user(client, admin_session):
    headers, _ = admin_session

    response = client.delete(
        "/api/admin/users/2147483647",
        headers=headers
    )

    assert response.status_code == 404


def test_approve_rejects_additional_fields(
    client,
    admin_session,
    pending_request
):
    headers, _ = admin_session

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/approve",
        headers=headers,
        json={"role": "ADMIN"}
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/api/admin/users"),
        ("DELETE", "/api/admin/users/1"),
        ("GET", "/api/admin/role-requests"),
        ("POST", "/api/admin/role-requests/1/approve"),
        ("POST", "/api/admin/role-requests/1/reject"),
    ]
)
@pytest.mark.parametrize(
    "role",
    [None, UserRole.HIKER, UserRole.AUTHOR]
)
def test_admin_routes_protected(
    app,
    client,
    account,
    hiker_headers,
    method,
    path,
    role
):
    _, user = account

    headers = {}

    if role is not None:
        headers = hiker_headers

        if role == UserRole.AUTHOR:
            with app.app_context(), db.engine.begin() as connection:
                connection.execute(
                    update(User)
                    .where(User.id == user["id"])
                    .values(role=UserRole.AUTHOR)
                )

    response = client.open(
        path,
        method=method,
        headers=headers
    )

    expected = 401 if role is None else 403

    assert response.status_code == expected


def test_parallel_decisions(
    app,
    client,
    admin_session,
    pending_request,
    hiker_headers
):
    headers, _ = admin_session

    barrier = Barrier(2)

    def review(decision):
        with app.test_client() as parallel_client:
            barrier.wait(timeout=10)

            response = parallel_client.post(
                (
                    f"/api/admin/role-requests/"
                    f"{pending_request}/{decision}"
                ),
                headers=headers,
                json=(
                    {"rejection_reason": "Test"}
                    if decision == "reject"
                    else {}
                )
            )

            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(review, "approve")
        second = executor.submit(review, "reject")

        statuses = sorted([
            first.result(timeout=15),
            second.result(timeout=15),
        ])

    assert statuses == [200, 409]

    history = client.get(
        "/api/role-requests/me",
        headers=hiker_headers
    )

    result = history.json["role_requests"][0]

    me = client.get(
        "/api/auth/me",
        headers=hiker_headers
    )

    expected_role = (
        "AUTHOR"
        if result["status"] == "APPROVED"
        else "HIKER"
    )

    assert result["status"] in (
        "APPROVED",
        "REJECTED"
    )

    assert me.json["user"]["role"] == expected_role

@pytest.mark.parametrize(
    "decision",
    ["approve", "reject"]
)
def test_review_queues_email(
    app,
    client,
    account,
    admin_session,
    pending_request,
    decision,
):
    credentials, _ = account
    headers, _ = admin_session

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/{decision}",
        headers=headers,
        json=(
            {"rejection_reason": "Nedovoljno iskustva."}
            if decision == "reject"
            else {}
        ),
    )

    assert response.status_code == 200

    with app.app_context():

        email = db.session.scalar(
            select(EmailOutbox).where(
                EmailOutbox.role_request_id == pending_request
            )
        )

        assert email is not None
        assert email.recipient_email == credentials["email"]
        assert email.attempts == 0
        assert email.sent_at is None
        assert email.failed_at is None
        assert email.next_attempt_at is not None
        assert email.last_error is None

        if decision == "approve":

            assert "odobren" in email.subject
            assert "odobren" in email.body

        else:

            assert "odbijen" in email.subject
            assert "Nedovoljno iskustva." in email.body


def test_invalid_rejection_does_not_queue_email(
    app,
    client,
    admin_session,
    pending_request,
):
    headers, _ = admin_session

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/reject",
        headers=headers,
        json={"rejection_reason": "   "},
    )

    assert response.status_code == 400

    with app.app_context():

        email = db.session.scalar(
            select(EmailOutbox).where(
                EmailOutbox.role_request_id == pending_request
            )
        )

        assert email is None


def test_duplicate_decision_does_not_queue_second_email(
    app,
    client,
    admin_session,
    pending_request,
):
    headers, _ = admin_session

    path = (
        f"/api/admin/role-requests/"
        f"{pending_request}/approve"
    )

    first = client.post(
        path,
        headers=headers,
    )

    second = client.post(
        path,
        headers=headers,
    )

    assert first.status_code == 200
    assert second.status_code == 409

    with app.app_context():

        emails = db.session.scalars(
            select(EmailOutbox).where(
                EmailOutbox.role_request_id == pending_request
            )
        ).all()

        assert len(emails) == 1


def test_email_queue_failure_rolls_back_decision(
    app,
    client,
    account,
    admin_session,
    pending_request,
    monkeypatch,
):
    _, user = account
    headers, _ = admin_session

    original_queue = admin_service.queue_role_request_email

    def failing_queue(user, role_request):

        original_queue(user, role_request)

        db.session.flush()

        raise RuntimeError("Simulated email queue failure")

    monkeypatch.setattr(
        admin_service,
        "queue_role_request_email",
        failing_queue,
    )

    response = client.post(
        f"/api/admin/role-requests/{pending_request}/approve",
        headers=headers,
    )

    assert response.status_code == 500

    with app.app_context():

        current_user = db.session.get(
            User,
            user["id"],
        )

        role_request = db.session.get(
            RoleRequest,
            pending_request,
        )

        email = db.session.scalar(
            select(EmailOutbox).where(
                EmailOutbox.role_request_id == pending_request
            )
        )

        assert current_user.role == UserRole.HIKER
        assert role_request.status == RoleRequestStatus.PENDING
        assert role_request.reviewed_by_id is None
        assert role_request.reviewed_at is None
        assert email is None