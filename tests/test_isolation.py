"""다른 커플의 일기에 접근할 수 없고, 존재 여부도 알 수 없어야 한다."""

from uuid import uuid4

import pytest

from tests.conftest import upload, write
from tests.helpers import code


def requests_for(entry_id):
    base = f"/api/entries/{entry_id}"
    return [
        ("GET", base, {}),
        ("PATCH", base, {"json": {"version": 1, "content": "덮어쓰기"}}),
        ("DELETE", base, {}),
        ("PUT", f"{base}/heart", {}),
        ("DELETE", f"{base}/heart", {}),
        ("GET", f"{base}/photo", {}),
        ("PUT", f"{base}/photo", {"files": {"file": ("a.jpg", b"x", "image/jpeg")}}),
        ("DELETE", f"{base}/photo", {}),
        ("GET", f"/api/archive/{entry_id}/photo", {}),
        ("DELETE", f"/api/archive/{entry_id}", {}),
    ]


def test_other_couple_sees_the_same_as_missing(alice, carol):
    entry = write(alice, title="비밀", content="앨리스의 비밀")
    entry = upload(alice, entry["id"]).json()
    pairs = zip(requests_for(entry["id"]), requests_for(uuid4()), strict=True)
    for (method, path, kwargs), (_, missing_path, _) in pairs:
        real = carol.request(method, path, **kwargs)
        missing = carol.request(method, missing_path, **kwargs)
        assert real.status_code == missing.status_code == 404, (method, path)
        assert code(real) == "ENTRY_NOT_FOUND"
        assert real.json() == missing.json()
    assert alice.get(f"/api/entries/{entry['id']}").json() == entry


def test_lists_and_search_exclude_other_couples(alice, carol):
    write(alice, title="비밀", content="비밀")
    assert carol.get("/api/entries?month=2026-12").json()["items"] == []
    assert carol.get("/api/entries/recent").json()["items"] == []
    result = carol.get("/api/entries/search", params={"q": "비밀"}).json()
    assert (result["items"], result["total"]) == ([], 0)
    assert carol.get("/api/archive").json()["total"] == 0
    assert carol.get("/api/backup").json() == {"items": [], "next_after": None}


ENDPOINTS = [
    ("GET", "/api/entries?month=2026-12"),
    ("GET", "/api/entries/recent"),
    ("GET", "/api/backup"),
    ("GET", "/api/entries/search?q=a"),
    ("POST", "/api/entries"),
    *[(method, path) for method, path, _ in requests_for(uuid4())],
]


def _send(client, method, path):
    if path.endswith("/photo") and method == "PUT":
        return client.put(path, files={"file": ("a.jpg", b"x", "image/jpeg")})
    body = {
        "request_id": str(uuid4()), "entry_date": "2026-12-25", "mood": "happy", "version": 1,
    }
    return client.request(method, path, json=body if method in ("POST", "PATCH") else None)


@pytest.mark.parametrize(("method", "path"), [*ENDPOINTS, ("GET", "/api/archive")])
def test_login_required(client, method, path):
    response = _send(client, method, path)
    assert (response.status_code, code(response)) == (401, "UNAUTHENTICATED")


def test_space_required(login_as):
    loner = login_as("loner")
    for method, path in ENDPOINTS:
        if "/archive" in path:
            continue
        response = _send(loner, method, path)
        assert (response.status_code, code(response)) == (403, "NO_COUPLE"), (method, path)
