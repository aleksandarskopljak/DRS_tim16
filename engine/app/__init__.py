from pathlib import Path

from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv
from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.cli import create_admin_command
from app.extensions import db, migrate, jwt, socketio
from app.middleware.auth import register_jwt_callbacks
from app.routes.auth_routes import auth_bp
from app.routes.user_routes import user_bp
from app.routes.health import health_bp
from app.routes.socket_events import register_socket_events
from app.routes.role_request_routes import role_request_bp
from app.routes.admin_routes import admin_bp
from app.routes.trail_routes import trail_bp
from app.routes.rating_routes import rating_bp
from app.routes.comment_routes import comment_bp
from app.routes.favorite_routes import favorite_bp


def create_app(test_config=None):
    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(env_path)

    from app.config import Config, auth_settings, validate_auth_config

    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(auth_settings())
    if test_config is not None:
        app.config.update(test_config)
    validate_auth_config(app.config)

    from app import models  # Register tables before Flask-Migrate inspects metadata.

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    register_jwt_callbacks()

    app.extensions["redis"] = Redis.from_url(
        app.config["REDIS_URL"],
        decode_responses=True,
        socket_connect_timeout=3,
        # Never replay a failed-attempt increment after an ambiguous timeout.
        retry=Retry(NoBackoff(), 0),
        socket_timeout=3
    )

    CORS(
        app,
        origins=[app.config["CLIENT_URL"]],
        expose_headers=["Retry-After"],
    )

    socketio.init_app(
        app,
        cors_allowed_origins=[app.config["CLIENT_URL"]],
        async_mode="threading"
    )

    register_socket_events(app)

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(role_request_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(trail_bp)
    app.register_blueprint(rating_bp)
    app.register_blueprint(comment_bp)
    app.register_blueprint(favorite_bp)
    app.cli.add_command(create_admin_command)

    return app