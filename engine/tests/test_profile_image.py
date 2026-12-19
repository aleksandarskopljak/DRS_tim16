from io import BytesIO

import pytest

from PIL import Image, PngImagePlugin
from sqlalchemy import update

from app.extensions import db
from app.models import User, UserRole
from app.schemas.image_schema import MAX_IMAGE_SIZE


def make_image(
    image_format="PNG",
    size=(20, 20),
    color="red"
):
    output = BytesIO()

    image = Image.new("RGB", size, color)
    image.save(output, format=image_format)

    return output.getvalue()


@pytest.fixture
def image_headers(client, account):
    credentials, _ = account

    response = client.post(
        "/api/auth/login",
        json=credentials
    )

    assert response.status_code == 200

    return {
        "Authorization": (
            f"Bearer {response.json['access_token']}"
        )
    }


def upload(
    client,
    headers,
    data,
    filename="avatar.png",
    content_type="image/png"
):
    return client.post(
        "/api/users/me/profile-image",
        headers=headers,
        data={
            "image": (
                BytesIO(data),
                filename,
                content_type
            )
        },
        content_type="multipart/form-data"
    )


@pytest.mark.parametrize(
    "image_format,content_type,filename",
    [
        ("PNG", "image/png", "avatar.png"),
        ("JPEG", "image/jpeg", "avatar.jpg"),
    ]
)
def test_upload_and_download(
    client,
    account,
    image_headers,
    image_format,
    content_type,
    filename
):
    _, user = account

    response = upload(
        client,
        image_headers,
        make_image(image_format),
        filename,
        content_type
    )

    assert response.status_code == 200

    assert response.json["user"]["profile_image"] == (
        f"/api/users/{user['id']}/profile-image"
    )

    download = client.get(
        f"/api/users/{user['id']}/profile-image",
        headers=image_headers
    )

    assert download.status_code == 200
    assert download.mimetype == content_type

    with Image.open(BytesIO(download.data)) as image:
        assert image.format == image_format
        assert image.size == (20, 20)


def test_replace_profile_image(
    client,
    account,
    image_headers
):
    _, user = account

    first = upload(
        client,
        image_headers,
        make_image(color="red")
    )

    assert first.status_code == 200

    second = upload(
        client,
        image_headers,
        make_image(color="blue")
    )

    assert second.status_code == 200

    response = client.get(
        f"/api/users/{user['id']}/profile-image",
        headers=image_headers
    )

    assert response.status_code == 200

    with Image.open(BytesIO(response.data)) as image:
        assert image.convert("RGB").getpixel((0, 0)) == (
            0, 0, 255
        )


def test_missing_profile_image(
    client,
    account,
    image_headers
):
    _, user = account

    response = client.get(
        f"/api/users/{user['id']}/profile-image",
        headers=image_headers
    )

    assert response.status_code == 404

    assert response.json["error"]["code"] == (
        "PROFILE_IMAGE_NOT_FOUND"
    )


def test_upload_requires_image(client, image_headers):
    response = client.post(
        "/api/users/me/profile-image",
        headers=image_headers,
        data={},
        content_type="multipart/form-data"
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"Not an image",
        make_image("GIF"),
        b"\x89PNG\r\n\x1a\n",
    ]
)
def test_reject_invalid_images(
    client,
    image_headers,
    data
):
    response = upload(
        client,
        image_headers,
        data
    )

    assert response.status_code == 400

    assert response.json["error"]["code"] == (
        "VALIDATION_ERROR"
    )


def test_reject_too_large_file(client, image_headers):
    response = upload(
        client,
        image_headers,
        b"x" * (MAX_IMAGE_SIZE + 1)
    )

    assert response.status_code == 400


def test_reject_too_large_request(client, image_headers):
    response = upload(
        client,
        image_headers,
        b"x" * (MAX_IMAGE_SIZE + 65537)
    )

    assert response.status_code == 413


def test_reject_large_dimensions(client, image_headers):
    response = upload(
        client,
        image_headers,
        make_image(size=(4097, 1))
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/api/users/me/profile-image"),
        ("GET", "/api/users/1/profile-image"),
    ]
)
def test_requires_authentication(client, method, path):
    response = client.open(
        path,
        method=method
    )

    assert response.status_code == 401


def test_admin_cannot_upload(
    app,
    client,
    account,
    image_headers
):
    _, user = account

    with app.app_context(), db.engine.begin() as connection:
        connection.execute(
            update(User)
            .where(User.id == user["id"])
            .values(role=UserRole.ADMIN)
        )

    response = upload(
        client,
        image_headers,
        make_image()
    )

    assert response.status_code == 403


def test_author_can_upload(
    app,
    client,
    account,
    image_headers
):
    _, user = account

    with app.app_context(), db.engine.begin() as connection:
        connection.execute(
            update(User)
            .where(User.id == user["id"])
            .values(role=UserRole.AUTHOR)
        )

    response = upload(
        client,
        image_headers,
        make_image()
    )

    assert response.status_code == 200
    assert response.json["user"]["role"] == "AUTHOR"


def test_detect_real_image_format(
    client,
    account,
    image_headers
):
    _, user = account

    response = upload(
        client,
        image_headers,
        make_image("PNG"),
        filename="avatar.jpg",
        content_type="image/jpeg"
    )

    assert response.status_code == 200

    download = client.get(
        f"/api/users/{user['id']}/profile-image",
        headers=image_headers
    )

    assert download.mimetype == "image/png"


def test_remove_image_metadata(
    client,
    account,
    image_headers
):
    _, user = account

    output = BytesIO()

    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("secret", "private metadata")

    image = Image.new("RGB", (20, 20))
    image.save(
        output,
        format="PNG",
        pnginfo=metadata
    )

    response = upload(
        client,
        image_headers,
        output.getvalue()
    )

    assert response.status_code == 200

    download = client.get(
        f"/api/users/{user['id']}/profile-image",
        headers=image_headers
    )

    assert download.status_code == 200

    with Image.open(BytesIO(download.data)) as saved_image:
        assert "secret" not in saved_image.info