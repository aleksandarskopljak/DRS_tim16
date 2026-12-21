from app.extensions import db


class Rating(db.Model):
    __tablename__ = "ratings"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    trail_id = db.Column(
        db.Integer,
        db.ForeignKey("trails.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    rating = db.Column(db.Integer, nullable=False)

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

    user = db.relationship("User", foreign_keys=[user_id])
    trail = db.relationship("Trail", foreign_keys=[trail_id])

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "trail_id",
            name="uq_ratings_user_trail",
        ),
        db.CheckConstraint(
            "rating BETWEEN 1 AND 5",
            name="ck_ratings_value",
        ),
    )

    def __repr__(self):
        return f"<Rating id={self.id}>"