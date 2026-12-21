import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import Trail


@pytest.fixture
def saved_user(session, user):
    session.add(user)
    session.flush()
    return user


def test_create_trail(session, saved_user, trail_data):
    flags = ("is_marked", "has_water_source", "has_mountain_hut", "kid_friendly", "pet_friendly")
    data = {key: value for key, value in trail_data.items() if key not in flags}
    trail = Trail(**data, author_id=saved_user.id)

    session.add(trail)
    session.flush()

    assert trail.id is not None
    assert trail.author is saved_user
    assert trail.created_at is not None
    assert trail.updated_at is not None
    assert trail.image is None
    assert not any(getattr(trail, flag) for flag in flags)


@pytest.mark.parametrize(
    "changes,constraint",
    [
        ({"name": "   "}, "ck_trails_name"),
        ({"mountain_range": ""}, "ck_trails_mountain_range"),
        ({"length_km": -1}, "ck_trails_length"),
        ({"length_km": 0}, "ck_trails_length"),
        ({"elevation_gain_m": -1}, "ck_trails_elevation_gain"),
        ({"highest_point_lat": 90.5}, "ck_trails_coordinates"),
        ({"highest_point_lat": -90.5}, "ck_trails_coordinates"),
        ({"highest_point_lng": 180.5}, "ck_trails_coordinates"),
        ({"highest_point_lng": -180.5}, "ck_trails_coordinates"),
        ({"estimated_duration_minutes": 0}, "ck_trails_duration"),
        ({"max_group_size": 0}, "ck_trails_group_size"),
        ({"image": b"data"}, "ck_trails_image"),
        ({"image_content_type": "image/png"}, "ck_trails_image"),
    ]
)
def test_check_constraints(session, saved_user, trail_data, changes, constraint):
    with pytest.raises(IntegrityError) as error:
        with session.begin_nested():
            session.add(Trail(**{**trail_data, **changes}, author_id=saved_user.id))
            session.flush()

    assert error.value.orig.diag.constraint_name == constraint


def test_author_is_required(session, trail_data):
    with pytest.raises(IntegrityError) as error:
        with session.begin_nested():
            session.add(Trail(**trail_data))
            session.flush()

    assert error.value.orig.diag.column_name == "author_id"


def test_delete_user_removes_trails(session, saved_user, trail_data):
    trail = Trail(**trail_data, author_id=saved_user.id)
    session.add(trail)
    session.flush()
    trail_id = trail.id

    session.delete(saved_user)
    session.flush()

    assert session.scalar(select(Trail.id).where(Trail.id == trail_id)) is None
