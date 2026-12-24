from app.extensions import db
from app.models import Trail, User
from app.repositories.trail_repository import TrailRepository
from app.schemas.trail_schema import (
    serialize_trail,
    serialize_trail_summary,
)


ALLOWED_IMAGE_TYPES = ("image/jpeg", "image/png")


class TrailNotFound(Exception):
    pass


class TrailNotOwner(Exception):
    pass


def list_trails() -> list[dict]:
    repository = TrailRepository()

    return [
        serialize_trail_summary(trail)
        for trail in repository.list_all()
    ]


def list_my_trails(user: User) -> list[dict]:
    repository = TrailRepository()

    return [
        serialize_trail_summary(trail)
        for trail in repository.list_for_author(user.id)
    ]


def require_trail(trail_id: int):
    repository = TrailRepository()

    trail = repository.get_by_id(trail_id)

    if trail is None:
        raise TrailNotFound

    return trail


def get_trail(trail_id: int) -> dict:
    trail = require_trail(trail_id)
    return serialize_trail(trail)


def create_trail(user: User, data: dict) -> dict:
    repository = TrailRepository()

    try:
        # The author always comes from the authenticated user, never the body.
        trail = Trail(**data, author_id=user.id)

        repository.add(trail)

        db.session.flush()

        db.session.refresh(
            trail,
            attribute_names=["created_at", "updated_at"]
        )

        result = serialize_trail(trail)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise


def update_trail(trail_id: int, user: User, data: dict) -> dict:
    repository = TrailRepository()

    try:
        trail = _get_owned_for_update(repository, trail_id, user)

        for field, value in data.items():
            setattr(trail, field, value)

        db.session.flush()

        db.session.refresh(trail, attribute_names=["updated_at"])

        result = serialize_trail(trail)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise


def delete_trail(trail_id: int, user: User) -> None:
    repository = TrailRepository()

    try:
        trail = _get_owned_for_update(repository, trail_id, user)

        repository.delete(trail)

        db.session.commit()

    except Exception:
        db.session.rollback()
        raise


def save_trail_image(
    trail_id: int,
    user: User,
    image_data: bytes,
    content_type: str
) -> dict:

    repository = TrailRepository()

    try:
        if content_type not in ALLOWED_IMAGE_TYPES:
            raise ValueError("Unsupported trail image type")

        trail = _get_owned_for_update(repository, trail_id, user)

        trail.image = image_data
        trail.image_content_type = content_type

        db.session.flush()

        db.session.refresh(trail, attribute_names=["updated_at"])

        result = serialize_trail(trail)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise


def get_trail_image(trail_id: int) -> tuple[bytes, str] | None:
    repository = TrailRepository()

    row = repository.get_image(trail_id)

    if row is None:
        return None

    image_data, content_type = row

    if not image_data or content_type not in ALLOWED_IMAGE_TYPES:
        return None

    return bytes(image_data), content_type


def _get_owned_for_update(
    repository: TrailRepository,
    trail_id: int,
    user: User
) -> Trail:

    trail = repository.get_by_id_for_update(trail_id)

    if trail is None:
        raise TrailNotFound

    # Ownership is decided from the database row, not from the request.
    # ADMIN has no implicit right to modify someone else's trail.
    if trail.author_id != user.id:
        raise TrailNotOwner

    return trail
