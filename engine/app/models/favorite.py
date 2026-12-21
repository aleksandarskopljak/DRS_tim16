from app.extensions import db


class Favorite(db.Model):
    __tablename__ = "favorites"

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

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
    )

    user = db.relationship("User", foreign_keys=[user_id])
    trail = db.relationship("Trail", foreign_keys=[trail_id])

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "trail_id",
            name="uq_favorites_user_trail",
        ),
    )

    def __repr__(self):
        return f"<Favorite id={self.id}>"