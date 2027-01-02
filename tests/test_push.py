import base64
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import http_ece
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from pydantic import SecretStr
from pywebpush import WebPushException
from sqlalchemy import select

from app.config import get_settings
from app.models import PushSubscription
from app.services import auth as auth_service
from app.services import push as push_service
from tests.conftest import write

SECRET = {"Authorization": "Bearer cron-secret"}


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


DEVICE_KEY = ec.generate_private_key(ec.SECP256R1())
DEVICE_AUTH = bytes(range(16))
KEYS = {
    "p256dh": b64(
        DEVICE_KEY.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    ),
    "auth": b64(DEVICE_AUTH),
}


def endpoint(name: str) -> str:
    return f"https://web.push.apple.com/{name}"


def turn_on(client, name, reminder=True, partner=True):
    return client.put(
        "/api/push",
        json={"endpoint": endpoint(name), "keys": KEYS, "reminder": reminder, "partner": partner},
    )


def today(days=0) -> str:
    return str((datetime.now(UTC) + timedelta(hours=9, days=days)).date())


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    private = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value
    monkeypatch.setattr(
        get_settings(), "vapid_private_key", SecretStr(b64(private.to_bytes(32, "big")))
    )
    monkeypatch.setattr(get_settings(), "cron_secret", SecretStr("cron-secret"))


@pytest.fixture
def sent(monkeypatch):
    """보낸 알림을 (기기, 내용)으로 모은다."""
    messages = []

    def fake(info, data, **_):
        messages.append((info["endpoint"].rsplit("/", 1)[1], json.loads(data)))

    monkeypatch.setattr(push_service, "webpush", fake)
    return messages


def remind(client) -> int:
    response = client.get("/api/cron/reminders", headers=SECRET)
    assert response.status_code == 200
    return response.json()["devices"]


def devices(db) -> set[str]:
    return {e.rsplit("/", 1)[1] for e in db.scalars(select(PushSubscription.endpoint))}


def test_save_and_read_settings(alice, bob, db):
    assert len(alice.get("/api/push").json()["public_key"]) == 87
    assert turn_on(alice, "a", partner=False).json() == {"reminder": True, "partner": False}
    status = {"endpoint": endpoint("a")}
    assert alice.post("/api/push/status", json=status).json() == {
        "reminder": True, "partner": False,
    }
    # 남의 기기 설정은 보이지도, 지워지지도 않는다.
    assert bob.post("/api/push/status", json=status).json() == {
        "reminder": False, "partner": False,
    }
    turn_on(bob, "a", reminder=False, partner=False)
    assert devices(db) == {"a"}
    turn_on(alice, "a", reminder=False, partner=False)
    assert devices(db) == set()


def test_needs_login(client):
    assert client.get("/api/push").status_code == 401
    assert turn_on(client, "a").status_code == 401


def test_no_key_on_server(alice, sent, monkeypatch):
    turn_on(alice, "a")
    monkeypatch.setattr(get_settings(), "vapid_private_key", None)
    assert alice.get("/api/push").json() == {"public_key": None}
    assert remind(alice) == 0
    write(alice)
    assert sent == []


@pytest.mark.parametrize(
    "url",
    [
        "http://web.push.apple.com/a",
        "https://localhost/a",
        "https://169.254.169.254/latest",
        "https://push.apple.com.evil.com/a",
        "https://evilpush.apple.com/a",
        "https://web.push.apple.com:8443/a",
        "https://x@web.push.apple.com/a",
        "https://evil.com#.push.apple.com",
    ],
)
def test_only_real_push_services(alice, url):
    body = {"endpoint": url, "keys": KEYS, "reminder": True, "partner": True}
    assert alice.put("/api/push", json=body).status_code == 422


def test_device_moves_to_new_account(alice, bob, sent):
    turn_on(alice, "shared")
    turn_on(bob, "shared")
    write(bob)
    assert sent == []
    write(alice)
    assert [name for name, _ in sent] == ["shared"]


def test_keeps_newest_devices(alice, db):
    for n in range(push_service.MAX_DEVICES + 2):
        turn_on(alice, f"d{n}")
    assert devices(db) == {f"d{n}" for n in range(2, push_service.MAX_DEVICES + 2)}


