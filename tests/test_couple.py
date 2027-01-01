from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app import rate_limit
from app.database import SessionLocal
from app.database import utcnow
from app.models import Couple, CoupleInvite, CoupleMember
from app.security import hash_token
from tests.conftest import invite_token, make_couple, write
from tests.helpers import code, run_together

ACCEPT = "/api/invites/accept"
CHECK = "/api/invites/check"


def test_create_and_update_space(login_as):
    dana = login_as("dana")
    missing = dana.get("/api/couple")
    assert (missing.status_code, code(missing)) == (404, "NO_COUPLE")
    created = dana.post("/api/couple", json={"started_on": "2026-05-01"})
    assert created.status_code == 201
    assert created.json() == {
        "started_on": "2026-05-01",
        "members": [{"nickname": "dana", "is_me": True}],
    }
    assert dana.get("/api/couple").json() == created.json()
    assert dana.patch("/api/couple", json={"started_on": None}).json()["started_on"] is None
    again = dana.post("/api/couple", json={})
    assert (again.status_code, code(again)) == (409, "ALREADY_IN_COUPLE")


@pytest.mark.parametrize("day", ["2999-01-01", "1899-12-31", "20260501", 1767225600])
def test_invalid_started_on(login_as, day):
    response = login_as("dana").post("/api/couple", json={"started_on": day})
    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")


def test_invite_flow(login_as, make_client, db):
    dana, eli = login_as("dana"), login_as("eli")
    dana.post("/api/couple", json={"started_on": "2026-05-01"})
    token = invite_token(dana)
    invite = db.scalar(select(CoupleInvite))
    assert invite.token_hash == hash_token(token)
    assert abs(invite.expires_at - utcnow() - timedelta(days=7)) < timedelta(minutes=1)

    # 가입 전인 사람도 누가 초대했는지 볼 수 있다.
    info = make_client().post(CHECK, json={"token": token})
    assert info.status_code == 200
    assert info.json()["inviter_nickname"] == "dana"
    assert make_client().post(ACCEPT, json={"token": token}).status_code == 401

    accepted = eli.post(ACCEPT, json={"token": token})
    assert accepted.status_code == 200
    assert accepted.json() == {
        "started_on": "2026-05-01",
        "members": [
            {"nickname": "dana", "is_me": False},
            {"nickname": "eli", "is_me": True},
        ],
    }
    # 응답을 못 받아 다시 보내도 성공한다.
    assert eli.post(ACCEPT, json={"token": token}).json() == accepted.json()
    # 둘 다 사귄 날짜를 바꿀 수 있다.
    eli.patch("/api/couple", json={"started_on": "2026-06-01"})
    assert dana.get("/api/couple").json()["started_on"] == "2026-06-01"


def test_full_space_cannot_invite(couple):
    alice, _ = couple
    full = alice.post("/api/couple/invites")
    assert (full.status_code, code(full)) == (409, "COUPLE_FULL")


def test_used_expired_replaced_and_unknown_invites_look_the_same(login_as, db):
    dana, eli, finn = login_as("dana"), login_as("eli"), login_as("finn")
    dana.post("/api/couple", json={})
    replaced = invite_token(dana)
    used = invite_token(dana)
    assert eli.post(ACCEPT, json={"token": used}).status_code == 200

    gina = login_as("gina")
    gina.post("/api/couple", json={})
    expired = invite_token(gina)
    db.execute(
        update(CoupleInvite)
        .where(CoupleInvite.token_hash == hash_token(expired))
        .values(expires_at=utcnow() - timedelta(seconds=1))
    )
    db.commit()

    bodies = []
    for token in (replaced, used, expired, "made-up-token"):
        for path in (CHECK, ACCEPT):
            response = finn.post(path, json={"token": token})
            assert (response.status_code, code(response)) == (410, "INVITE_INVALID")
            bodies.append(response.json())
    assert all(body == bodies[0] for body in bodies)
    assert finn.get("/api/couple").status_code == 404


def test_member_cannot_join_another_space(couple, carol):
    alice, _ = couple
    token = invite_token(carol)
    for client in (alice, carol):
        response = client.post(ACCEPT, json={"token": token})
        assert (response.status_code, code(response)) == (409, "ALREADY_IN_COUPLE")
    # 거절된 수락이 초대를 써버리면 안 된다.
    assert carol.post(CHECK, json={"token": token}).status_code == 200


def test_concurrent_accept_never_exceeds_two(login_as, db):
    dana = login_as("dana")
    others = [login_as(name) for name in ("p1", "p2", "p3", "p4")]
    for _ in range(8):
        with SessionLocal() as db:
            rate_limit.invite_by_ip.reset(db, "testclient")
        dana.post("/api/couple", json={})
        token = invite_token(dana)
        responses = run_together(
            [lambda c=c: c.post(ACCEPT, json={"token": token}) for c in others]
        )
        assert sorted(r.status_code for r in responses) == [200, 410, 410, 410]
        assert db.scalar(select(func.count()).select_from(CoupleMember)) == 2
        db.rollback()
        assert dana.delete("/api/couple/members/me").status_code == 204


def test_one_person_cannot_join_two_spaces_at_once(login_as, db):
    hosts = [login_as(name) for name in ("h1", "h2", "h3")]
    guest = login_as("guest")
    for _ in range(8):
        tokens = []
        for host in hosts:
            host.post("/api/couple", json={})
            tokens.append(invite_token(host))
        calls = [lambda t=t: guest.post(ACCEPT, json={"token": t}) for t in tokens]
        calls.append(lambda: guest.post("/api/couple", json={}))
        statuses = [r.status_code for r in run_together(calls)]
        assert sum(s in (200, 201) for s in statuses) == 1
        assert statuses.count(409) == 3
        for client in (guest, *hosts):
            client.delete("/api/couple/members/me")
        assert db.scalar(select(func.count()).select_from(CoupleMember)) == 0
        db.rollback()


def test_leaving_closes_space_for_both(couple, db):
    alice, bob = couple
    write(alice)
    assert alice.delete("/api/couple/members/me").status_code == 204
    for client in (alice, bob):
        assert client.get("/api/couple").status_code == 404
        blocked = client.get("/api/entries/recent")
        assert (blocked.status_code, code(blocked)) == (403, "NO_COUPLE")
    assert db.scalar(select(Couple.ended_at)) is not None
    assert bob.delete("/api/couple/members/me").status_code == 404
    # 다시 만나면 빈 공간에서 새로 시작한다.
    make_couple(bob, alice)
    assert alice.get("/api/entries/recent").json()["items"] == []


def test_invite_dies_when_space_closes(login_as):
    dana, eli = login_as("dana"), login_as("eli")
    dana.post("/api/couple", json={})
    token = invite_token(dana)
    dana.delete("/api/couple/members/me")
    assert code(eli.post(ACCEPT, json={"token": token})) == "INVITE_INVALID"


def test_invite_rate_limit(client):
    statuses = [client.post(CHECK, json={"token": f"t{i}"}).status_code for i in range(31)]
    assert statuses == [410] * 30 + [429]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/couple"),
        ("POST", "/api/couple"),
        ("PATCH", "/api/couple"),
        ("DELETE", "/api/couple/members/me"),
        ("POST", "/api/couple/invites"),
        ("POST", ACCEPT),
    ],
)
def test_login_required(client, method, path):
    body = {"token": "x", "started_on": None} if method in ("POST", "PATCH") else None
    assert client.request(method, path, json=body).status_code == 401
