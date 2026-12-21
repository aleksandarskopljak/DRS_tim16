from sqlalchemy import case, func, select

from app.extensions import db
from app.models import Rating


class RatingRepository:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

    def get_for_user(
        self, user_id: int, trail_id: int
    ) -> Rating | None:
        query = select(Rating).where(
            Rating.user_id == user_id,
            Rating.trail_id == trail_id,
        )

        return self.session.scalar(query)

    def get_summary(
        self, trail_id: int, user_id: int
    ) -> dict:
        query = select(
            func.avg(Rating.rating).label("average_rating"),
            func.count(Rating.id).label("rating_count"),
            func.max(
                case(
                    (Rating.user_id == user_id, Rating.rating),
                    else_=None,
                )
            ).label("my_rating"),
        ).where(Rating.trail_id == trail_id)

        result = self.session.execute(query).one()

        return {
            "trail_id": trail_id,
            "average_rating": (
                round(float(result.average_rating), 2)
                if result.average_rating is not None
                else None
            ),
            "rating_count": result.rating_count,
            "my_rating": result.my_rating,
        }

    def add(self, rating: Rating) -> None:
        self.session.add(rating)