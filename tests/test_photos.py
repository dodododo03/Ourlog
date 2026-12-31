import io
import os
import time

import pytest
from PIL import Image

from app import cli
from app.services import entry as entry_service
from app.services import photo as photo_service
from tests.conftest import PHOTO_DIR, image_bytes, stored_photos, upload, write
from tests.helpers import code


def opened(response) -> Image.Image:
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    image = Image.open(io.BytesIO(response.content))
    image.load()
    return image


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_upload_and_view_by_both(couple, fmt):
    alice, bob = couple
    entry = write(alice)
    # 확장자와 Content-Type이 틀려도 내용이 사진이면 받는다.
    response = upload(alice, entry["id"], image_bytes(fmt), "a.txt", "text/plain")
    assert response.status_code == 200
    body = response.json()
    assert (body["photo"]["width"], body["photo"]["height"]) == (80, 60)
    assert body["version"] == 1
    for client in (alice, bob):
        photo = client.get(body["photo"]["url"])
        assert opened(photo).size == (80, 60)
        assert photo.headers["cache-control"] == "private, no-cache"
        assert photo.headers["x-content-type-options"] == "nosniff"
    cached = bob.get(body["photo"]["url"], headers={"If-None-Match": photo.headers["etag"]})
    assert (cached.status_code, cached.content) == (304, b"")


def test_metadata_is_removed_and_rotation_applied(alice):
    exif = Image.Exif()
    exif[0x0112] = 6  # 시계 방향 90도 회전
    exif[0x010F] = "SecretCamera"
    exif.get_ifd(0x8825)[1] = "N"
    exif.get_ifd(0x8825)[2] = (37.0, 33.0, 59.0)
    data = image_bytes(exif=exif, comment=b"SecretComment")
    assert Image.open(io.BytesIO(data)).getexif().get_ifd(0x8825)  # 원본에는 위치가 있다.
    entry = write(alice)
    photo = upload(alice, entry["id"], data).json()["photo"]
    assert (photo["width"], photo["height"]) == (60, 80)
    response = alice.get(photo["url"])
    image = opened(response)
    assert not image.getexif()
    assert not {"exif", "xmp", "icc_profile", "comment"} & set(image.info)
    assert b"Secret" not in response.content


def test_large_photo_is_resized(alice):
    data = image_bytes(size=(6000, 3000))
    photo = upload(alice, write(alice)["id"], data).json()["photo"]
    assert (photo["width"], photo["height"]) == (2048, 1024)
    assert opened(alice.get(photo["url"])).size == (2048, 1024)


@pytest.mark.parametrize("mode", ["L", "LA", "P", "RGBA", "1", "I;16"])
def test_unusual_color_modes(alice, mode):
    data = image_bytes("PNG", mode=mode, color=1)
    assert upload(alice, write(alice)["id"], data).status_code == 200


def test_cmyk_jpeg(alice):
    data = image_bytes(mode="CMYK", color=(0, 0, 0, 0))
    photo = upload(alice, write(alice)["id"], data).json()["photo"]
    assert opened(alice.get(photo["url"])).convert("RGB").getpixel((5, 5)) == (255, 255, 255)


def test_transparency_is_kept(alice):
    data = image_bytes("PNG", mode="RGBA", color=(255, 0, 0, 0))
    photo = upload(alice, write(alice)["id"], data).json()["photo"]
    assert opened(alice.get(photo["url"])).getpixel((0, 0))[3] == 0


@pytest.mark.parametrize(
    "data",
    [
        b"<script>alert(1)</script>",
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
        image_bytes("GIF"),
        image_bytes("BMP"),
        image_bytes("TIFF"),
        image_bytes(size=(500, 500))[:900],  # 중간에 잘린 파일
        image_bytes("PNG")[:40],
        image_bytes("PNG", size=(9000, 9000), mode="1", color=1),  # 픽셀 수가 지나치게 많음
    ],
    ids=["html", "svg", "gif", "bmp", "tiff", "cut-jpeg", "cut-png", "too-many-pixels"],
)
def test_rejects_non_photos(alice, data):
    entry = write(alice)
    response = upload(alice, entry["id"], data)
    assert (response.status_code, code(response)) == (415, "PHOTO_INVALID")
    assert alice.get(f"/api/entries/{entry['id']}").json()["photo"] is None
    assert stored_photos() == []


def test_size_limit(alice):
    entry_id = write(alice)["id"]
    limit = photo_service.MAX_BYTES
    photo = image_bytes()
    # JPEG 뒤에 붙은 값은 무시되므로 크기만 정확히 맞출 수 있다.
    assert upload(alice, entry_id, photo.ljust(limit, b"\0")).status_code == 200
    for size in (limit + 1, limit + 1024 * 1024):
        response = upload(alice, entry_id, photo.ljust(size, b"\0"))
        assert (response.status_code, code(response)) == (413, "PHOTO_TOO_LARGE")


def test_missing_file_field(alice):
    entry_id = write(alice)["id"]
    response = alice.put(f"/api/entries/{entry_id}/photo", files={"other": ("a.jpg", b"x")})
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")


def test_replace_and_delete_remove_files(alice):
    entry = write(alice)
    first = upload(alice, entry["id"]).json()["photo"]
    [old] = stored_photos()
    second = upload(alice, entry["id"], image_bytes("PNG", size=(10, 10))).json()["photo"]
    [new] = stored_photos()
    assert old != new and first["url"] != second["url"]
    assert alice.delete(f"/api/entries/{entry['id']}/photo").json()["photo"] is None
    assert stored_photos() == []
    assert code(alice.get(second["url"])) == "PHOTO_NOT_FOUND"

    upload(alice, entry["id"])
    alice.delete(f"/api/entries/{entry['id']}")
    assert stored_photos() == []


def test_partner_cannot_change_photo(couple):
    alice, bob = couple
    entry = write(alice)
    upload(alice, entry["id"])
    before = stored_photos()
    response = upload(bob, entry["id"])
    assert (response.status_code, code(response)) == (403, "NOT_AUTHOR")
    assert stored_photos() == before


def test_photo_file_is_removed_when_saving_fails(alice, monkeypatch):
    entry = write(alice)
    upload(alice, entry["id"])
    before = stored_photos()

    def fail(*args):
        raise entry_service.not_found()

    monkeypatch.setattr(entry_service, "_replace_photo", fail)
    assert upload(alice, entry["id"]).status_code == 404
    assert stored_photos() == before


def test_lost_file_is_404(alice):
    photo = upload(alice, write(alice)["id"]).json()["photo"]
    (PHOTO_DIR / stored_photos()[0]).unlink()
    assert code(alice.get(photo["url"])) == "PHOTO_NOT_FOUND"


def test_clean_photos_command(alice, capsys):
    upload(alice, write(alice)["id"])
    [used] = stored_photos()
    for name in ("orphan.webp", "new.webp", "keep.txt"):
        (PHOTO_DIR / name).write_bytes(b"x")
    old = time.time() - 7200
    for name in (used, "orphan.webp", "keep.txt"):
        os.utime(PHOTO_DIR / name, (old, old))
    assert cli.main(["clean-photos"]) == 0
    assert "orphan.webp" in stored_photos()
    assert cli.main(["clean-photos", "--delete"]) == 0
    assert stored_photos() == sorted([used, "new.webp", "keep.txt"])
