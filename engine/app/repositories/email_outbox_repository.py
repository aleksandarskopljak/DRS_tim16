from sqlalchemy import select

from app.extensions import db
from app.models import EmailOutbox


class EmailOutboxRepository:

    def __init__(self, session=None):
        self.session = db.session if session is None else session

    def add(self, email: EmailOutbox) -> None:
        self.session.add(email)

    def get_next_ready(self) -> EmailOutbox | None:

        query = (
            select(EmailOutbox)
            .where(
                EmailOutbox.sent_at.is_(None),
                EmailOutbox.failed_at.is_(None),
                EmailOutbox.next_attempt_at <= db.func.now(),
            )
            .order_by(
                EmailOutbox.next_attempt_at,
                EmailOutbox.id,
            )
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        return self.session.scalar(query)