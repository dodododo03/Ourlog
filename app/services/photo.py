"""사진 검사와 재인코딩. DB에는 파일 이름만 저장하고, 파일은 app.storage가 맡는다."""

import io
import threading
from contextlib import suppress
from typing import BinaryIO, NamedTuple
from uuid import uuid4

from PIL import Image, ImageCms, ImageOps

from app import storage
from app.errors import AppError

MAX_BYTES = 4 * 1024 * 1024  # 화면이 약 300KB로 줄여 보낸다. Vercel 한도는 4.5MB다.
MAX_PIXELS = 64_000_000  # 파일은 작아도 풀면 메모리를 크게 쓰는 이미지를 막는다.
MAX_EDGE = 1600
# 큰 사진 여러 장을 동시에 풀면 메모리가 부족해질 수 있어 두 장씩만 처리한다.
_slots = threading.BoundedSemaphore(2)


class StoredPhoto(NamedTuple):
    name: str
    width: int
    height: int


def too_large() -> AppError:
    return AppError(413, "PHOTO_TOO_LARGE", "사진은 4MB까지 올릴 수 있습니다.")


def _invalid() -> AppError:
    return AppError(
        415, "PHOTO_INVALID", "JPG, PNG, WebP 사진만 올릴 수 있습니다."
    )


def _to_srgb(image: Image.Image) -> Image.Image:
    """색상 프로필을 지워도 색이 달라 보이지 않게 sRGB로 바꾼다."""
    profile = image.info.get("icc_profile")
    if profile:
        with suppress(ImageCms.PyCMSError, OSError, ValueError):
            image = ImageCms.profileToProfile(
                image, ImageCms.ImageCmsProfile(io.BytesIO(profile)), ImageCms.createProfile("sRGB")
            )
    return image


def _reencode(file: BinaryIO) -> tuple[bytes, int, int]:
    # 확장자나 Content-Type이 아니라 실제 내용으로 형식을 판단한다.
    with Image.open(file, formats=("JPEG", "PNG", "WEBP")) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("too many pixels")
        source.draft("RGB", (MAX_EDGE, MAX_EDGE))  # 큰 JPEG는 처음부터 작게 푼다.
        image = _to_srgb(ImageOps.exif_transpose(source))
        image = image.convert("RGBA" if image.has_transparency_data else "RGB")
        image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
        # 픽셀만 새 이미지로 옮겨 EXIF, 위치 정보, 설명 같은 부가 정보를 모두 버린다.
        clean = Image.new(image.mode, image.size)
        clean.paste(image)
        output = io.BytesIO()
        clean.save(output, "WEBP", quality=82, method=4)
        return output.getvalue(), clean.width, clean.height


def store(file: BinaryIO, size: int | None) -> StoredPhoto:
    if size is None or size > MAX_BYTES:
        raise too_large()
    with _slots:
        try:
            data, width, height = _reencode(file)
        except Exception:
            # 깨진 이미지에서 Pillow가 내는 예외는 종류가 정해져 있지 않다.
            raise _invalid() from None
    name = f"{uuid4().hex}.webp"
    storage.get_storage().put(name, data)
    return StoredPhoto(name, width, height)


def load(name: str) -> bytes | None:
    return storage.get_storage().get(name)


def remove(name: str | None) -> None:
    """파일을 못 지워도 요청은 성공시킨다. 남은 파일은 clean-photos 명령으로 지운다."""
    if name:
        with suppress(OSError, AppError):
            storage.get_storage().delete(name)
