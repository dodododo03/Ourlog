import pytest

from app import cli
from tests.test_auth import LOGIN, USER


@pytest.fixture
def type_passwords(monkeypatch):
    def _type(*values):
        answers = iter(values)
        monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: next(answers))

    return _type


def test_reset_password_ends_all_sessions(client, make_client, type_passwords):
    client.post("/api/auth/signup", json=USER)
    second = make_client()
    second.post("/api/auth/login", json=LOGIN)
    bystander = make_client()
    bystander.post("/api/auth/signup", json={**USER, "email": "other@example.com"})

    type_passwords("new-password-456", "new-password-456")
    assert cli.main(["reset-password", "Dana@Example.com"]) == 0

    assert client.get("/api/auth/me").status_code == 401
    assert second.get("/api/auth/me").status_code == 401
    assert bystander.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/login", json=LOGIN).status_code == 401
    new_login = {**LOGIN, "password": "new-password-456"}
    assert client.post("/api/auth/login", json=new_login).status_code == 200


@pytest.mark.parametrize(
    ("email", "first", "second"),
    [
        (USER["email"], "new-password-456", "different-456"),
        (USER["email"], "short", "short"),
        ("nobody@example.com", "new-password-456", "new-password-456"),
    ],
)
def test_reset_password_failure_changes_nothing(client, type_passwords, email, first, second):
    client.post("/api/auth/signup", json=USER)
    type_passwords(first, second)
    assert cli.main(["reset-password", email]) == 1
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/login", json=LOGIN).status_code == 200
