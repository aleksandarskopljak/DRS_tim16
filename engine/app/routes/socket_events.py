from flask_socketio import emit

from app.extensions import socketio


def handle_health_ping():
    emit("health_pong", {
        "status": "connected"
    })


def register_socket_events():
    socketio.on_event(
        "health_ping",
        handle_health_ping
    )