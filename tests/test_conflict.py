import threading
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import func, select

from app.models import Entry
from tests.test_auth import code

DAY = "2026-12-25"
URL = f"/api/entries/{DAY}"


def run_together(client, requests):
    """요청들을 최대한 동시에 보낸다."""
    barrier = threading.Barrier(len(requests), timeout=10)

    def send(request):
        barrier.wait()
        return client.request(*request[:2], json=request[2])

    with ThreadPoolExecutor(len(requests)) as pool:
        return list(pool.map(send, requests))


def test_stale_version_gets_latest_entry(alice):
    alice.put(URL, json={"mood": "good", "content": "처음"})
    latest = alice.put(URL, json={"mood": "bad", "content": "폰에서", "version": 1}).json()
    response = alice.put(URL, json={"mood": "great", "content": "PC에서", "version": 1})
    assert (response.status_code, code(response)) == (409, "VERSION_CONFLICT")
    assert response.json()["current"] == latest
    assert alice.get(URL).json() == latest


def test_missing_version_does_not_overwrite(alice):
    created = alice.put(URL, json={"mood": "good", "content": "처음"}).json()
    response = alice.put(URL, json={"mood": "bad"})
    assert response.status_code == 409
    assert response.json()["current"] == created


def test_update_after_delete_returns_null_current(alice):
    alice.put(URL, json={"mood": "good"})
    alice.delete(URL)
    response = alice.put(URL, json={"mood": "bad", "version": 1})
    assert (response.status_code, response.json()["current"]) == (409, None)
    assert alice.get(URL).status_code == 404


def test_concurrent_create(alice, db):
    for day in range(1, 11):
        url = f"/api/entries/2026-12-{day:02}"
        responses = run_together(
            alice, [("PUT", url, {"mood": "good", "content": f"{i}"}) for i in range(6)]
        )
        assert sorted(r.status_code for r in responses) == [201] + [409] * 5
        winner = next(r.json() for r in responses if r.status_code == 201)
        assert all(r.json()["current"] == winner for r in responses if r.status_code == 409)
    assert db.scalar(select(func.count()).select_from(Entry)) == 10


def test_concurrent_update(alice):
    alice.put(URL, json={"mood": "good"})
    for version in range(1, 11):
        responses = run_together(
            alice,
            [("PUT", URL, {"mood": "bad", "content": f"{i}", "version": version}) for i in range(6)],
        )
        assert sorted(r.status_code for r in responses) == [200] + [409] * 5
    assert alice.get(URL).json()["version"] == 11


def test_racing_writes_never_deadlock(alice):
    # 삭제와 생성이 여러 개 겹치면 InnoDB 교착이 나기 쉽다. 500이 되면 안 된다.
    requests = (
        [("DELETE", URL, None)] * 3
        + [("PUT", URL, {"mood": "good"})] * 4
        + [("PUT", URL, {"mood": "bad", "version": 1})] * 2
    )
    for _ in range(10):
        responses = run_together(alice, requests)
        assert {r.status_code for r in responses[:3]} <= {204, 404}
        assert {r.status_code for r in responses[3:7]} <= {201, 409}
        assert {r.status_code for r in responses[7:]} <= {200, 409}
        # 생성이 거절됐다면 이미 있는 일기를 돌려줘야 한다.
        assert all(r.json()["current"] for r in responses[3:7] if r.status_code == 409)
