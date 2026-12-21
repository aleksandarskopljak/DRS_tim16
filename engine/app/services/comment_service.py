from sqlalchemy import select

from app.extensions import db
from app.models import Comment, User, UserRole
from app.repositories.comment_repository import CommentRepository
from app.repositories.trail_repository import TrailRepository
from app.schemas.comment_schema import serialize_comment


class CommentTrailNotFound(Exception):
    pass


class CommentNotFound(Exception):
    pass


class CommentNotAllowed(Exception):
    pass


def _lock_user(user_id: int) -> User:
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
        raise CommentNotAllowed

    return user


def get_trail_comments(trail_id: int) -> list[dict]:
    if not 1 <= trail_id <= 2**31 - 1:
        raise CommentTrailNotFound

    trail = TrailRepository().get_by_id(trail_id)

    if trail is None:
        raise CommentTrailNotFound

    repository = CommentRepository()

    return [
        serialize_comment(comment)
        for comment in repository.list_for_trail(trail_id)
    ]


def create_comment(
    trail_id: int,
    user_id: int,
    content: str,
) -> dict:
    repository = CommentRepository()

    try:
        if not 1 <= trail_id <= 2**31 - 1:
            raise CommentTrailNotFound

        _lock_user(user_id)

        trail = TrailRepository().get_by_id_for_update(
            trail_id
        )

        if trail is None:
            raise CommentTrailNotFound

        if trail.author_id == user_id:
            raise CommentNotAllowed

        comment = Comment(
            user_id=user_id,
            trail_id=trail_id,
            content=content,
        )

        repository.add(comment)
        db.session.flush()

        result = serialize_comment(comment)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise


def _get_owned_comment(
    comment_id: int,
    user_id: int,
) -> Comment:
    if not 1 <= comment_id <= 2**31 - 1:
        raise CommentNotFound

    _lock_user(user_id)

    repository = CommentRepository()

    comment = repository.get_by_id(comment_id)

    if comment is None:
        raise CommentNotFound

    if comment.user_id != user_id:
        raise CommentNotAllowed

    trail = TrailRepository().get_by_id_for_update(
        comment.trail_id
    )

    if trail is None:
        raise CommentNotFound

    comment = repository.get_by_id_for_update(
        comment_id
    )

    if comment is None:
        raise CommentNotFound

    if comment.user_id != user_id:
        raise CommentNotAllowed

    return comment


def update_comment(
    comment_id: int,
    user_id: int,
    content: str,
) -> dict:
    try:
        comment = _get_owned_comment(
            comment_id,
            user_id,
        )

        comment.content = content

        db.session.flush()

        result = serialize_comment(comment)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise


def delete_comment(
    comment_id: int,
    user_id: int,
) -> None:
    try:
        comment = _get_owned_comment(
            comment_id,
            user_id,
        )

        CommentRepository().delete(comment)

        db.session.commit()

    except Exception:
        db.session.rollback()
        raise