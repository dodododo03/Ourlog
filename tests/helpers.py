import threading
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor


from sqlalchemy import make_url

TEST_DB = "ourlog_test"


def test_db_problem(test_url: str, real_urls: Iterable[str | None]) -> str | None:
    """테스트 DB로 쓰면 안 되는 이유. 괜찮으면 None. 주소는 비밀번호가 있어 출력하지 않는다."""
    if not test_url:
        return ".env에 TEST_DATABASE_URL이 없습니다."
    test = make_url(test_url)
    if test.database != TEST_DB:
        return f"TEST_DATABASE_URL의 DB 이름이 {TEST_DB}가 아닙니다."
    for url in filter(None, real_urls):
        real = make_url(url)
        if real.database == test.database and (real.host or "").replace("-pooler.", ".") == (
            test.host or ""
        ).replace("-pooler.", "."):
            return "TEST_DATABASE_URL이 실제 DB와 같습니다."
    return None


test_db_problem.__test__ = False  # pytest가 테스트 함수로 오해하지 않게 한다.


def code(response) -> str:
    return response.json()["error"]["code"]


def run_together(calls):
    """함수들을 최대한 동시에 실행하고 결과를 순서대로 돌려준다."""
    barrier = threading.Barrier(len(calls), timeout=10)

    def run(call):
        barrier.wait()
        return call()

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(run, calls))
