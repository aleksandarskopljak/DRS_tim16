from psycopg2.errorcodes import UNIQUE_VIOLATION
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Rating, User, UserRole
from app.repositories.rating_repository import RatingRepository
from app.repositories.trail_repository import TrailRepository


class RatingTrailNotFound(Exception):
    pass


class RatingNotAllowed(Exception):
    pass


class RatingAlreadyExists(Exception):
    pass


class RatingNotFound(Exception):
    pass


def get_rating_summary(
    trail_id: int, user_id: int
) -> dict:
    if not 1 <= trail_id <= 2**31 - 1:
        raise RatingTrailNotFound

    trail = TrailRepository().get_by_id(trail_id)

    if trail is None:
        raise RatingTrailNotFound

    return RatingRepository().get_summary(
        trail_id, user_id
    )


def save_rating(
    trail_id: int,
    user_id: int,
    value: int,
    *,
    update_existing: bool = False,
) -> dict:
    repository = RatingRepository()

    try:
        if not 1 <= trail_id <= 2**31 - 1:
            raise RatingTrailNotFound

        user = db.session.scalar(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if user is None or user.role not in (
            UserRole.HIKER,
            UserRole.AUTHOR,
        ):
            raise RatingNotAllowed

        trail = TrailRepository().get_by_id_for_update(
            trail_id
        )

        if trail is None:
            raise RatingTrailNotFound

        if trail.author_id == user_id:
            raise RatingNotAllowed

        existing = repository.get_for_user(
            user_id, trail_id
        )

        if update_existing:
            if existing is None:
                raise RatingNotFound

            existing.rating = value

        else:
            if existing is not None:
                raise RatingAlreadyExists

            repository.add(
                Rating(
                    user_id=user_id,
                    trail_id=trail_id,
                    rating=value,
                )
            )

        db.session.flush()

        result = repository.get_summary(
            trail_id, user_id
        )

        db.session.commit()

        return result

    except IntegrityError as exc:
        db.session.rollback()

        diag = getattr(exc.orig, "diag", None)

        if (
            getattr(exc.orig, "pgcode", None)
            == UNIQUE_VIOLATION
            and getattr(diag, "constraint_name", None)
            == "uq_ratings_user_trail"
        ):
            raise RatingAlreadyExists from None

        raise

    except Exception:
        db.session.rollback()
        raise