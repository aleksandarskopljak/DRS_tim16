from datetime import timedelta
from secrets import token_urlsafe

import pytest

from flask_jwt_extended import (
    create_access_token,
    decode_token,
)

from sqlalchemy import delete, update

from app.extensions import db, socketio
from app.models import User, UserRole

from contextlib import ExitStack
from unittest.mock import patch

from flask_jwt_extended import create_refresh_token

from sqlalchemy.exc import OperationalError

from app.services.token_revocation import RevocationUnavailable


NAMESPACE = "/admin"


@pytest.fixture
def issue_token(app, account):

    _, user = account

    def issue(
        role=UserRole.ADMIN,
        expires_delta=None
    ):

        with app.app_context():

            with db.engine.begin() as connection:

                connection.execute(
                    update(User)
                    .where(User.id == user["id"])
                    .values(role=role)
                )

            return create_access_token(
                identity=str(user["id"]),
                expires_delta=expires_delta
            )

    return issue


def assert_connection(app, auth, expected):

    socket_client = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth=auth
    )

    try:

        assert (
            socket_client.is_connected(NAMESPACE)
            == expected
        )

    finally:

        if socket_client.is_connected(NAMESPACE):
            socket_client.disconnect(
                namespace=NAMESPACE
            )


@pytest.mark.parametrize(
    "auth",
    [
        None,
        {},
        {"token": "invalid-token"},
    ]
)
def test_admin_socket_requires_valid_token(app, auth):

    assert_connection(app, auth, False)


@pytest.mark.parametrize(
    "role,expected",
    [
        (UserRole.HIKER, False),
        (UserRole.AUTHOR, False),
        (UserRole.ADMIN, True),
    ]
)
def test_admin_socket_role_access(
    app,
    issue_token,
    role,
    expected
):

    token = issue_token(role=role)

    assert_connection(
        app,
        {"token": token},
        expected
    )


def test_admin_socket_rejects_expired_token(
    app,
    issue_token
):

    token = issue_token(
        expires_delta=timedelta(seconds=-1)
    )

    assert_connection(
        app,
        {"token": token},
        False
    )


def test_admin_socket_rejects_revoked_token(
    app,
    client,
    issue_token
):

    token = issue_token()

    with app.app_context():

        claims = decode_token(token)

        key = f"auth:revoked:{claims['jti']}"

    try:

        response = client.post(
            "/api/auth/logout",
            headers={
                "Authorization": f"Bearer {token}"
            }
        )

        assert response.status_code == 200

        assert_connection(
            app,
            {"token": token},
            False
        )

    finally:

        app.extensions["redis"].delete(key)

def test_admin_socket_tracks_active_session(
    app,
    issue_token
):

    token = issue_token()

    registry = app.extensions[
        "admin_socket_sessions"
    ]

    assert registry.snapshot() == {}

    socket_client = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    try:

        assert socket_client.is_connected(NAMESPACE)

        sessions = registry.snapshot()

        assert len(sessions) == 1

        claims = next(iter(sessions.values()))

        assert set(claims) == {
            "sub",
            "jti",
            "exp",
            "type",
        }

    finally:

        if socket_client.is_connected(NAMESPACE):
            socket_client.disconnect(
                namespace=NAMESPACE
            )

    assert registry.snapshot() == {}


def test_rejected_socket_is_not_registered(
    app,
    issue_token
):

    token = issue_token(
        role=UserRole.HIKER
    )

    registry = app.extensions[
        "admin_socket_sessions"
    ]

    assert_connection(
        app,
        {"token": token},
        False
    )

    assert registry.snapshot() == {}


def test_multiple_admin_socket_sessions(
    app,
    issue_token
):

    token = issue_token()

    registry = app.extensions[
        "admin_socket_sessions"
    ]

    first = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    second = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    try:

        assert first.is_connected(NAMESPACE)
        assert second.is_connected(NAMESPACE)

        assert len(registry.snapshot()) == 2

        first.disconnect(
            namespace=NAMESPACE
        )

        assert len(registry.snapshot()) == 1

        assert second.is_connected(NAMESPACE)

    finally:

        if first.is_connected(NAMESPACE):
            first.disconnect(namespace=NAMESPACE)

        if second.is_connected(NAMESPACE):
            second.disconnect(namespace=NAMESPACE)

    assert registry.snapshot() == {}

