import pytest

from app import frontend
from tests.helpers import code


@pytest.fixture
def built(no_built_frontend):
    (frontend.DIST / "assets").mkdir(parents=True)
    (frontend.DIST / "index.html").write_text("<p>화면</p>", encoding="utf-8")
    (frontend.DIST / "assets" / "app-1.js").write_text("1", encoding="utf-8")
    (frontend.DIST.parent / "secret.txt").write_text("비밀", encoding="utf-8")


@pytest.mark.parametrize("path", ["/", "/login", "/calendar", "/entry/abc", "/our-space"])
def test_pages_open_directly(client, built, path):
    response = client.get(path)
    assert (response.status_code, response.text) == (200, "<p>화면</p>")
    assert response.headers["cache-control"] == "no-cache"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_assets(client, built):
    response = client.get("/assets/app-1.js")
    assert response.headers["content-type"].startswith("text/javascript")
    assert "immutable" in response.headers["cache-control"]
    assert client.get("/assets/old.js").status_code == 404


def test_api_errors_are_not_replaced_by_the_page(client, built):
    for path in ("/api", "/api/none"):
        response = client.get(path)
        assert (response.status_code, code(response)) == (404, "NOT_FOUND")
    assert client.get("/api/auth/login").status_code == 405
    assert client.post("/login").status_code == 404
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("path", ["/%2e%2e/secret.txt", "/..%2fsecret.txt", "/..%5csecret.txt"])
def test_files_outside_dist_are_not_served(client, built, path):
    assert "비밀" not in client.get(path).text


def test_without_build_only_api_works(client):
    assert client.get("/login").status_code == 404
