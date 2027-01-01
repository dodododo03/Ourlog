import hashlib
import random

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.errors import AppError

# 한 문장 안에서 행을 잠그고 세기 때문에 동시에 요청해도 한도를 넘지 않는다.
# 서버마다 시계가 다를 수 있어 DB 시계를 쓴다. 한도를 넘으면 아무 행도 돌려주지 않는다.
_HIT = text("""
INSERT INTO rate_limits AS r (key, hits, expires_at)
VALUES (:key, ARRAY[clock_timestamp()], clock_timestamp() + make_interval(secs => :window))
ON CONFLICT (key) DO UPDATE SET
  hits = array_append(
    ARRAY(SELECT h FROM unnest(r.hits) h
          WHERE h > clock_timestamp() - make_interval(secs => :window)),
    clock_timestamp()),
  expires_at = clock_timestamp() + make_interval(secs => :window)
WHERE (SELECT count(*) FROM unnest(r.hits) h
       WHERE h > clock_timestamp() - make_interval(secs => :window)) < :limit
RETURNING 1
""")
_RETRY_AFTER = text("""
SELECT ceil(extract(epoch FROM min(h) + make_interval(secs => :window) - clock_timestamp()))
FROM rate_limits, unnest(hits) h
WHERE key = :key AND h > clock_timestamp() - make_interval(secs => :window)
""")
_CLEAN = text("""
DELETE FROM rate_limits WHERE key IN (
  SELECT key FROM rate_limits WHERE expires_at < clock_timestamp()
  LIMIT 1000 FOR UPDATE SKIP LOCKED)
""")


class RateLimiter:
    """최근 window초 동안의 시도 횟수를 DB에서 센다."""

    def __init__(self, name: str, limit: int, window: int):
        self.name = name
        self.limit = limit
        self.window = window

    def _key(self, key: str) -> bytes:
        return hashlib.sha256(f"{self.name}|{key}".encode()).digest()

    def hit(self, db: Session, key: str) -> None:
        """시도 1회를 기록한다. 한도를 넘었으면 429를 낸다.

        뒤의 작업이 실패해도 횟수는 남아야 하므로 바로 커밋한다.
        """
        params = {"key": self._key(key), "window": self.window}
        allowed = db.scalar(_HIT, {**params, "limit": self.limit})
        retry_after = None if allowed else db.scalar(_RETRY_AFTER, params)
        db.commit()
        if random.random() < 0.02:  # 오래된 기록이 계속 쌓이지 않게 가끔 지운다.
            db.execute(_CLEAN)
            db.commit()
        if not allowed:
            raise AppError(
                429,
                "RATE_LIMITED",
                "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.",
                {"Retry-After": str(max(1, int(retry_after or 1)))},
            )

    def reset(self, db: Session, key: str) -> None:
        db.execute(text("DELETE FROM rate_limits WHERE key = :key"), {"key": self._key(key)})
        db.commit()


login_by_ip = RateLimiter("login-ip", limit=20, window=5 * 60)
login_by_ip_email = RateLimiter("login-ip-email", limit=5, window=5 * 60)
signup_by_ip = RateLimiter("signup-ip", limit=5, window=60 * 60)
invite_by_ip = RateLimiter("invite-ip", limit=30, window=5 * 60)