@pytest.fixture
def new_hiker_headers(app, client, login_email):

    credentials = {
        "email": login_email(),
        "password": token_urlsafe(24),
    }

    registration = client.post(
        "/api/auth/register",
        json={
            **credentials,
            "first_name": "Test",
            "last_name": "Planinar",
            "date_of_birth": "2000-01-01",
            "gender": "MALE",
            "country": "Srbija",
            "street": "Testna",
            "street_number": "1",
        }
    )

    assert registration.status_code == 201

    user_id = registration.json["user"]["id"]

    try:

        login = client.post(
            "/api/auth/login",
            json=credentials
        )

        assert login.status_code == 200

        yield {
            "Authorization": (
                f"Bearer {login.json['access_token']}"
            )
        }

    finally:

        with app.app_context():

            with db.engine.begin() as connection:

                connection.execute(
                    delete(User)
                    .where(User.id == user_id)
                )


def test_new_role_request_notifies_admins(
    app,
    client,
    issue_token,
    new_hiker_headers
):

    token = issue_token()

    first = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    second = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    public_socket = socketio.test_client(app)

    try:

        assert first.is_connected(NAMESPACE)
        assert second.is_connected(NAMESPACE)
        assert public_socket.is_connected()

        response = client.post(
            "/api/role-requests",
            headers=new_hiker_headers
        )

        assert response.status_code == 201

        for admin_socket in (first, second):

            events = admin_socket.get_received(
                NAMESPACE
            )

            notifications = [
                event
                for event in events
                if event["name"] == "role_request_created"
            ]

            assert len(notifications) == 1

            assert notifications[0]["args"] == [{}]

        assert not any(
            event["name"] == "role_request_created"
            for event in public_socket.get_received()
        )

        duplicate = client.post(
            "/api/role-requests",
            headers=new_hiker_headers
        )

        assert duplicate.status_code == 409

        assert first.get_received(NAMESPACE) == []
        assert second.get_received(NAMESPACE) == []

    finally:

        if first.is_connected(NAMESPACE):
            first.disconnect(namespace=NAMESPACE)

        if second.is_connected(NAMESPACE):
            second.disconnect(namespace=NAMESPACE)

        if public_socket.is_connected():
            public_socket.disconnect()

@pytest.mark.parametrize(
    "reason",
    [
        "expired",
        "revoked",
        "role_changed",
        "deleted",
        "redis_unavailable",
        "database_unavailable",
    ]
)
def test_admin_socket_session_revalidation(
    app,
    client,
    issue_token,
    new_hiker_headers,
    reason
):

    token = issue_token()

    with app.app_context():

        claims = decode_token(token)

    user_id = int(claims["sub"])

    key = f"auth:revoked:{claims['jti']}"

    registry = app.extensions[
        "admin_socket_sessions"
    ]

    admin_socket = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    try:

        assert admin_socket.is_connected(NAMESPACE)

        assert len(registry.snapshot()) == 1

        with ExitStack() as stack:

            if reason == "expired":

                stack.enter_context(
                    patch(
                        "app.routes.socket_events.time",
                        return_value=claims["exp"]
                    )
                )

            elif reason == "revoked":

                logout = client.post(
                    "/api/auth/logout",
                    headers={
                        "Authorization": f"Bearer {token}"
                    }
                )

                assert logout.status_code == 200

            elif reason == "role_changed":

                with app.app_context():

                    with db.engine.begin() as connection:

                        connection.execute(
                            update(User)
                            .where(User.id == user_id)
                            .values(role=UserRole.HIKER)
                        )

            elif reason == "deleted":

                with app.app_context():

                    with db.engine.begin() as connection:

                        connection.execute(
                            delete(User)
                            .where(User.id == user_id)
                        )

            elif reason == "redis_unavailable":

                stack.enter_context(
                    patch(
                        "app.routes.socket_events.is_revoked",
                        side_effect=RevocationUnavailable()
                    )
                )

            elif reason == "database_unavailable":

                stack.enter_context(
                    patch(
                        "app.routes.socket_events.select",
                        side_effect=OperationalError(
                            "SELECT",
                            {},
                            RuntimeError(
                                "Test database unavailable"
                            )
                        )
                    )
                )

            notification = stack.enter_context(
                patch.object(
                    socketio,
                    "emit",
                    wraps=socketio.emit
                )
            )

            response = client.post(
                "/api/role-requests",
                headers=new_hiker_headers
            )

            assert response.status_code == 201

            notification.assert_not_called()

        assert not admin_socket.is_connected(NAMESPACE)

        assert registry.snapshot() == {}

    finally:

        if admin_socket.is_connected(NAMESPACE):

            admin_socket.disconnect(
                namespace=NAMESPACE
            )

        if reason == "revoked":

            app.extensions["redis"].delete(key)

