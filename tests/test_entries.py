from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select

from app.models import Entry, Reaction
from tests.conftest import write
from tests.helpers import code, run_together

MOODS = ["happy", "calm", "excited", "longing", "proud", "tired", "upset"]


def url(entry) -> str:
    return f"/api/entries/{entry['id']}"


def test_mood_only_entry(alice):
    entry = write(alice, mood="tired")
    assert UUID(entry["id"]).version == 4
    assert entry["created_at"].endswith("Z")
    assert {k: v for k, v in entry.items() if k not in ("id", "created_at", "updated_at")} == {
        "entry_date": "2026-12-25",
        "mood": "tired",
        "title": None,
        "content": None,
        "photo": None,
        "author": {"nickname": "alice", "is_me": True},
        "hearts": {"count": 0, "by_me": False},
        "version": 1,
    }
    assert alice.get(url(entry)).json() == entry


@pytest.mark.parametrize("mood", MOODS)
def test_all_moods(alice, mood):
    assert write(alice, mood=mood)["mood"] == mood


def test_many_entries_on_one_day(couple):
    alice, bob = couple
    ids = [write(client, content=str(i))["id"] for i, client in enumerate((alice, alice, bob))]
    items = bob.get("/api/entries?month=2026-12").json()["items"]
    assert [item["id"] for item in items] == ids
    assert [item["author"]["is_me"] for item in items] == [False, False, True]


def test_resend_does_not_duplicate(alice, db):
    body = {
        "request_id": str(uuid4()), "entry_date": "2026-12-25", "mood": "calm",
        "title": " 제목 ", "content": "본문",
    }
    first = alice.post("/api/entries", json=body)
    again = alice.post("/api/entries", json=body)
    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json() == again.json()
    changed = alice.post("/api/entries", json={**body, "content": "고친 본문"})
    assert (changed.status_code, code(changed)) == (409, "REQUEST_ID_REUSED")
    assert changed.json()["current"] == first.json()
    assert db.scalar(select(func.count()).select_from(Entry)) == 1


def test_concurrent_resend_creates_one(alice, db):
    for _ in range(8):
        body = {"request_id": str(uuid4()), "entry_date": "2026-12-25", "mood": "calm"}
        responses = run_together([lambda: alice.post("/api/entries", json=body)] * 5)
        assert sorted(r.status_code for r in responses) == [200] * 4 + [201]
        assert len({r.json()["id"] for r in responses}) == 1
    assert db.scalar(select(func.count()).select_from(Entry)) == 8


def test_request_id_belongs_to_author(couple):
    alice, bob = couple
    request_id = str(uuid4())
    assert write(alice, request_id=request_id)["id"] != write(bob, request_id=request_id)["id"]


def test_update_keeps_omitted_fields_and_clears_null(alice):
    entry = write(alice, title="제목", content="본문")
    updated = alice.patch(url(entry), json={"version": 1, "mood": "upset"}).json()
    assert (updated["mood"], updated["title"], updated["content"], updated["version"]) == (
        "upset", "제목", "본문", 2,
    )
    assert updated["updated_at"] > entry["updated_at"]
    cleared = alice.patch(
        url(entry), json={"version": 2, "title": None, "content": " \n ", "entry_date": "2026-12-24"}
    ).json()
    assert (cleared["title"], cleared["content"], cleared["entry_date"]) == (
        None, None, "2026-12-24",
    )


def test_version_conflict_returns_latest(alice):
    entry = write(alice, content="처음")
    latest = alice.patch(url(entry), json={"version": 1, "content": "폰에서"}).json()
    response = alice.patch(url(entry), json={"version": 1, "content": "PC에서"})
    assert (response.status_code, code(response)) == (409, "VERSION_CONFLICT")
    assert response.json()["current"] == latest
    assert alice.get(url(entry)).json() == latest


def test_concurrent_update(alice):
    entry = write(alice)
    for version in range(1, 9):
        responses = run_together(
            [
                lambda i=i: alice.patch(url(entry), json={"version": version, "content": str(i)})
                for i in range(5)
            ]
        )
        assert sorted(r.status_code for r in responses) == [200] + [409] * 4
    assert alice.get(url(entry)).json()["version"] == 9


def test_partner_can_read_but_not_change(couple):
    alice, bob = couple
    entry = write(alice, content="앨리스의 글")
    seen = bob.get(url(entry)).json()
    assert seen == {**entry, "author": {"nickname": "alice", "is_me": False}}
    for response in (
        bob.patch(url(entry), json={"version": 1, "content": "고침"}),
        bob.delete(url(entry)),
        bob.delete(f"{url(entry)}/photo"),
    ):
        assert (response.status_code, code(response)) == (403, "NOT_AUTHOR")
    assert alice.get(url(entry)).json() == entry


def test_delete(alice, bob, db):
    entry = write(alice)
    bob.put(f"{url(entry)}/heart")
    assert alice.delete(url(entry)).status_code == 204
    for client in (alice, bob):
        assert code(client.get(url(entry))) == "ENTRY_NOT_FOUND"
    assert alice.delete(url(entry)).status_code == 404
    assert db.scalar(select(func.count()).select_from(Reaction)) == 0


