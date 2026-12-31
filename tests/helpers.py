import threading
from concurrent.futures import ThreadPoolExecutor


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
