from concurrent.futures import ThreadPoolExecutor
from datetime import date
from secrets import token_urlsafe
from threading import Barrier
from uuid import uuid4

import pytest
from flask_jwt_extended import create_access_token
from sqlalchemy import delete

from app.extensions import db
from app.models import (
    TimeOfDay,
    Trail,
    TrailDifficulty,
    TrailSeason,
    TrailType,
    User,
    UserRole,
)


@pytest.fixture
def rating_context(app):
    user_ids = []

    try:
        with app.app_context():
            users = {}

            for name, role in [
                ("hiker", UserRole.HIKER),
                ("owner", UserRole.AUTHOR),
                ("other_author", UserRole.AUTHOR),
                ("admin", UserRole.ADMIN),
            ]:
                user = User(
                    first_name="Test",
                    last_name=name,
                    email=f"{uuid4().hex}@example.org",
                    date_of_birth=date(2000, 1, 1),
                    gender="MALE",
                    country="Srbija",
                    street="Testna",
                    street_number="1",
                    role=role,
                )

                user.set_password(token_urlsafe(24))
                db.session.add(user)

                users[name] = user

            db.session.flush()

            user_ids = [
                user.id for user in users.values()
            ]

            trail = Trail(
                author_id=users["owner"].id,
                name="Test rating trail",
                mountain_range="Fruska gora",
                trail_type=TrailType.CIRCULAR,
                length_km=8.5,
                elevation_gain_m=350,
                highest_point_m=539,
                highest_point_lat=45.15,
                highest_point_lng=19.71,
                recommended_season=TrailSeason.SPRING,
                recommended_time_of_day=TimeOfDay.MORNING,
                estimated_duration_minutes=180,
                difficulty=TrailDifficulty.MEDIUM,
                max_group_size=5,
                equipment="Water",
                route_description="Test route",
            )

            db.session.add(trail)
            db.session.flush()

            path = f"/api/trails/{trail.id}/ratings"

            headers = {
                name: {
                    "Authorization": (
                        f"Bearer {create_access_token(identity=str(user.id))}"
                    )
                }
                for name, user in users.items()
            }

            db.session.commit()

        yield path, headers

    finally:
        if user_ids:
            with app.app_context(), db.engine.begin() as connection:
                connection.execute(
                    delete(User).where(
                        User.id.in_(user_ids)
                    )
                )


def test_empty_rating_summary(client, rating_context):
    path, headers = rating_context

    response = client.get(
        path,
        headers=headers["hiker"],
    )

    assert response.status_code == 200
    assert response.json["average_rating"] is None
    assert response.json["rating_count"] == 0
    assert response.json["my_rating"] is None
    assert "no-store" in response.headers["Cache-Control"]


def test_create_rating(client, rating_context):
    path, headers = rating_context

    response = client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 4},
    )

    assert response.status_code == 201
    assert response.json["average_rating"] == 4
    assert response.json["rating_count"] == 1
    assert response.json["my_rating"] == 4


def test_rating_average(client, rating_context):
    path, headers = rating_context

    first = client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 4},
    )

    second = client.post(
        path,
        headers=headers["other_author"],
        json={"rating": 5},
    )

    assert first.status_code == 201
    assert second.status_code == 201

    summary = client.get(
        path,
        headers=headers["hiker"],
    )

    assert summary.status_code == 200
    assert summary.json["average_rating"] == 4.5
    assert summary.json["rating_count"] == 2
    assert summary.json["my_rating"] == 4


def test_duplicate_rating(client, rating_context):
    path, headers = rating_context

    assert client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 4},
    ).status_code == 201

    response = client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 5},
    )

    assert response.status_code == 409
    assert (
        response.json["error"]["code"]
        == "RATING_ALREADY_EXISTS"
    )

    summary = client.get(
        path,
        headers=headers["hiker"],
    )

    assert summary.json["my_rating"] == 4
    assert summary.json["rating_count"] == 1


