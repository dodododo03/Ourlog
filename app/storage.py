"""사진 파일 저장소. 로컬 개발은 폴더, 운영은 Vercel Blob의 private 저장소를 쓴다.

이 파일은 권한을 확인하지 않는다. 부르는 쪽이 DB에서 권한을 확인해 얻은 이름만 넘긴다.
"""

import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.config import get_settings
from app.errors import AppError

logger = logging.getLogger("uvicorn.error")


class PhotoStorage(Protocol):
    label: str

    def put(self, name: str, data: bytes) -> None: ...
    def get(self, name: str) -> bytes | None: ...
    def delete(self, name: str) -> None: ...
    def names_before(self, cutoff: datetime) -> list[str]: ...


class LocalStorage:
    def __init__(self, folder: Path):
        self.folder = folder
        self.label = f"폴더 {folder}"

    def put(self, name: str, data: bytes) -> None:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        # 쓰다가 멈춰도 반쪽 파일이 진짜 이름으로 남지 않게 한다.
        temporary = path.with_suffix(".tmp")
        try:
            temporary.write_bytes(data)
            os.replace(temporary, path)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise

    def get(self, name: str) -> bytes | None:
        try:
            return (self.folder / name).read_bytes()
        except FileNotFoundError:
            return None

    def delete(self, name: str) -> None:
        (self.folder / name).unlink(missing_ok=True)

    def names_before(self, cutoff: datetime) -> list[str]:
        return [
            path.name
            for path in self.folder.glob("*")
            if path.suffix in {".webp", ".tmp"}
            and datetime.fromtimestamp(path.stat().st_mtime, UTC) < cutoff
        ]


@contextmanager
def _blob_errors(action: str) -> Iterator[None]:
    try:
        yield
    except Exception as error:
        # 메시지에 저장소 주소가 들어갈 수 있어 종류만 남긴다.
        logger.warning("사진 저장소 %s 실패: %s", action, type(error).__name__)
        raise AppError(
            503, "PHOTO_UNAVAILABLE", "사진 저장소에 연결하지 못했어요. 잠시 후 다시 시도해 주세요."
        ) from None


class BlobStorage:
    """인증 정보는 SDK가 환경 변수(BLOB_STORE_ID 또는 BLOB_READ_WRITE_TOKEN)에서 찾는다."""

    PREFIX = "photos/"
    label = "Vercel Blob"

    def __init__(self) -> None:
        # 로컬 폴더만 쓸 때는 불러오지 않는다.
        from vercel.blob import sync

        self._blob = sync

    def put(self, name: str, data: bytes) -> None:
        with _blob_errors("저장"):
            self._blob.put_blob(
                self.PREFIX + name, data, access="private", content_type="image/webp"
            )

    def get(self, name: str) -> bytes | None:
        with _blob_errors("읽기"):
            try:
                return self._blob.get_blob(self.PREFIX + name, access="private").body
            except self._blob.BlobNotFoundError:
                return None

    def delete(self, name: str) -> None:
        with _blob_errors("삭제"):
            self._blob.delete_blob(self.PREFIX + name)

    def names_before(self, cutoff: datetime) -> list[str]:
        with _blob_errors("목록"):
            return [
                item.pathname.removeprefix(self.PREFIX)
                for item in self._blob.query_blobs(prefix=self.PREFIX)
                if item.uploaded_at < cutoff
            ]


@lru_cache
def get_storage() -> PhotoStorage:
    settings = get_settings()
    return BlobStorage() if settings.photo_storage == "blob" else LocalStorage(settings.photo_dir)
