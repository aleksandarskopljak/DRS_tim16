from sqlalchemy import select
from sqlalchemy.orm import defer, joinedload

from app.extensions import db
from app.models import Trail, User


class TrailRepository:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

    @staticmethod
    def _with_author(query):
        return query.options(
            joinedload(Trail.author).load_only(
                User.id,
                User.first_name,
                User.last_name,
            )
        )

    def get_by_id(self, trail_id: int) -> Trail | None:
        query = self._with_author(
            select(Trail)
            .where(Trail.id == trail_id)
            .options(defer(Trail.image))
        )

        return self.session.scalar(query)

    def get_by_id_for_update(self, trail_id: int) -> Trail | None:
        # Lock only the trail row; the author is loaded separately when needed.
        query = (
            select(Trail)
            .where(Trail.id == trail_id)
            .options(defer(Trail.image))
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.session.scalar(query)

    def get_image(self, trail_id: int) -> tuple[bytes | None, str | None] | None:
        query = select(Trail.image, Trail.image_content_type).where(
            Trail.id == trail_id
        )

        row = self.session.execute(query).first()

        return None if row is None else (row.image, row.image_content_type)

    def list_all(self) -> list[Trail]:
        query = self._with_author(
            select(Trail)
            .options(defer(Trail.image))
            .order_by(Trail.created_at.desc(), Trail.id.desc())
        )

        return list(self.session.scalars(query).all())

    def list_for_author(self, author_id: int) -> list[Trail]:
        query = self._with_author(
            select(Trail)
            .where(Trail.author_id == author_id)
            .options(defer(Trail.image))
            .order_by(Trail.created_at.desc(), Trail.id.desc())
        )

        return list(self.session.scalars(query).all())

    def add(self, trail: Trail) -> None:
        self.session.add(trail)

    def delete(self, trail: Trail) -> None:
        self.session.delete(trail)
