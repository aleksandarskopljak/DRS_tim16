from psycopg2.errorcodes import UNIQUE_VIOLATION
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth_schema import serialize_user_profile
from app.services.auth_service import EmailAlreadyExists


def get_user_profile(user: User) -> dict:
    return serialize_user_profile(user)


def update_user_profile(user: User, data: dict) -> dict:
    repository = UserRepository()

    try:
        if "email" in data and data["email"] != user.email:
            if repository.email_exists(data["email"]):
                raise EmailAlreadyExists

        editable_fields = (
            "first_name",
            "last_name",
            "email",
            "date_of_birth",
            "gender",
            "country",
            "street",
            "street_number",
        )

        for field in editable_fields:
            if field in data:
                setattr(user, field, data[field])

        db.session.flush()

        db.session.refresh(
            user,
            attribute_names=["updated_at"]
        )

        result = serialize_user_profile(user)

        db.session.commit()

        return result

    except IntegrityError as exc:
        db.session.rollback()

        diag = getattr(exc.orig, "diag", None)

        if (
            getattr(exc.orig, "pgcode", None) == UNIQUE_VIOLATION
            and getattr(diag, "table_name", None) == "users"
            and getattr(diag, "constraint_name", None)
            == "users_email_key"
        ):
            raise EmailAlreadyExists from None

        raise

    except Exception:
        db.session.rollback()
        raise

def save_profile_image(
    user: User,
    image_data: bytes,
    content_type: str
) -> dict:

    try:
        user.profile_image = image_data
        user.profile_image_content_type = content_type

        db.session.flush()

        db.session.refresh(
            user,
            attribute_names=["updated_at"]
        )

        result = serialize_user_profile(user)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise


def get_profile_image(user_id: int) -> tuple[bytes, str] | None:
    repository = UserRepository()

    user = repository.get_by_id(user_id)

    if user is None:
        return None

    if not user.profile_image:
        return None

    if user.profile_image_content_type not in (
        "image/jpeg",
        "image/png"
    ):
        return None

    return (
        bytes(user.profile_image),
        user.profile_image_content_type
    )