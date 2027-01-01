"""관리자용 명령. 서버에서 실행한다: python -m app.cli --help"""

import argparse
import getpass
import sys
from datetime import UTC, datetime, timedelta

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Entry
from app.schemas.auth import NewPassword
from app.services import auth as auth_service
from app.storage import get_storage


def reset_password(email: str) -> int:
    # 인자로 받으면 셸 기록에 남으므로 숨김 입력으로 받는다.
    password = getpass.getpass("새 비밀번호: ")
    if password != getpass.getpass("새 비밀번호 확인: "):
        print("두 비밀번호가 다릅니다.", file=sys.stderr)
        return 1
    try:
        TypeAdapter(NewPassword).validate_python(password)
    except ValidationError:
        print("비밀번호는 8자 이상 128자 이하여야 합니다.", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        if not auth_service.reset_password(db, email.strip().lower(), password):
            print("가입되지 않은 이메일입니다.", file=sys.stderr)
            return 1
    print("비밀번호를 바꾸고 모든 기기에서 로그아웃시켰습니다.")
    return 0


def clean_photos(delete: bool) -> int:
    """일기와 연결되지 않은 사진 파일을 찾는다. 파일 삭제가 실패했을 때만 생긴다."""
    storage = get_storage()
    # 지금 올리는 중인 사진은 건드리지 않는다.
    files = storage.names_before(datetime.now(UTC) - timedelta(hours=1))
    with SessionLocal() as db:
        used = set(db.scalars(select(Entry.photo_path).where(Entry.photo_path.is_not(None))))
        db_name = db.scalar(select(func.current_database()))
    orphans = [name for name in files if name not in used]
    print(f"DB {db_name}, 일기 사진 {len(used)}장, 저장소 {storage.label}")
    print(f"오래된 파일 {len(files)}개 중 일기와 연결되지 않은 파일 {len(orphans)}개")
    if not delete:
        print("DB와 저장소가 맞는지 확인한 뒤 --delete를 붙이면 지웁니다.")
        return 0
    for name in orphans:
        storage.delete(name)
    print("지웠습니다.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    reset = commands.add_parser("reset-password", help="비밀번호 재설정")
    reset.add_argument("email")
    clean = commands.add_parser("clean-photos", help="일기와 연결되지 않은 사진 파일 찾기")
    clean.add_argument("--delete", action="store_true", help="찾은 파일을 실제로 삭제")
    args = parser.parse_args(argv)
    if args.command == "clean-photos":
        return clean_photos(args.delete)
    return reset_password(args.email)


if __name__ == "__main__":
    sys.exit(main())
