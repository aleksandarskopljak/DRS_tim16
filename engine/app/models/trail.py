from app.extensions import db
from app.models.time_of_day import TimeOfDay
from app.models.trail_difficulty import TrailDifficulty
from app.models.trail_season import TrailSeason
from app.models.trail_type import TrailType


class Trail(db.Model):
    __tablename__ = "trails"

    id = db.Column(db.Integer, primary_key=True)

    # Deleting an author removes their trails (and, through trail_id
    # cascades, ratings, comments and favorites that reference them).
    author_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name = db.Column(db.String(150), nullable=False)
    mountain_range = db.Column(db.String(150), nullable=False)

    trail_type = db.Column(
        db.Enum(TrailType, name="trail_type"),
        nullable=False,
    )

    length_km = db.Column(db.Numeric(6, 2), nullable=False)
    elevation_gain_m = db.Column(db.Integer, nullable=False)
    highest_point_m = db.Column(db.Integer, nullable=False)
    highest_point_lat = db.Column(db.Numeric(9, 6), nullable=False)
    highest_point_lng = db.Column(db.Numeric(9, 6), nullable=False)

    recommended_season = db.Column(
        db.Enum(TrailSeason, name="trail_season"),
        nullable=False,
    )

    recommended_time_of_day = db.Column(
        db.Enum(TimeOfDay, name="time_of_day"),
        nullable=False,
    )

    estimated_duration_minutes = db.Column(db.Integer, nullable=False)

    difficulty = db.Column(
        db.Enum(TrailDifficulty, name="trail_difficulty"),
        nullable=False,
    )

    max_group_size = db.Column(db.Integer, nullable=False)
    equipment = db.Column(db.Text, nullable=False)
    route_description = db.Column(db.Text, nullable=False)

    is_marked = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    has_water_source = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    has_mountain_hut = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    kid_friendly = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    pet_friendly = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    image = db.Column(db.LargeBinary, nullable=True)
    image_content_type = db.Column(db.String(100), nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
        onupdate=db.func.now(),
    )

    # No backref on User: an ORM-side collection without passive_deletes
    # would try to NULL author_id when an admin deletes the user.
    author = db.relationship("User", foreign_keys=[author_id])

    __table_args__ = (
        db.CheckConstraint("length(trim(name)) > 0", name="ck_trails_name"),
        db.CheckConstraint("length(trim(mountain_range)) > 0", name="ck_trails_mountain_range"),
        db.CheckConstraint("length_km > 0", name="ck_trails_length"),
        db.CheckConstraint("elevation_gain_m >= 0", name="ck_trails_elevation_gain"),
        db.CheckConstraint(
            "highest_point_lat BETWEEN -90 AND 90"
            " AND highest_point_lng BETWEEN -180 AND 180",
            name="ck_trails_coordinates",
        ),
        db.CheckConstraint("estimated_duration_minutes > 0", name="ck_trails_duration"),
        db.CheckConstraint("max_group_size >= 1", name="ck_trails_group_size"),
        db.CheckConstraint(
            "(image IS NULL) = (image_content_type IS NULL)",
            name="ck_trails_image",
        ),
        db.Index("ix_trails_created_at", "created_at"),
    )

    def __repr__(self):
        return f"<Trail id={self.id}>"
