from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.models import Entry
from tests.test_auth import code

DAY = "2026-12-25"
URL = f"/api/entries/{DAY}"


def test_mood_only_entry(alice):
    response = alice.put(URL, json={"mood": "good"})
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {
        "entry_date", "mood", "content", "version", "created_at", "updated_at",
    }
    assert (body["entry_date"], body["mood"], body["content"], body["version"]) == (
        DAY, "good", None, 1,
    )
    assert body["created_at"].endswith("Z")
    assert alice.get(URL).json() == body


def test_update_increments_version(alice):
    created = alice.put(URL, json={"mood": "good", "content": "첫 글"}).json()
    response = alice.put(URL, json={"mood": "bad", "content": "고친 글", "version": 1})
    assert response.status_code == 200
    body = response.json()
    assert (body["mood"], body["content"], body["version"]) == ("bad", "고친 글", 2)
    assert body["created_at"] == created["created_at"]
    assert body["updated_at"] > created["updated_at"]
    assert alice.get(URL).json() == body


def test_omitted_content_is_kept_and_null_clears_it(alice):
    alice.put(URL, json={"mood": "good", "content": "지우지 마"})
    kept = alice.put(URL, json={"mood": "great", "version": 1}).json()
    assert (kept["mood"], kept["content"]) == ("great", "지우지 마")
    cleared = alice.put(URL, json={"mood": "great", "content": None, "version": 2}).json()
    assert cleared["content"] is None


def test_blank_content_becomes_null(alice):
    assert alice.put(URL, json={"mood": "good", "content": " \n "}).json()["content"] is None


@pytest.mark.parametrize("mood", ["great", "good", "okay", "bad", "awful"])
def test_all_moods_are_accepted(alice, mood):
    assert alice.put(URL, json={"mood": mood}).json()["mood"] == mood


def test_delete(alice):
    alice.put(URL, json={"mood": "good"})
    assert alice.delete(URL).status_code == 204
    for response in (alice.get(URL), alice.delete(URL)):
        assert (response.status_code, code(response)) == (404, "ENTRY_NOT_FOUND")
    assert alice.put(URL, json={"mood": "okay"}).status_code == 201


def test_same_date_twice_keeps_one_entry(alice, db):
    alice.put(URL, json={"mood": "good"})
    alice.put(URL, json={"mood": "bad"})
    alice.put(URL, json={"mood": "bad", "version": 1})
    assert db.scalar(select(func.count()).select_from(Entry)) == 1


def test_unicode_round_trip(alice):
    content = "떡국 🍲 먹었다\n가족 👨‍👩‍👧‍👦 ❤️ '따옴표' \"큰\" \\ 日本語"
    alice.put(URL, json={"mood": "great", "content": content})
    assert alice.get(URL).json()["content"] == content


def test_max_length_content_with_four_byte_characters(alice):
    content = "🍲" * 10_000
    assert alice.put(URL, json={"mood": "good", "content": content}).status_code == 201
    assert alice.get(URL).json()["content"] == content


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({}, "mood"),
        ({"mood": None}, "mood"),
        ({"mood": "😄"}, "mood"),
        ({"mood": "GOOD"}, "mood"),
        ({"mood": "good", "content": "가" * 10_001}, "content"),
        ({"mood": "good", "version": 0}, "version"),
        ({"mood": "good", "version": "1"}, "version"),
    ],
)
def test_invalid_body(alice, body, field):
    response = alice.put(URL, json=body)
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")
    assert response.json()["error"]["details"][0]["field"].startswith(field)
    assert "가가가" not in response.text


@pytest.mark.parametrize("day", ["2026-02-30", "2026-1-1", "20261225", "1767225600", "today"])
@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_invalid_date(alice, method, day):
    body = {"mood": "good"} if method == "PUT" else None
    response = alice.request(method, f"/api/entries/{day}", json=body)
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")


def test_future_date_is_limited(alice):
    today = datetime.now(UTC).date()
    tomorrow = alice.put(f"/api/entries/{today + timedelta(days=1)}", json={"mood": "good"})
    assert tomorrow.status_code == 201
    later = alice.put(f"/api/entries/{today + timedelta(days=3)}", json={"mood": "good"})
    assert (later.status_code, code(later)) == (422, "INVALID_ENTRY_DATE")


def test_month_list(alice):
    for day, content in [
        ("2026-11-30", None), ("2026-12-31", "본문"), ("2026-12-01", None), ("2026-02-28", None),
    ]:
        alice.put(f"/api/entries/{day}", json={"mood": "good", "content": content})
    assert alice.get("/api/entries?month=2026-12").json() == {
        "month": "2026-12",
        "items": [
            {"entry_date": "2026-12-01", "mood": "good", "has_content": False},
            {"entry_date": "2026-12-31", "mood": "good", "has_content": True},
        ],
    }
    assert len(alice.get("/api/entries?month=2026-02").json()["items"]) == 1
    assert alice.get("/api/entries?month=2025-12").json()["items"] == []


@pytest.mark.parametrize("query", ["", "?month=2026-13", "?month=2026-1", "?month=0000-01"])
def test_invalid_month(alice, query):
    response = alice.get(f"/api/entries{query}")
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")
