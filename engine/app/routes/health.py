from flask import Blueprint, jsonify, current_app
from sqlalchemy import text

from app.extensions import db


health_bp = Blueprint(
    "health",
    __name__,
    url_prefix="/api"
)


@health_bp.get("/health")
def health():
    return jsonify({
        "status": "healthy",
        "service": "DRS Hiking Trails Engine"
    }), 200


@health_bp.get("/health/dependencies")
def dependencies():
    database_status = "disconnected"
    redis_status = "disconnected"

    try:
        db.session.execute(text("SELECT 1"))
        database_status = "connected"
    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "PostgreSQL health check failed"
        )

    try:
        redis_client = current_app.extensions["redis"]

        if redis_client.ping():
            redis_status = "connected"

    except Exception:
        current_app.logger.exception(
            "Redis health check failed"
        )

    healthy = (
        database_status == "connected"
        and redis_status == "connected"
    )

    return jsonify({
        "status": "healthy" if healthy else "degraded",
        "service": "DRS Hiking Trails Engine",
        "database": database_status,
        "redis": redis_status
    }), 200 if healthy else 503