@pytest.mark.parametrize(
    "identity",
    [
        "0",
        "2147483648",
        "invalid-user",
    ]
)
def test_admin_socket_rejects_invalid_identity(
    app,
    identity
):

    with app.app_context():

        token = create_access_token(
            identity=identity
        )

    assert_connection(
        app,
        {"token": token},
        False
    )


def test_admin_socket_rejects_refresh_token(
    app,
    issue_token
):

    access_token = issue_token()

    with app.app_context():

        identity = decode_token(
            access_token
        )["sub"]

        refresh_token = create_refresh_token(
            identity=identity
        )

    assert_connection(
        app,
        {"token": refresh_token},
        False
    )


def test_admin_socket_rejects_deleted_user(
    app,
    issue_token
):

    token = issue_token()

    with app.app_context():

        claims = decode_token(token)

        with db.engine.begin() as connection:

            connection.execute(
                delete(User)
                .where(
                    User.id == int(claims["sub"])
                )
            )

    assert_connection(
        app,
        {"token": token},
        False
    )


@pytest.mark.parametrize(
    "target,error",
    [
        (
            "app.routes.socket_events.is_revoked",
            RevocationUnavailable()
        ),
        (
            "app.routes.socket_events.select",
            OperationalError(
                "SELECT",
                {},
                RuntimeError(
                    "Test database unavailable"
                )
            )
        ),
    ]
)
def test_admin_socket_dependency_failure(
    app,
    issue_token,
    target,
    error
):

    token = issue_token()

    with patch(target, side_effect=error):

        assert_connection(
            app,
            {"token": token},
            False
        )

    registry = app.extensions[
        "admin_socket_sessions"
    ]

    assert registry.snapshot() == {}

def test_failed_role_request_commit_has_no_notification(
    app,
    client,
    issue_token,
    new_hiker_headers
):

    token = issue_token()

    admin_socket = socketio.test_client(
        app,
        namespace=NAMESPACE,
        auth={"token": token}
    )

    try:

        assert admin_socket.is_connected(NAMESPACE)

        with patch.object(
            db.session,
            "commit",
            side_effect=OperationalError(
                "COMMIT",
                {},
                RuntimeError("Test commit failure")
            )
        ):

            response = client.post(
                "/api/role-requests",
                headers=new_hiker_headers
            )

        assert response.status_code == 503

        assert admin_socket.get_received(
            NAMESPACE
        ) == []

        history = client.get(
            "/api/role-requests/me",
            headers=new_hiker_headers
        )

        assert history.status_code == 200

        assert history.json["role_requests"] == []

    finally:

        if admin_socket.is_connected(NAMESPACE):

            admin_socket.disconnect(
                namespace=NAMESPACE
            )


def test_notification_failure_preserves_role_request(
    client,
    new_hiker_headers
):

    with patch(
        "app.routes.role_request_routes.notify_role_request_created",
        side_effect=RuntimeError(
            "Test notification failure"
        )
    ):

        response = client.post(
            "/api/role-requests",
            headers=new_hiker_headers
        )

    assert response.status_code == 201

    history = client.get(
        "/api/role-requests/me",
        headers=new_hiker_headers
    )

    assert history.status_code == 200

    assert history.json["role_requests"] == [
        response.json["role_request"]
    ]