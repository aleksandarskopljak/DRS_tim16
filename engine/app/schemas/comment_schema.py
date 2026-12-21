from datetime import UTC

from app.models import Comment
from app.schemas.auth_schema import ValidationError


def validate_comment(data) -> str:
    if not isinstance(data, dict):
        raise ValidationError({
            "body": "Očekuje se JSON objekat."
        })

    if data.keys() - {"content"}:
        raise ValidationError({
            "body": "Zahtjev sadrži nedozvoljena polja."
        })

    content = data.get("content")

    if not isinstance(content, str):
        raise ValidationError({
            "content": "Komentar mora biti tekst."
        })

    content = content.strip()

    if not content or "\x00" in content:
        raise ValidationError({
            "content": "Komentar ne smije biti prazan ili neispravan."
        })

    if len(content) > 2000:
        raise ValidationError({
            "content": "Komentar može imati najviše 2000 karaktera."
        })

    try:
        content.encode("utf-8")
    except UnicodeEncodeError:
        raise ValidationError({
            "content": "Komentar sadrži neispravne karaktere."
        }) from None

    return content


def serialize_comment(comment: Comment) -> dict:
    return {
        "id": comment.id,
        "user_id": comment.user_id,
        "trail_id": comment.trail_id,
        "content": comment.content,
        "author": {
            "id": comment.user.id,
            "first_name": comment.user.first_name,
            "last_name": comment.user.last_name,
        },
        "created_at": comment.created_at.astimezone(
            UTC
        ).isoformat().replace("+00:00", "Z"),
        "updated_at": comment.updated_at.astimezone(
            UTC
        ).isoformat().replace("+00:00", "Z"),
    }