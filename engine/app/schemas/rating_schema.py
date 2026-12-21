from app.schemas.auth_schema import ValidationError


def validate_rating(data) -> int:
    if not isinstance(data, dict):
        raise ValidationError({
            "body": "Očekuje se JSON objekat."
        })

    if data.keys() - {"rating"}:
        raise ValidationError({
            "body": "Zahtjev sadrži nedozvoljena polja."
        })

    rating = data.get("rating")

    if isinstance(rating, bool) or not isinstance(rating, int):
        raise ValidationError({
            "rating": "Ocjena mora biti cijeli broj."
        })

    if not 1 <= rating <= 5:
        raise ValidationError({
            "rating": "Ocjena mora biti između 1 i 5."
        })

    return rating