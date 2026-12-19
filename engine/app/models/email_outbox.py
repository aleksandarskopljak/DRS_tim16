from app.extensions import db


class EmailOutbox(db.Model):
    __tablename__ = "email_outbox"

    id = db.Column(
        db.Integer,
        primary_key=True,
    )

    role_request_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "role_requests.id",
            ondelete="CASCADE",
            name="fk_email_outbox_role_request_id",
        ),
        nullable=False,
    )

    recipient_email = db.Column(
        db.String(320),
        nullable=False,
    )

    subject = db.Column(
        db.String(255),
        nullable=False,
    )

    body = db.Column(
        db.Text,
        nullable=False,
    )

    attempts = db.Column(
        db.Integer,
        nullable=False,
        server_default=db.text("0"),
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
    )

    next_attempt_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now(),
    )

    sent_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    failed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    last_error = db.Column(
        db.Text,
        nullable=True,
    )

    __table_args__ = (
        db.UniqueConstraint(
            "role_request_id",
            name="uq_email_outbox_role_request",
        ),
        db.CheckConstraint(
            "attempts >= 0",
            name="ck_email_outbox_attempts",
        ),
        db.CheckConstraint(
            "sent_at IS NULL OR failed_at IS NULL",
            name="ck_email_outbox_delivery_status",
        ),
        db.Index(
            "ix_email_outbox_pending",
            "next_attempt_at",
            postgresql_where=db.text(
                "sent_at IS NULL AND failed_at IS NULL"
            ),
        ),
    )