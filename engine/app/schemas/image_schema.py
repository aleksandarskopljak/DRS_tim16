from io import BytesIO

from PIL import Image, ImageOps

from app.schemas.auth_schema import ValidationError


MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4096

ALLOWED_FORMATS = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
}


def validate_profile_image(file) -> tuple[bytes, str]:
    return validate_image(file, "Profilna slika je obavezna.")


def validate_trail_image(file) -> tuple[bytes, str]:
    return validate_image(file, "Slika staze je obavezna.")


def validate_image(file, required_message: str) -> tuple[bytes, str]:
    if file is None:
        raise ValidationError({
            "image": required_message
        })

    raw = file.stream.read(MAX_IMAGE_SIZE + 1)

    if not raw:
        raise ValidationError({
            "image": "Fajl je prazan."
        })

    if len(raw) > MAX_IMAGE_SIZE:
        raise ValidationError({
            "image": "Maksimalna veličina slike je 5 MB."
        })

    try:
        with Image.open(
            BytesIO(raw),
            formats=list(ALLOWED_FORMATS)
        ) as image:

            image_format = image.format
            width, height = image.size

            if (
                width > MAX_IMAGE_DIMENSION
                or height > MAX_IMAGE_DIMENSION
            ):
                raise ValidationError({
                    "image": "Maksimalne dimenzije su 4096 x 4096."
                })

            if getattr(image, "n_frames", 1) != 1:
                raise ValidationError({
                    "image": "Animirane slike nisu dozvoljene."
                })

            image.verify()

        with Image.open(BytesIO(raw)) as image:
            image.load()

            corrected = ImageOps.exif_transpose(image)

            mode = "RGB" if image_format == "JPEG" else "RGBA"

            clean = Image.new(mode, corrected.size)
            clean.paste(corrected.convert(mode))

            output = BytesIO()

            if image_format == "JPEG":
                clean.save(output, format="JPEG", quality=85)
            else:
                clean.save(output, format="PNG")

            image_data = output.getvalue()

    except ValidationError:
        raise

    except (
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError
    ):
        raise ValidationError({
            "image": "Dozvoljene su samo ispravne JPEG i PNG slike."
        }) from None

    if len(image_data) > MAX_IMAGE_SIZE:
        raise ValidationError({
            "image": "Obrađena slika prelazi maksimalnu veličinu."
        })

    return image_data, ALLOWED_FORMATS[image_format]