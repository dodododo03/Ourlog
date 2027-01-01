"""Vercel Blob 대신 가짜 저장소로 확인한다. 함수 모양은 실제 SDK와 같은지 검사한다."""

import inspect
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from vercel.blob import sync as sdk

from app import cli, storage
from tests.conftest import stored_photos, upload, write
from tests.helpers import code
from tests.test_isolation import requests_for


class FakeBlob:
    BlobNotFoundError = sdk.BlobNotFoundError

    def __init__(self):
        self.files, self.calls, self.down = {}, [], False

    def _check(self, name, *args, **kwargs):
        inspect.signature(getattr(sdk, name)).bind(*args, **kwargs)
        self.calls.append((name, args, kwargs))
        if self.down:
            raise sdk.BlobServiceNotAvailable("https://secret.private.blob.vercel-storage.com/x")

    def put_blob(self, path, data, **kwargs):
        self._check("put_blob", path, data, **kwargs)
        self.files[path] = (data, datetime.now(UTC))
        return SimpleNamespace(pathname=path, url="https://secret.private.blob.vercel-storage.com/x")

    def get_blob(self, path, **kwargs):
        self._check("get_blob", path, **kwargs)
        if path not in self.files:
            raise sdk.BlobNotFoundError()
        return SimpleNamespace(body=self.files[path][0])

    def delete_blob(self, path):
        self._check("delete_blob", path)
        self.files.pop(path, None)

    def query_blobs(self, **kwargs):
        self._check("query_blobs", **kwargs)
        return [SimpleNamespace(pathname=p, uploaded_at=at) for p, (_, at) in self.files.items()]


@pytest.fixture
def blob(monkeypatch):
    fake, store = FakeBlob(), storage.BlobStorage()
    store._blob = fake
    monkeypatch.setattr(storage, "get_storage", lambda: store)
    monkeypatch.setattr(cli, "get_storage", lambda: store)
    return fake


def test_private_blob_is_served_through_the_app(couple, blob):
    alice, bob = couple
    response = upload(alice, write(alice)["id"])
    assert "vercel-storage" not in response.text
    url = response.json()["photo"]["url"]
    assert url.startswith("/api/entries/")
    photo = bob.get(url)
    assert photo.headers["content-type"] == "image/webp"
    assert "vercel-storage" not in str(photo.headers)
    assert photo.headers["cache-control"] == "private, no-cache"
    assert {k["access"] for name, _, k in blob.calls if name != "delete_blob"} == {"private"}
    assert stored_photos() == []  # 서버 폴더에는 아무것도 남지 않는다.


def test_other_couple_never_reaches_the_store(alice, carol, client, blob):
    entry = upload(alice, write(alice)["id"]).json()
    blob.calls.clear()
    for method, path, kwargs in requests_for(entry["id"]):
        assert code(carol.request(method, path, **kwargs)) == "ENTRY_NOT_FOUND"
        assert client.request(method, path, **kwargs).status_code == 401
    assert blob.calls == [] and len(blob.files) == 1


def test_replace_and_delete(alice, blob):
    entry_id = write(alice)["id"]
    upload(alice, entry_id)
    [old] = blob.files
    upload(alice, entry_id)
    [new] = blob.files
    assert old != new and new.startswith("photos/")
    alice.delete(f"/api/entries/{entry_id}")
    assert blob.files == {}


def test_store_outage(alice, blob, caplog):
    entry_id = write(alice)["id"]
    url = upload(alice, entry_id).json()["photo"]["url"]
    blob.down = True
    for response in (alice.get(url), upload(alice, entry_id)):
        assert (response.status_code, code(response)) == (503, "PHOTO_UNAVAILABLE")
        assert "secret" not in response.text
    assert "secret" not in caplog.text
    # 사진을 못 지워도 일기는 지워진다. 남은 파일은 clean-photos로 지운다.
    assert alice.delete(f"/api/entries/{entry_id}").status_code == 204


def test_missing_blob_is_404(alice, blob):
    url = upload(alice, write(alice)["id"]).json()["photo"]["url"]
    blob.files.clear()
    assert code(alice.get(url)) == "PHOTO_NOT_FOUND"


def test_clean_photos_on_blob(alice, blob):
    upload(alice, write(alice)["id"])
    [used] = blob.files
    old = datetime.now(UTC) - timedelta(hours=2)
    blob.files = {used: (b"", old), "photos/orphan.webp": (b"", old), "photos/new.webp": (b"", datetime.now(UTC))}
    assert cli.main(["clean-photos", "--delete"]) == 0
    assert set(blob.files) == {used, "photos/new.webp"}
