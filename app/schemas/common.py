import re
import unicodedata
from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator

MIN_DATE = date(1900, 1, 1)


def nfc(value: str) -> str:
    """맥/iOS는 한글을 자모로 풀어(NFD) 보낼 수 있어 완성형(NFC)으로 통일한다."""
    if "\x00" in value:
        raise ValueError("쓸 수 없는 문자가 있습니다.")  # PostgreSQL은 NUL 문자를 저장하지 못한다.
    return unicodedata.normalize("NFC", value)


def _require_iso_date(value: object) -> object:
    # Pydantic은 "1767225600" 같은 숫자도 날짜로 받으므로 형식을 먼저 확인한다.
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("YYYY-MM-DD 형식이어야 합니다.")
    return value


def _not_future(value: date) -> date:
    # 가장 빠른 시간대(UTC+14)의 오늘은 UTC로 내일일 수 있다.
    if not MIN_DATE <= value <= datetime.now(UTC).date() + timedelta(days=1):
        raise ValueError("1900-01-01부터 오늘까지만 쓸 수 있습니다.")
    return value


# 클라이언트가 보내는 사용자 현지 날짜
PastDate = Annotated[date, BeforeValidator(_require_iso_date), AfterValidator(_not_future)]
# DB에서 꺼낸 시각에 UTC 표시를 붙여 JSON이 Z로 끝나게 한다.
UtcDatetime = Annotated[datetime, AfterValidator(lambda v: v.replace(tzinfo=UTC))]
