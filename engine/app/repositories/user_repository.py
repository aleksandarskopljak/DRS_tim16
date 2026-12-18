from sqlalchemy import select
from sqlalchemy.orm import load_only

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

    def list_all(self) -> list[User]:
        query = (
            select(User)
            .options(
                load_only(
                    User.id,
                    User.first_name,
                    User.last_name,
                    User.email,
                    User.role,
                    User.created_at
                )
            )
            .order_by(User.id)
        )

        return list(self.session.scalars(query).all())

    def get_by_id_for_update(
        self,
        user_id: int
    ) -> User | None:

        query = (
            select(User)
            .where(User.id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.session.scalar(query)

    def delete(self, user: User) -> None:
        self.session.delete(user)