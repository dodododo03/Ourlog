"""공간이 닫힌 뒤에는 각자 자기가 쓴 일기만 보고 지울 수 있다."""

import pytest

from tests.conftest import make_couple, stored_photos, upload, write
from tests.helpers import code


@pytest.fixture
def closed(couple):
    alice, bob = couple
    mine = write(alice, title="앨리스", content="내 글")
    mine = upload(alice, mine["id"]).json()
    theirs = write(bob, title="밥", content="밥의 글")
    theirs = upload(bob, theirs["id"]).json()
    assert alice.delete("/api/couple/members/me").status_code == 204
    return alice, bob, mine, theirs


def test_each_keeps_only_their_own(closed):
    alice, bob, mine, theirs = closed
    body = alice.get("/api/archive").json()
    assert (body["total"], body["page"], body["size"]) == (1, 1, 20)
    [item] = body["items"]
    assert (item["id"], item["content"]) == (mine["id"], "내 글")
    assert alice.get(item["photo"]["url"]).status_code == 200
    [bobs] = bob.get("/api/archive").json()["items"]
    assert bobs["id"] == theirs["id"]


def test_partner_entries_and_photos_are_gone(closed):
    alice, bob, mine, theirs = closed
    for client, other in ((alice, theirs), (bob, mine)):
        for path in (other["photo"]["url"], f"/api/entries/{other['id']}"):
            assert code(client.get(path)) == "NO_COUPLE"
        assert client.get(f"/api/archive/{other['id']}/photo").status_code == 404
        assert client.delete(f"/api/archive/{other['id']}").status_code == 404
    # 새 공간에 들어가도 예전 일기는 열리지 않는다.
    make_couple(alice, bob)
    for client in (alice, bob):
        for entry in (mine, theirs):
            assert client.get(f"/api/entries/{entry['id']}").status_code == 404
            assert client.get(entry["photo"]["url"]).status_code == 404


def test_delete_from_archive(closed):
    alice, bob, mine, theirs = closed
    assert alice.delete(f"/api/archive/{mine['id']}").status_code == 204
    assert alice.get("/api/archive").json()["total"] == 0
    assert alice.delete(f"/api/archive/{mine['id']}").status_code == 404
    assert len(stored_photos()) == 1
    assert bob.get("/api/archive").json()["total"] == 1


def test_open_space_is_not_in_archive(alice):
    entry = write(alice)
    assert alice.get("/api/archive").json()["total"] == 0
    assert alice.delete(f"/api/archive/{entry['id']}").status_code == 404


def test_request_id_from_closed_space(closed):
    alice, bob, _, _ = closed
    make_couple(alice, bob)
    request_id = "11111111-1111-4111-8111-111111111111"
    write(alice, request_id=request_id)
    alice.delete("/api/couple/members/me")
    make_couple(alice, bob)
    body = {"request_id": request_id, "entry_date": "2026-12-25", "mood": "happy"}
    response = alice.post("/api/entries", json=body)
    assert (response.status_code, response.json()["current"]) == (409, None)