def test_update_rating(client, rating_context):
    path, headers = rating_context

    assert client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 3},
    ).status_code == 201

    response = client.patch(
        f"{path}/me",
        headers=headers["hiker"],
        json={"rating": 5},
    )

    assert response.status_code == 200
    assert response.json["my_rating"] == 5
    assert response.json["average_rating"] == 5
    assert response.json["rating_count"] == 1


def test_update_missing_rating(client, rating_context):
    path, headers = rating_context

    response = client.patch(
        f"{path}/me",
        headers=headers["hiker"],
        json={"rating": 5},
    )

    assert response.status_code == 404
    assert response.json["error"]["code"] == "RATING_NOT_FOUND"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"rating": 0},
        {"rating": 6},
        {"rating": -1},
        {"rating": True},
        {"rating": 3.5},
        {"rating": "4"},
        {"rating": None},
        {"rating": 4, "user_id": 1},
        [],
    ],
)
@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_invalid_rating(
    client, rating_context, payload, method
):
    path, headers = rating_context

    if method == "PATCH":
        path += "/me"

    response = client.open(
        path,
        method=method,
        headers=headers["hiker"],
        json=payload,
    )

    assert response.status_code == 400
    assert response.json["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("method", ["GET", "POST", "PATCH"])
def test_authentication_required(
    client, rating_context, method
):
    path, _ = rating_context

    if method == "PATCH":
        path += "/me"

    response = client.open(
        path,
        method=method,
        json={"rating": 4},
    )

    assert response.status_code == 401


@pytest.mark.parametrize("method", ["GET", "POST", "PATCH"])
def test_admin_forbidden(client, rating_context, method):
    path, headers = rating_context

    if method == "PATCH":
        path += "/me"

    response = client.open(
        path,
        method=method,
        headers=headers["admin"],
        json={"rating": 4},
    )

    assert response.status_code == 403


@pytest.mark.parametrize("method", ["POST", "PATCH"])
def test_owner_cannot_rate_own_trail(
    client, rating_context, method
):
    path, headers = rating_context

    if method == "PATCH":
        path += "/me"

    response = client.open(
        path,
        method=method,
        headers=headers["owner"],
        json={"rating": 4},
    )

    assert response.status_code == 403


def test_owner_can_view_ratings(client, rating_context):
    path, headers = rating_context

    assert client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 4},
    ).status_code == 201

    response = client.get(
        path,
        headers=headers["owner"],
    )

    assert response.status_code == 200
    assert response.json["average_rating"] == 4
    assert response.json["my_rating"] is None


def test_cannot_update_other_users_rating(
    client, rating_context
):
    path, headers = rating_context

    assert client.post(
        path,
        headers=headers["hiker"],
        json={"rating": 5},
    ).status_code == 201

    response = client.patch(
        f"{path}/me",
        headers=headers["other_author"],
        json={"rating": 1},
    )

    assert response.status_code == 404

    summary = client.get(
        path,
        headers=headers["hiker"],
    )

    assert summary.json["my_rating"] == 5
    assert summary.json["rating_count"] == 1


@pytest.mark.parametrize("method", ["GET", "POST", "PATCH"])
def test_missing_trail(client, rating_context, method):
    _, headers = rating_context

    path = "/api/trails/2147483648/ratings"

    if method == "PATCH":
        path += "/me"

    response = client.open(
        path,
        method=method,
        headers=headers["hiker"],
        json={"rating": 4},
    )

    assert response.status_code == 404
    assert response.json["error"]["code"] == "TRAIL_NOT_FOUND"


def test_concurrent_duplicate_rating(app, rating_context):
    path, headers = rating_context

    barrier = Barrier(2)

    def submit():
        with app.test_client() as client:
            barrier.wait(timeout=10)

            response = client.post(
                path,
                headers=headers["hiker"],
                json={"rating": 4},
            )

            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(submit)
        second = executor.submit(submit)

        statuses = sorted([
            first.result(timeout=20),
            second.result(timeout=20),
        ])

    assert statuses == [201, 409]

    with app.test_client() as client:
        summary = client.get(
            path,
            headers=headers["hiker"],
        )

    assert summary.json["rating_count"] == 1