def test_hearts(couple, db):
    alice, bob = couple
    entry = write(alice)
    heart = f"{url(entry)}/heart"
    for _ in range(2):  # 두 번 눌러도 하나다.
        assert bob.put(heart).json() == {"count": 1, "by_me": True}
    assert alice.get(url(entry)).json()["hearts"] == {"count": 1, "by_me": False}
    assert alice.put(heart).json() == {"count": 2, "by_me": True}
    for _ in range(2):
        assert bob.delete(heart).json() == {"count": 1, "by_me": False}
    # 하트는 글을 고친 것이 아니므로 버전이 그대로다.
    assert alice.get(url(entry)).json()["version"] == 1

    alice.delete(heart)
    responses = run_together([lambda c=c: c.put(heart) for c in (alice, bob) * 3])
    assert {r.status_code for r in responses} == {200}
    assert db.scalar(select(func.count()).select_from(Reaction)) == 2


def test_unicode_and_length_limits(alice):
    text = "떡국 🍲 👨‍👩‍👧‍👦 '따옴표' \"큰\" \\ 日本語\n둘째 줄"
    assert write(alice, title="🍲" * 60, content=text)["content"] == text
    assert write(alice, content="🍲" * 2000)["content"] == "🍲" * 2000


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"mood": None}, "mood"),
        ({"mood": "행복"}, "mood"),
        ({"mood": "great"}, "mood"),
        ({"title": "가" * 61}, "title"),
        ({"content": "가" * 2001}, "content"),
        ({"request_id": "abc"}, "request_id"),
        ({"request_id": None}, "request_id"),
        ({"entry_date": "2026-02-30"}, "entry_date"),
        ({"entry_date": "20261225"}, "entry_date"),
        ({"entry_date": "2999-01-01"}, "entry_date"),
        ({"entry_date": "1899-12-31"}, "entry_date"),
    ],
)
def test_invalid_create(alice, change, field):
    body = {"request_id": str(uuid4()), "entry_date": "2026-12-25", "mood": "happy", **change}
    response = alice.post("/api/entries", json=body)
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")
    assert response.json()["error"]["details"][0]["field"].startswith(field)
    assert "가가가" not in response.text


@pytest.mark.parametrize(
    "body",
    [
        {"mood": "happy"},
        {"version": "1"},
        {"version": 1, "mood": None},
        {"version": 1, "entry_date": None},
        {"version": 1, "content": "가" * 2001},
    ],
)
def test_invalid_update(alice, body):
    entry = write(alice)
    assert alice.patch(url(entry), json=body).status_code == 422
    assert alice.get(url(entry)).json() == entry


def test_tomorrow_is_allowed_for_other_time_zones(alice):
    today = datetime.now(UTC).date()
    write(alice, entry_date=str(today + timedelta(days=1)))
    body = {"request_id": str(uuid4()), "entry_date": str(today + timedelta(days=3)), "mood": "calm"}
    assert alice.post("/api/entries", json=body).status_code == 422


def test_month_list(alice):
    for day in ("2026-11-30", "2026-12-31", "2026-12-01"):
        write(alice, entry_date=day, title=day, content="본문" if day == "2026-12-31" else None)
    response = alice.get("/api/entries?month=2026-12").json()
    assert response["month"] == "2026-12"
    assert [(i["title"], i["has_content"], i["has_photo"]) for i in response["items"]] == [
        ("2026-12-01", False, False), ("2026-12-31", True, False),
    ]
    assert "content" not in response["items"][0]


@pytest.mark.parametrize("query", ["", "?month=2026-13", "?month=2026-1", "?month=0000-01"])
def test_invalid_month(alice, query):
    assert alice.get(f"/api/entries{query}").status_code == 422


def test_recent_is_newest_first(alice):
    for day, title in (("2026-12-20", "c"), ("2026-12-25", "b"), ("2026-12-25", "a")):
        write(alice, entry_date=day, title=title)
    items = alice.get("/api/entries/recent?limit=2").json()["items"]
    assert [item["title"] for item in items] == ["a", "b"]
    for limit in (0, 21):
        assert alice.get(f"/api/entries/recent?limit={limit}").status_code == 422


def test_body_too_large(alice):
    response = alice.post("/api/entries", json={"content": "a" * 300_000})
    assert (response.status_code, code(response)) == (413, "BODY_TOO_LARGE")
    chunked = alice.post("/api/entries", content=(b"a" * 50_000 for _ in range(10)))
    assert (chunked.status_code, code(chunked)) == (413, "BODY_TOO_LARGE")


def test_leaving_races_with_writing(login_as, db):
    """상대가 나가는 순간 글을 써도 500이 나거나 닫힌 공간에 새 글이 남지 않아야 한다."""
    from tests.conftest import make_couple

    alice, bob = login_as("alice"), login_as("bob")
    saved = 0
    for _ in range(10):
        make_couple(alice, bob)
        entry = write(bob)
        body = {"entry_date": "2026-12-25", "mood": "happy"}
        calls = [lambda: alice.delete("/api/couple/members/me")]
        calls += [
            lambda: bob.post("/api/entries", json={**body, "request_id": str(uuid4())})
        ] * 2
        calls += [lambda: alice.put(f"{url(entry)}/heart"), lambda: bob.delete(url(entry))]
        leave, *posts, heart, delete = run_together(calls)
        assert leave.status_code == 204
        assert {p.status_code for p in posts} <= {201, 403}
        assert heart.status_code in (200, 403, 404)
        assert delete.status_code in (204, 403)
        saved += sum(p.status_code == 201 for p in posts) + (delete.status_code == 403)
    assert bob.get("/api/archive").json()["total"] == saved
    assert db.scalar(select(func.count()).select_from(Entry)) == saved
