from sqlalchemy import select

from app.extensions import db
from app.models import User


class UserRepository:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

    def get_by_id(self, user_id: int) -> User | None:
        return self.session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(User.email == email.strip().lower()))

    def email_exists(self, email: str) -> bool:
        query = select(User.id).where(User.email == email.strip().lower())
        return self.session.scalar(select(query.exists()))

    def add(self, user: User) -> None:
        self.session.add(user)