def test_partner_is_told_once(alice, bob, carol, sent):
    for client, name in ((alice, "a"), (bob, "b"), (carol, "c")):
        turn_on(client, name)
    entry = write(alice, title="비밀 제목", content="비밀 내용")
    assert [name for name, _ in sent] == ["b"]
    assert sent[0][1]["url"] == f"/entry/{entry['id']}"
    assert "비밀" not in str(sent) and "alice" not in str(sent)
    # 다시 보낸 요청과 수정은 새 기록이 아니다.
    body = {"request_id": "11111111-1111-4111-8111-111111111111", "entry_date": "2026-12-25"}
    for expected in (201, 200):
        assert alice.post("/api/entries", json={**body, "mood": "calm"}).status_code == expected
    alice.patch(f"/api/entries/{entry['id']}", json={"version": 1, "mood": "calm"})
    assert len(sent) == 2


def test_partner_off(alice, bob, sent):
    turn_on(bob, "b", partner=False)
    write(alice)
    assert sent == []


def test_entry_is_saved_even_if_push_breaks(alice, bob, monkeypatch, db):
    turn_on(bob, "b")

    def broken(*_, **__):
        raise RuntimeError

    monkeypatch.setattr(push_service, "webpush", broken)
    write(alice)
    monkeypatch.setattr(push_service, "_send", broken)
    write(alice)
    assert devices(db) == {"b"}


@pytest.mark.parametrize(("status", "left"), [(410, set()), (404, set()), (500, {"b"})])
def test_gone_device_is_removed(alice, bob, monkeypatch, db, status, left):
    turn_on(bob, "b")

    def refuse(*_, **__):
        raise WebPushException("x", response=SimpleNamespace(status_code=status, text=""))

    monkeypatch.setattr(push_service, "webpush", refuse)
    write(alice)
    assert devices(db) == left


def test_reminder_only_without_todays_entry(alice, bob, login_as, sent):
    alone = login_as("dave")  # 공간이 없어 일기를 쓸 수 없다.
    for client, name in ((alice, "a"), (bob, "b"), (alone, "d")):
        turn_on(client, name, partner=False)
    write(alice, entry_date=today())
    write(bob, entry_date=today(-1))  # 지난 날짜의 일기는 오늘 기록이 아니다.
    assert remind(alice) == 1
    assert [name for name, _ in sent] == ["b"]
    assert sent[0][1]["url"] == "/write"
    assert remind(alice) == 0  # 같은 날 두 번 보내지 않는다.


def test_reminder_again_next_day(alice, sent, db):
    turn_on(alice, "a")
    assert remind(alice) == 1
    db.query(PushSubscription).update({"reminded_on": datetime.now(UTC).date() - timedelta(2)})
    db.commit()
    assert remind(alice) == 1


def test_reminder_off(alice, sent):
    turn_on(alice, "a", reminder=False)
    assert remind(alice) == 0


@pytest.mark.parametrize("header", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": "Bearer "}])
def test_cron_needs_secret(client, header, monkeypatch):
    assert client.get("/api/cron/reminders", headers=header).status_code == 401
    monkeypatch.setattr(get_settings(), "cron_secret", None)
    assert client.get("/api/cron/reminders", headers=header).status_code == 401


def test_password_reset_removes_devices(alice, db):
    turn_on(alice, "a")
    assert auth_service.reset_password(db, "alice@example.com", "new-password-1")
    assert devices(db) == set()


def test_real_message_can_be_decrypted(alice, bob, monkeypatch):
    """pywebpush가 만든 요청을 기기처럼 풀어 본다."""
    requests = []

    def post(url, data=None, headers=None, **_):
        requests.append((url, data, headers))
        return SimpleNamespace(status_code=201, text="")

    monkeypatch.setattr("pywebpush.requests.post", post)
    monkeypatch.setattr(get_settings(), "app_origin", "https://ourlog.example.com")
    turn_on(bob, "b")
    entry = write(alice)
    [(url, data, headers)] = requests
    assert url == endpoint("b") and headers["ttl"] == "86400"
    token = headers["authorization"].split("t=")[1].split(",")[0].split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(token + "=="))
    assert claims["aud"] == "https://web.push.apple.com" and claims["sub"] == "https://ourlog.example.com"
    message = json.loads(http_ece.decrypt(data, private_key=DEVICE_KEY, auth_secret=DEVICE_AUTH))
    assert message["url"] == f"/entry/{entry['id']}"
