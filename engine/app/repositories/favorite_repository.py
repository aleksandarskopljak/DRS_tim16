from sqlalchemy import select
from sqlalchemy.orm import defer, joinedload

from app.extensions import db
from app.models import Favorite, Trail, User


class FavoriteRepository:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

    def get_for_user(
        self,
        user_id: int,
        trail_id: int,
    ) -> Favorite | None:
        query = select(Favorite).where(
            Favorite.user_id == user_id,
            Favorite.trail_id == trail_id,
        )

        return self.session.scalar(query)

    def list_for_user(self, user_id: int) -> list[Trail]:
        query = (
            select(Trail)
            .join(Favorite, Favorite.trail_id == Trail.id)
            .where(Favorite.user_id == user_id)
            .options(
                defer(Trail.image),
                joinedload(Trail.author).load_only(
                    User.id,
                    User.first_name,
                    User.last_name,
                ),
            )
            .order_by(
                Favorite.created_at.desc(),
                Favorite.id.desc(),
            )
        )

        return list(self.session.scalars(query).all())

    def add(self, favorite: Favorite) -> None:
        self.session.add(favorite)

    def delete(self, favorite: Favorite) -> None:
        self.session.delete(favorite)