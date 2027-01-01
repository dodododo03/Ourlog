from app.routers import entries as router
from tests.conftest import upload, write
from tests.helpers import code


def read_all(client):
    items, after, pages = [], None, 0
    while True:
        params = {"after": after} if after else {}
        body = client.get("/api/backup", params=params).json()
        items += body["items"]
        pages += 1
        after = body["next_after"]
        if after is None:
            return items, pages


def test_backup_has_every_entry_of_both(couple, monkeypatch):
    alice, bob = couple
    monkeypatch.setattr(router, "BACKUP_SIZE", 2)
    mine = upload(alice, write(alice, content="내 글")["id"]).json()
    ids = {mine["id"], *(write(bob, content=f"글 {i}")["id"] for i in range(3))}
    for client in couple:
        items, pages = read_all(client)
        assert len(items) == 4 and {item["id"] for item in items} == ids
        assert pages == 3
    [with_photo] = [item for item in items if item["photo"]]
    assert bob.get(with_photo["photo"]["url"]).status_code == 200


def test_backup_page_fits_vercel_limit(alice, db):
    first = write(alice, title="🍲" * 60, content="\x01" * 1999 + "끝")
    size = len(alice.get("/api/backup").content)
    assert size * router.BACKUP_SIZE < 4_500_000, first["id"]


def test_backup_after_leaving(couple):
    alice, bob = couple
    write(alice, content="비밀")
    alice.delete("/api/couple/members/me")
    for client in couple:
        response = client.get("/api/backup")
        assert (response.status_code, code(response)) == (403, "NO_COUPLE")
