from sqlalchemy import select

from app.extensions import db
from app.models import Favorite, Trail, User, UserRole
from app.repositories.favorite_repository import FavoriteRepository
from app.repositories.trail_repository import TrailRepository
from app.schemas.trail_schema import serialize_trail_summary


class FavoriteTrailNotFound(Exception):
    pass


class FavoriteNotAllowed(Exception):
    pass


class FavoriteService:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

        self.favorites = FavoriteRepository(self.session)
        self.trails = TrailRepository(self.session)

    @staticmethod
    def _validate_trail_id(trail_id: int) -> None:
        if not 1 <= trail_id <= 2_147_483_647:
            raise FavoriteTrailNotFound()

    def _get_user(
        self,
        user_id: int,
        for_update: bool = False,
    ) -> User:
        query = select(User).where(User.id == user_id)

        if for_update:
            query = (
                query.with_for_update()
                .execution_options(populate_existing=True)
            )

        user = self.session.scalar(query)

        if user is None or user.role not in (
            UserRole.HIKER,
            UserRole.AUTHOR,
        ):
            raise FavoriteNotAllowed()

        return user

    def _get_trail(
        self,
        trail_id: int,
        for_update: bool = False,
    ) -> Trail:
        self._validate_trail_id(trail_id)

        if for_update:
            trail = self.trails.get_by_id_for_update(trail_id)
        else:
            trail = self.trails.get_by_id(trail_id)

        if trail is None:
            raise FavoriteTrailNotFound()

        return trail

    @staticmethod
    def _ensure_can_modify(
        user: User,
        trail: Trail,
    ) -> None:
        if trail.author_id == user.id:
            raise FavoriteNotAllowed()

    @staticmethod
    def _serialize_status(
        trail_id: int,
        is_favorite: bool,
    ) -> dict:
        return {
            "trail_id": trail_id,
            "is_favorite": is_favorite,
        }

    def get_status(
        self,
        user_id: int,
        trail_id: int,
    ) -> dict:
        self._get_user(user_id)
        self._get_trail(trail_id)

        favorite = self.favorites.get_for_user(
            user_id,
            trail_id,
        )

        return self._serialize_status(
            trail_id,
            favorite is not None,
        )

    def list_favorites(self, user_id: int) -> dict:
        self._get_user(user_id)

        trails = self.favorites.list_for_user(user_id)

        return {
            "trails": [
                serialize_trail_summary(trail)
                for trail in trails
            ],
        }

    def add_favorite(
        self,
        user_id: int,
        trail_id: int,
    ) -> tuple[dict, bool]:
        try:
            user = self._get_user(
                user_id,
                for_update=True,
            )

            trail = self._get_trail(
                trail_id,
                for_update=True,
            )

            self._ensure_can_modify(user, trail)

            favorite = self.favorites.get_for_user(
                user_id,
                trail_id,
            )

            created = favorite is None

            if created:
                favorite = Favorite(
                    user_id=user_id,
                    trail_id=trail_id,
                )

                self.favorites.add(favorite)

            self.session.commit()

            return (
                self._serialize_status(trail_id, True),
                created,
            )

        except Exception:
            self.session.rollback()
            raise

    def remove_favorite(
        self,
        user_id: int,
        trail_id: int,
    ) -> None:
        try:
            user = self._get_user(
                user_id,
                for_update=True,
            )

            trail = self._get_trail(
                trail_id,
                for_update=True,
            )

            self._ensure_can_modify(user, trail)

            favorite = self.favorites.get_for_user(
                user_id,
                trail_id,
            )

            if favorite is not None:
                self.favorites.delete(favorite)

            self.session.commit()

        except Exception:
            self.session.rollback()
            raise