import math
import threading
import time
from collections import deque

from app.errors import AppError


class RateLimiter:
    """최근 window초 동안의 시도 횟수를 센다.

    프로세스 메모리에 저장하므로 서버 프로세스가 1개일 때만 정확하다.
    """

    def __init__(self, limit: int, window: int):
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()  # def 엔드포인트는 여러 스레드에서 실행된다.
        self._next_cleanup = 0.0

    def hit(self, key: str) -> None:
        """시도 1회를 기록한다. 한도를 넘었으면 429를 낸다."""
        now = time.monotonic()
        with self._lock:
            self._cleanup(now)
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                retry_after = max(1, math.ceil(hits[0] + self.window - now))
                raise AppError(
                    429,
                    "RATE_LIMITED",
                    "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.",
                    {"Retry-After": str(retry_after)},
                )
            hits.append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()

    def _cleanup(self, now: float) -> None:
        """오래된 키가 메모리에 계속 쌓이지 않게 window마다 한 번 지운다."""
        if now < self._next_cleanup:
            return
        self._next_cleanup = now + self.window
        self._hits = {k: h for k, h in self._hits.items() if h and h[-1] > now - self.window}


login_by_ip = RateLimiter(limit=20, window=5 * 60)
login_by_ip_email = RateLimiter(limit=5, window=5 * 60)
signup_by_ip = RateLimiter(limit=5, window=60 * 60)
invite_by_ip = RateLimiter(limit=30, window=5 * 60)

ALL = (login_by_ip, login_by_ip_email, signup_by_ip, invite_by_ip)
