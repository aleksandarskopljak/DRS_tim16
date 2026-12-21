from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Comment, User


class CommentRepository:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

    def get_by_id(self, comment_id: int) -> Comment | None:
        query = select(Comment).where(
            Comment.id == comment_id
        )

        return self.session.scalar(query)

    def get_by_id_for_update(
        self, comment_id: int
    ) -> Comment | None:
        query = (
            select(Comment)
            .where(Comment.id == comment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.session.scalar(query)

    def list_for_trail(
        self, trail_id: int
    ) -> list[Comment]:
        query = (
            select(Comment)
            .where(Comment.trail_id == trail_id)
            .options(
                joinedload(Comment.user).load_only(
                    User.id,
                    User.first_name,
                    User.last_name,
                )
            )
            .order_by(
                Comment.created_at.desc(),
                Comment.id.desc(),
            )
        )

        return list(
            self.session.scalars(query).all()
        )

    def add(self, comment: Comment) -> None:
        self.session.add(comment)

    def delete(self, comment: Comment) -> None:
        self.session.delete(comment)