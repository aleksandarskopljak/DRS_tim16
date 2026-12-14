from secrets import token_urlsafe

import pytest

from app import create_app
from app.extensions import socketio


@pytest.fixture
def app():
    return create_app({"TESTING": True, "JWT_SECRET_KEY": token_urlsafe(32)})


@pytest.fixture
def client(app):
    return app.test_client()


def test_health_endpoint(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json()["status"] == "healthy"


def test_dependencies_endpoint(client):
    response = client.get("/api/health/dependencies")

    assert response.status_code == 200

    data = response.get_json()

    assert data["status"] == "healthy"
    assert data["database"] == "connected"
    assert data["redis"] == "connected"


def test_websocket_connection(app):
    socket_client = socketio.test_client(app)

    assert socket_client.is_connected()

    socket_client.disconnect()


def test_websocket_ping_pong(app):
    socket_client = socketio.test_client(app)

    socket_client.emit("health_ping")

    received = socket_client.get_received()

    assert any(
        event["name"] == "health_pong"
        and event["args"][0]["status"] == "connected"
        for event in received
    )

    socket_client.disconnect()