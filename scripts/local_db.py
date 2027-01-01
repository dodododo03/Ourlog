"""이 PC의 개발용 PostgreSQL을 켜고 끈다: python scripts/local_db.py start | stop | status"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ["LOCALAPPDATA"]) / "OurLog"
PG_CTL = ROOT / "pgsql" / "bin" / "pg_ctl.exe"


def run(*args: str | Path) -> int:
    # 창을 따로 두어 터미널에서 Ctrl+C를 눌러도 DB가 함께 꺼지지 않게 한다.
    return subprocess.run(
        [PG_CTL, "-D", ROOT / "pgdata", *args],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).returncode


def main() -> int:
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    if action not in ("start", "stop", "status"):
        print(__doc__)
        return 2
    if not PG_CTL.exists():
        print(f"PostgreSQL이 없습니다: {PG_CTL}")
        return 1
    if action == "stop":
        run("-m", "fast", "-w", "stop")
    elif action == "start" and run("status") != 0:
        run("-l", ROOT / "postgres.log", "-w", "start")
    running = run("status") == 0
    print("켜져 있습니다." if running else "꺼져 있습니다.")
    return 0 if action == "status" or running == (action == "start") else 1


if __name__ == "__main__":
    sys.exit(main())
