import re

from threading import Lock
from time import time

from flask import current_app, request
from flask_socketio import emit

from flask_jwt_extended import decode_token
from flask_jwt_extended.exceptions import JWTExtendedException
from jwt.exceptions import InvalidTokenError

from sqlalchemy import select

from app.extensions import db, socketio
from app.models import User, UserRole

from app.services.token_revocation import (
    InvalidAccessClaims,
    is_revoked,
)


ADMIN_NAMESPACE = "/admin"


class AdminSocketSessions:

    def __init__(self):
        self._sessions = {}
        self._lock = Lock()

    def add(self, sid: str, claims: dict):

        session = {
            "sub": claims["sub"],
            "jti": claims["jti"],
            "exp": claims["exp"],
            "type": claims["type"],
        }

        with self._lock:
            self._sessions[sid] = session

    def remove(self, sid: str):

        with self._lock:
            self._sessions.pop(sid, None)

    def snapshot(self) -> dict:

        with self._lock:

            return {
                sid: claims.copy()
                for sid, claims in self._sessions.items()
            }


def get_admin_socket_sessions():

    return current_app.extensions[
        "admin_socket_sessions"
    ]


def handle_health_ping():

    emit("health_pong", {
        "status": "connected"
    })


def is_admin_session(claims: dict) -> bool:

    identity = claims.get("sub")

    if (
        not isinstance(identity, str)
        or not re.fullmatch(r"[1-9][0-9]{0,9}", identity)
    ):
        return False

    user_id = int(identity)

    if user_id > 2**31 - 1:
        return False

    if is_revoked(claims):
        return False

    if time() >= claims["exp"]:
        return False

    role = db.session.scalar(
        select(User.role)
        .where(User.id == user_id)
    )

    return role == UserRole.ADMIN


def handle_admin_connect(auth=None):

    if not isinstance(auth, dict):
        return False

    token = auth.get("token")

    if not isinstance(token, str) or not token:
        return False

    try:

        claims = decode_token(token)

        if not is_admin_session(claims):
            return False

        get_admin_socket_sessions().add(
            request.sid,
            claims
        )

        return True

    except (
        JWTExtendedException,
        InvalidTokenError,
        InvalidAccessClaims,
    ):
        return False

    except Exception as exc:

        current_app.logger.error(
            "Admin socket authentication failed (%s)",
            type(exc).__name__
        )

        return False


def handle_admin_disconnect(reason=None):

    get_admin_socket_sessions().remove(
        request.sid
    )

def disconnect_admin_session(sid: str):

    get_admin_socket_sessions().remove(sid)

    try:

        socketio.server.disconnect(
            sid,
            namespace=ADMIN_NAMESPACE
        )

    except Exception as exc:

        current_app.logger.warning(
            "Admin socket disconnect failed (%s)",
            type(exc).__name__
        )


def notify_role_request_created():

    app = current_app._get_current_object()

    sessions = get_admin_socket_sessions().snapshot()

    for sid, claims in sessions.items():

        try:

            with app.app_context():

                authorized = is_admin_session(claims)

            if not authorized or time() >= claims["exp"]:

                disconnect_admin_session(sid)

                continue

            socketio.emit(
                "role_request_created",
                {},
                to=sid,
                namespace=ADMIN_NAMESPACE
            )

        except Exception as exc:

            current_app.logger.warning(
                "Admin socket notification failed (%s)",
                type(exc).__name__
            )

            disconnect_admin_session(sid)

def register_socket_events(app):

    app.extensions["admin_socket_sessions"] = (
        AdminSocketSessions()
    )

    socketio.on_event(
        "health_ping",
        handle_health_ping
    )

    socketio.on_event(
        "connect",
        handle_admin_connect,
        namespace=ADMIN_NAMESPACE
    )

    socketio.on_event(
        "disconnect",
        handle_admin_disconnect,
        namespace=ADMIN_NAMESPACE
    )