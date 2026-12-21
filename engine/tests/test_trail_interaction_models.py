from secrets import token_urlsafe
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models import (
    Comment,
    Favorite,
    Rating,
    TimeOfDay,
    Trail,
    TrailDifficulty,
    TrailSeason,
    TrailType,
    User,
    UserRole,
)


@pytest.fixture
def trail_context(session, user):
    author = User(
        first_name="Test",
        last_name="Author",
        email=f"author-{uuid4().hex}@example.org",
        date_of_birth=user.date_of_birth,
        gender=user.gender,
        country=user.country,
        street=user.street,
        street_number=user.street_number,
        role=UserRole.AUTHOR,
    )

    author.set_password(token_urlsafe(24))

    session.add_all([user, author])
    session.flush()

    trail = Trail(
        author_id=author.id,
        name="Test trail",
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
        equipment="Hiking shoes and water",
        route_description="Test route",
    )

    session.add(trail)
    session.flush()

    return user, author, trail


def create_interaction(model, user_id, trail_id):
    values = {
        "user_id": user_id,
        "trail_id": trail_id,
    }

    if model is Rating:
        values["rating"] = 4
    elif model is Comment:
        values["content"] = "Odlicna staza!"

    return model(**values)


@pytest.mark.parametrize("model", [Rating, Comment, Favorite])
def test_create_interaction(session, trail_context, model):
    user, _, trail = trail_context

    interaction = create_interaction(
        model, user.id, trail.id
    )

    session.add(interaction)
    session.flush()
    session.refresh(interaction)

    assert isinstance(interaction.id, int)
    assert interaction.user_id == user.id
    assert interaction.trail_id == trail.id
    assert interaction.created_at is not None
    assert interaction.user.id == user.id
    assert interaction.trail.id == trail.id


@pytest.mark.parametrize("value", [-1, 0, 6])
def test_invalid_rating(session, trail_context, value):
    user, _, trail = trail_context

    with pytest.raises(IntegrityError) as error:
        with session.begin_nested():
            session.add(
                Rating(
                    user_id=user.id,
                    trail_id=trail.id,
                    rating=value,
                )
            )
            session.flush()

    assert error.value.orig.pgcode == "23514"
    assert (
        error.value.orig.diag.constraint_name
        == "ck_ratings_value"
    )


@pytest.mark.parametrize(
    "model, constraint",
    [
        (Rating, "uq_ratings_user_trail"),
        (Favorite, "uq_favorites_user_trail"),
    ],
)
def test_duplicate_interaction(
    session, trail_context, model, constraint
):
    user, _, trail = trail_context

    session.add(
        create_interaction(model, user.id, trail.id)
    )
    session.flush()

    with pytest.raises(IntegrityError) as error:
        with session.begin_nested():
            session.add(
                create_interaction(model, user.id, trail.id)
            )
            session.flush()

    assert error.value.orig.pgcode == "23505"
    assert error.value.orig.diag.constraint_name == constraint


@pytest.mark.parametrize("content", ["", "   "])
def test_empty_comment(session, trail_context, content):
    user, _, trail = trail_context

    with pytest.raises(IntegrityError) as error:
        with session.begin_nested():
            session.add(
                Comment(
                    user_id=user.id,
                    trail_id=trail.id,
                    content=content,
                )
            )
            session.flush()

    assert error.value.orig.pgcode == "23514"
    assert (
        error.value.orig.diag.constraint_name
        == "ck_comments_content"
    )


def test_multiple_comments(session, trail_context):
    user, _, trail = trail_context

    session.add_all([
        Comment(
            user_id=user.id,
            trail_id=trail.id,
            content="Prvi komentar",
        ),
        Comment(
            user_id=user.id,
            trail_id=trail.id,
            content="Drugi komentar",
        ),
    ])

    session.flush()

    count = session.scalar(
        select(func.count())
        .select_from(Comment)
        .where(
            Comment.user_id == user.id,
            Comment.trail_id == trail.id,
        )
    )

    assert count == 2


def test_update_rating(session, trail_context):
    user, _, trail = trail_context

    rating = Rating(
        user_id=user.id,
        trail_id=trail.id,
        rating=3,
    )

    session.add(rating)
    session.flush()

    rating_id = rating.id
    rating.rating = 5

    session.flush()
    session.refresh(rating)

    assert rating.id == rating_id
    assert rating.rating == 5
    assert rating.updated_at is not None


@pytest.mark.parametrize("target", ["user", "trail", "author"])
def test_cascade_delete(session, trail_context, target):
    user, author, trail = trail_context

    user_id = user.id
    trail_id = trail.id
    author_id = author.id

    models = [Rating, Comment, Favorite]

    for model in models:
        session.add(
            create_interaction(model, user_id, trail_id)
        )

    session.flush()

    if target == "user":
        session.execute(
            delete(User).where(User.id == user_id)
        )
    elif target == "trail":
        session.execute(
            delete(Trail).where(Trail.id == trail_id)
        )
    else:
        session.execute(
            delete(User).where(User.id == author_id)
        )

    session.flush()

    for model in models:
        count = session.scalar(
            select(func.count())
            .select_from(model)
            .where(
                model.user_id == user_id,
                model.trail_id == trail_id,
            )
        )

        assert count == 0


@pytest.mark.parametrize("model", [Rating, Comment, Favorite])
@pytest.mark.parametrize("field", ["user_id", "trail_id"])
def test_invalid_foreign_key(
    session, trail_context, model, field
):
    user, _, trail = trail_context

    user_id = -1 if field == "user_id" else user.id
    trail_id = -1 if field == "trail_id" else trail.id

    with pytest.raises(IntegrityError) as error:
        with session.begin_nested():
            session.add(
                create_interaction(model, user_id, trail_id)
            )
            session.flush()

    assert error.value.orig.pgcode == "23503"