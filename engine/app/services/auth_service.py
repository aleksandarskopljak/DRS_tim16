from secrets import token_urlsafe

from flask_jwt_extended import create_access_token
from psycopg2.errorcodes import UNIQUE_VIOLATION
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.auth_schema import serialize_auth_user, validate_registration
from app.services.login_protection import check_lockout, finish_attempt
from app.services.token_revocation import revoke


class EmailAlreadyExists(Exception):
    pass


def register_user(data: dict) -> dict:
    """Persist validated registration data and return the public user fields."""
    return _create_user(data, UserRole.HIKER)


def create_admin(data: dict) -> None:
    """Create a new administrator from interactive CLI input."""
    _create_user(validate_registration(data), UserRole.ADMIN)


def _create_user(data: dict, role: UserRole) -> dict:
    repository = UserRepository()
    try:
        with db.session.begin():
            if repository.email_exists(data["email"]):
                raise EmailAlreadyExists

            user = User(
                first_name=data["first_name"],
                last_name=data["last_name"],
                email=data["email"],
                date_of_birth=data["date_of_birth"],
                gender=data["gender"],
                country=data["country"],
                street=data["street"],
                street_number=data["street_number"],
                role=role,
            )
            user.set_password(data["password"])
            repository.add(user)
            # Fetch database defaults before commit so serialization can still fail safely.
            db.session.flush()
            result = serialize_auth_user(user)
    except IntegrityError as exc:
        # A concurrent request may have committed since email_exists().
        diag = getattr(exc.orig, "diag", None)
        if (
            getattr(exc.orig, "pgcode", None) == UNIQUE_VIOLATION
            and getattr(diag, "table_name", None) == "users"
            and getattr(diag, "constraint_name", None) == "users_email_key"
        ):
            raise EmailAlreadyExists from None
        raise
    return result


class InvalidCredentials(Exception):
    pass


# Generate once per process, using the same scrypt settings as real accounts.
_fallback_user = User()
_fallback_user.set_password(token_urlsafe(32))


def login_user(data: dict) -> tuple[str, dict]:
    email = data["email"]
    check_lockout(email)
    user = UserRepository().get_by_email(email)
    password_matches = (user or _fallback_user).check_password(data["password"])
    successful = user is not None and password_matches
    finish_attempt(email, successful=successful)
    if not successful:
        raise InvalidCredentials

    token = create_access_token(identity=str(user.id))
    return token, serialize_auth_user(user)


def logout_user(claims: dict) -> bool:
    return revoke(claims)
