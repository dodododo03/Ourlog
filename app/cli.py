"""관리자용 명령. 서버에서 실행한다: python -m app.cli reset-password <이메일>"""

import argparse
import getpass
import sys

from pydantic import TypeAdapter, ValidationError

from app.database import SessionLocal
from app.schemas.auth import NewPassword
from app.services import auth as auth_service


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    reset = commands.add_parser("reset-password", help="비밀번호 재설정")
    reset.add_argument("email")
    args = parser.parse_args(argv)
    return reset_password(args.email)


if __name__ == "__main__":
    sys.exit(main())
