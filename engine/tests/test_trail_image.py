from io import BytesIO

import pytest
from PIL import Image

from app.models import UserRole
from app.schemas.image_schema import MAX_IMAGE_SIZE


def make_image(image_format="PNG", size=(20, 20), color="red", **options):
    output = BytesIO()
    Image.new("RGB", size, color).save(output, format=image_format, **options)
    return output.getvalue()


def animated_png():
    return make_image(save_all=True, append_images=[Image.new("RGB", (20, 20), "blue")])


@pytest.fixture
def author(member):
    return member(UserRole.AUTHOR)


@pytest.fixture
def trail(client, author, trail_data):
    response = client.post("/api/trails", headers=author[0], json=trail_data)
    assert response.status_code == 201
    return response.json["trail"]


def upload(client, headers, trail_id, data, filename="staza.png", content_type="image/png"):
    return client.post(
        f"/api/trails/{trail_id}/image",
        headers=headers,
        data={"image": (BytesIO(data), filename, content_type)},
        content_type="multipart/form-data"
    )


@pytest.mark.parametrize("image_format,content_type", [("PNG", "image/png"), ("JPEG", "image/jpeg")])
def test_upload_and_download(client, author, trail, member, image_format, content_type):
    headers, _ = author
    path = f"/api/trails/{trail['id']}/image"

    # The declared type is wrong on purpose for JPEG; the content decides.
    response = upload(client, headers, trail["id"], make_image(image_format))

    assert response.status_code == 200
    assert response.json["trail"]["image"] == path

    # Any signed-in user can see the picture, not only the author.
    hiker_headers, _ = member(UserRole.HIKER)
    download = client.get(path, headers=hiker_headers)
    assert download.status_code == 200
    assert download.mimetype == content_type
    assert download.headers["X-Content-Type-Options"] == "nosniff"
    assert download.cache_control.no_store
    with Image.open(BytesIO(download.data)) as image:
        assert image.format == image_format
        assert image.size == (20, 20)

    listed = client.get("/api/trails/me", headers=headers).json["trails"]
    assert [item["image"] for item in listed] == [path]


def test_replace_image(client, author, trail):
    headers, _ = author

    for color in ("red", "blue"):
        assert upload(client, headers, trail["id"], make_image(color=color)).status_code == 200

    download = client.get(f"/api/trails/{trail['id']}/image", headers=headers)
    with Image.open(BytesIO(download.data)) as image:
        assert image.convert("RGB").getpixel((0, 0)) == (0, 0, 255)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"Not an image",
        b"\x89PNG\r\n\x1a\n",
        make_image("GIF"),
        animated_png(),
        make_image(size=(4097, 1)),
        b"x" * (MAX_IMAGE_SIZE + 1),
    ],
    ids=["empty", "text", "truncated", "gif", "animated", "dimensions", "too-large"]
)
def test_reject_invalid_images(client, author, trail, data):
    headers, _ = author

    response = upload(client, headers, trail["id"], data)

    assert response.status_code == 400
    assert response.json["error"]["code"] == "VALIDATION_ERROR"
    assert set(response.json["error"]["fields"]) == {"image"}
    assert client.get(f"/api/trails/{trail['id']}", headers=headers).json["trail"]["image"] is None


def test_reject_too_large_request(client, author, trail):
    response = upload(client, author[0], trail["id"], b"x" * (MAX_IMAGE_SIZE + 65537))

    assert response.status_code == 413
    assert response.json["error"]["code"] == "TRAIL_IMAGE_TOO_LARGE"


@pytest.mark.parametrize("extra", [{}, {"other": "text"}, {"second": True}])
def test_requires_exactly_one_image(client, author, trail, extra):
    data = dict(extra)
    if data.pop("second", False):
        data["image"] = [(BytesIO(make_image()), "a.png"), (BytesIO(make_image()), "b.png")]
    elif data:
        data["image"] = (BytesIO(make_image()), "a.png")

    response = client.post(
        f"/api/trails/{trail['id']}/image", headers=author[0], data=data, content_type="multipart/form-data"
    )

    assert response.status_code == 400
    assert set(response.json["error"]["fields"]) == {"image"}


@pytest.mark.parametrize("role", [UserRole.HIKER, UserRole.AUTHOR, UserRole.ADMIN])
def test_only_owner_uploads(client, author, trail, member, role):
    headers, _ = member(role)

    response = upload(client, headers, trail["id"], make_image())

    assert response.status_code == 403
    assert response.json["error"]["code"] == "FORBIDDEN"
    assert client.get(f"/api/trails/{trail['id']}", headers=author[0]).json["trail"]["image"] is None


def test_missing_image_or_trail(client, author, trail):
    headers, _ = author

    for trail_id in (trail["id"], 2**31 - 1, 2**31):
        response = client.get(f"/api/trails/{trail_id}/image", headers=headers)
        assert response.status_code == 404
        assert response.json["error"]["code"] == "TRAIL_IMAGE_NOT_FOUND"

    for trail_id in (2**31 - 1, 2**31):
        response = upload(client, headers, trail_id, make_image())
        assert response.status_code == 404
        assert response.json["error"]["code"] == "TRAIL_NOT_FOUND"


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_requires_authentication(client, method):
    assert client.open("/api/trails/1/image", method=method).status_code == 401
