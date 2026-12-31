import unicodedata
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator


def nfc(value: str) -> str:
    """맥/iOS는 한글을 자모로 풀어(NFD) 보낼 수 있어 완성형(NFC)으로 통일한다."""
    return unicodedata.normalize("NFC", value)


# DB에서 꺼낸 시각에 UTC 표시를 붙여 JSON이 Z로 끝나게 한다.
UtcDatetime = Annotated[datetime, AfterValidator(lambda v: v.replace(tzinfo=UTC))]
