import unicodedata

import pytest

from tests.conftest import write as write_entry


@pytest.fixture
def write(alice):
    def _write(*contents):
        for day, content in enumerate(contents, start=1):
            write_entry(alice, entry_date=f"2026-12-{day:02}", content=content)

    return _write


@pytest.fixture
def find(alice):
    def _find(q):
        response = alice.get("/api/entries/search", params={"q": q})
        assert response.status_code == 200
        return [item["content"] for item in response.json()["items"]]

    return _find


def test_search_korean_newest_first(write, find):
    write("오늘 떡국을 먹었다", "비가 왔다", "떡국 또 먹음", None)
    assert find("떡국") == ["떡국 또 먹음", "오늘 떡국을 먹었다"]
    assert find("없는말") == []


def test_search_distinguishes_emoji(write, find):
    write("기쁨 😀", "슬픔 😢", "밥 🍲")
    assert find("😀") == ["기쁨 😀"]
    assert find("🍲") == ["밥 🍲"]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("100%", ["100% 완료"]),
        ("%", ["100% 완료"]),
        ("a_b", ["a_b 변수"]),
        ("_", ["a_b 변수"]),
        ("/", ["1/2 조각"]),
        ("\\", ["C:\\폴더"]),
        ("' OR 1=1 -- ", []),
    ],
)
def test_search_treats_special_characters_literally(write, find, q, expected):
    write("100% 완료", "100점 완료", "a_b 변수", "axb 변수", "1/2 조각", "C:\\폴더")
    assert find(q) == expected


def test_search_matches_decomposed_hangul(write, find):
    write(unicodedata.normalize("NFD", "한글 일기"))
    assert find("한글") == ["한글 일기"]
    assert find(unicodedata.normalize("NFD", "한글")) == ["한글 일기"]


def test_search_ignores_case(write, find):
    write("Python 공부")
    assert find("python") == ["Python 공부"]
    assert find("PYTHON") == ["Python 공부"]


def test_search_ignores_case_of_accented_letters(write, find):
    write("École 산책")
    assert find("éCOLE") == ["École 산책"]
    assert find("ecole") == []  # MariaDB와 달리 é와 e는 다른 글자다.


def test_search_covers_titles_and_both_authors(couple, find):
    alice, bob = couple
    write_entry(alice, entry_date="2026-12-01", title="바다 여행", content="본문")
    write_entry(bob, entry_date="2026-12-02", content="바다가 좋았다")
    write_entry(bob, entry_date="2026-12-03", title="산")
    assert find("바다") == ["바다가 좋았다", "본문"]


def test_search_pagination(alice, write):
    write(*[f"일기 {i}" for i in range(1, 6)])
    pages = [
        alice.get("/api/entries/search", params={"q": "일기", "page": p, "size": 2}).json()
        for p in (1, 2, 3, 4)
    ]
    assert [[i["content"] for i in p["items"]] for p in pages] == [
        ["일기 5", "일기 4"], ["일기 3", "일기 2"], ["일기 1"], [],
    ]
    assert all((p["total"], p["size"]) == (5, 2) for p in pages)


@pytest.mark.parametrize(
    "params",
    [{}, {"q": "  "}, {"q": "a" * 101}, {"q": "a\x00"}, {"q": "a", "page": 0}, {"q": "a", "size": 51}],
)
def test_invalid_search(alice, params):
    assert alice.get("/api/entries/search", params=params).status_code == 422
