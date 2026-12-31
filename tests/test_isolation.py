"""사용자 A가 B의 일기에 접근할 수 없고, 존재 여부도 알 수 없어야 한다."""

import pytest

from tests.test_auth import code

URL = "/api/entries/2026-12-25"
OTHER_URL = "/api/entries/2026-12-26"


@pytest.fixture
def bobs_entry(bob):
    return bob.put(URL, json={"mood": "awful", "content": "밥의 비밀"}).json()


def test_read_and_delete_look_like_missing_entry(alice, bob, bobs_entry):
    for method in ("GET", "DELETE"):
        existing, missing = alice.request(method, URL), alice.request(method, OTHER_URL)
        assert existing.status_code == missing.status_code == 404
        assert existing.json() == missing.json()
    assert bob.get(URL).json() == bobs_entry


def test_update_looks_like_missing_entry(alice, bob, bobs_entry):
    body = {"mood": "good", "content": "덮어쓰기", "version": 1}
    existing, missing = alice.put(URL, json=body), alice.put(OTHER_URL, json=body)
    assert existing.status_code == missing.status_code == 409
    assert existing.json() == missing.json()
    assert existing.json()["current"] is None
    assert bob.get(URL).json() == bobs_entry


def test_each_user_has_own_entry_for_same_date(alice, bob, bobs_entry):
    assert alice.put(URL, json={"mood": "good", "content": "앨리스"}).status_code == 201
    conflict = alice.put(URL, json={"mood": "good"})
    assert conflict.json()["current"]["content"] == "앨리스"
    alice.put(URL, json={"mood": "bad", "version": 1})
    assert alice.delete(URL).status_code == 204
    assert bob.get(URL).json() == bobs_entry


def test_list_and_search_exclude_others(alice, bobs_entry):
    assert alice.get("/api/entries?month=2026-12").json()["items"] == []
    result = alice.get("/api/entries/search", params={"q": "비밀"}).json()
    assert (result["items"], result["total"]) == ([], 0)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/entries?month=2026-12"),
        ("GET", "/api/entries/search?q=a"),
        ("GET", URL),
        ("PUT", URL),
        ("DELETE", URL),
    ],
)
def test_login_required(client, method, path):
    response = client.request(method, path, json={"mood": "good"} if method == "PUT" else None)
    assert (response.status_code, code(response)) == (401, "UNAUTHENTICATED")
