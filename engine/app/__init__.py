from pathlib import Path

from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv
from redis import Redis

from app.extensions import db, migrate, jwt, socketio
from app.routes.health import health_bp
from app.routes.socket_events import register_socket_events


def create_app():
    env_path = Path(__file__).resolve().parents[2] / ".env"
    load_dotenv(env_path)

    from app.config import Config

    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    app.extensions["redis"] = Redis.from_url(
        app.config["REDIS_URL"],
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3
    )

    CORS(
        app,
        origins=[app.config["CLIENT_URL"]]
    )

    socketio.init_app(
        app,
        cors_allowed_origins=[app.config["CLIENT_URL"]],
        async_mode="threading"
    )

    register_socket_events()

    app.register_blueprint(health_bp)

    return app