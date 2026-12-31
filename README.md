# 다이어리 백엔드

다이어리를 꾸준히 쓰기 어려워하는 사람을 위한 웹앱의 API 서버다. 기분만 골라도 그날 일기가 저장된다.

- FastAPI, Pydantic v2, SQLAlchemy 2.0(동기) + PyMySQL, Alembic, pytest
- MariaDB 12.3 (InnoDB, utf8mb4)
- 화면을 만들 때 볼 문서: [API.md](API.md)

## 처음 실행하기

Python 3.12 이상과 MariaDB 12.3이 필요하다. 명령은 모두 이 폴더의 PowerShell에서 실행한다.

1. MariaDB에 관리자 계정으로 접속해 DB와 전용 계정을 한 번만 만든다. `비밀번호`는 바꿔 넣는다.

   ```sql
   CREATE DATABASE diary CHARACTER SET utf8mb4 COLLATE utf8mb4_uca1400_ai_ci;
   CREATE DATABASE diary_test CHARACTER SET utf8mb4 COLLATE utf8mb4_uca1400_ai_ci;
   CREATE USER 'diary_app'@'localhost' IDENTIFIED BY '비밀번호';
   GRANT ALL PRIVILEGES ON `diary`.* TO 'diary_app'@'localhost';
   GRANT ALL PRIVILEGES ON `diary\_test`.* TO 'diary_app'@'localhost';
   ```

2. 패키지를 설치하고 설정 파일을 만든다.

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

3. `.env`를 열어 `DB_PASSWORD`를 채우고, `DB_PORT`가 내 MariaDB 포트와 같은지 확인한다.

4. 테이블을 만들고 서버를 켠다.

   ```powershell
   .venv\Scripts\python -m alembic upgrade head
   .venv\Scripts\python -m uvicorn app.main:app --reload
   ```

http://localhost:8000 을 열면 API를 눌러 볼 수 있는 문서 화면이 나온다. 다음부터는 마지막 명령만 실행하면 된다. 끄려면 Ctrl+C를 누른다.

## 환경 변수

| 이름 | 설명 |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME` | MariaDB 접속 정보 |
| `DB_USER`, `DB_PASSWORD` | 전용 계정. `root`를 넣으면 서버가 켜지지 않는다 |
| `APP_ORIGIN` | 서비스 주소. 상태를 바꾸는 요청은 이 주소와 `CORS_ORIGINS`에서만 받는다 |
| `CORS_ORIGINS` | 개발용 프론트 주소. 쉼표로 구분하고 운영에서는 비운다 |
| `COOKIE_SECURE` | 기본값 `true`. 로컬 http 개발에서만 `false` |

`.env`는 커밋하지 않는다. 새 변수를 추가하면 `.env.example`에도 이름을 적는다.

## 테스트

```powershell
.venv\Scripts\python -m pytest
```

실제 MariaDB의 `diary_test`에서 돌아가며, 매번 그 안의 데이터를 지운다. 연결된 DB가 `diary_test`가 아니면 바로 중단된다. 같은 DB를 쓰므로 동시에 두 번 실행하지 않는다.

## 비밀번호 재설정

사용자가 비밀번호를 잊으면 관리자가 서버에서 실행한다. 새 비밀번호는 화면에 보이지 않게 입력받고, 그 사용자의 모든 기기가 로그아웃된다.

```powershell
.venv\Scripts\python -m app.cli reset-password user@example.com
```

## 폴더 구조

```
app/
  main.py          앱 생성, 미들웨어와 라우터 등록
  config.py        환경 변수
  database.py      DB 연결
  dependencies.py  DB 세션, 로그인한 사용자
  security.py      비밀번호 해시, 세션 토큰, Origin 검사
  rate_limit.py    요청 횟수 제한
  errors.py        공통 에러 형식
  cli.py           관리자 명령
  models/ schemas/ services/ routers/
migrations/        테이블당 하나씩 나눈 마이그레이션
tests/
```

## 설계 이유

| 선택 | 이유 |
|---|---|
| JWT 대신 DB 세션 | 로그아웃과 비밀번호 재설정이 즉시 적용된다 |
| 토큰은 SHA-256, 비밀번호는 Argon2id | 토큰은 추측할 수 없는 난수라 빠른 해시로 충분하고, 비밀번호는 추측하기 쉬워 느린 해시가 필요하다 |
| `version` 비교 | 폰과 컴퓨터에서 같이 써도 한쪽 글이 조용히 사라지지 않는다 |
| 쓰기 전에 `users` 행 잠금 | 같은 날짜의 생성과 삭제가 겹치면 교착이 생긴다. 한 사용자의 쓰기만 차례대로 처리해 막는다 |
| 격리 수준 READ COMMITTED | 충돌 후 다시 읽을 때 최신 일기가 보여야 한다 |
| `uca1400_ai_ci` 콜레이션 | 옛 콜레이션은 서로 다른 이모지를 같은 글자로 취급해 검색이 틀린다 |

## 운영할 때

- HTTPS로만 서비스하고 `COOKIE_SECURE=true`, `APP_ORIGIN=https://실제도메인`, `CORS_ORIGINS=`(빈 값)로 둔다.
- 서버 프로세스는 1개만 띄운다. 요청 횟수를 메모리에 저장하므로 `--workers`를 늘리면 제한이 느슨해진다. 늘려야 하면 저장소를 Redis 등으로 옮긴다. 서버를 다시 켜면 횟수는 초기화된다.
- nginx 같은 프록시 뒤에 두면 `X-Forwarded-For`를 넘겨야 한다. 그러지 않으면 모든 사용자가 같은 IP로 보여 횟수 제한을 함께 쓴다. uvicorn은 기본으로 `127.0.0.1`에서 온 이 헤더만 믿으므로, 프록시가 다른 주소에 있으면 `--forwarded-allow-ips`로 지정한다.
- 검색어도 일기 내용의 일부다. 앱은 접근 로그에서 `?` 뒤를 지우지만, 프록시 로그는 따로 설정해야 한다.
- 화면을 같은 도메인에 붙이면 `app/main.py`의 `/` → `/docs` 이동을 지운다.

## Docker Compose

`compose.yaml`은 로컬 개발용 MariaDB만 띄운다. **개발 PC에 Docker가 없어 실제로 실행해 검증하지 못했다.**

사용하려면 `.env`에 `DB_PASSWORD`와 `MARIADB_ROOT_PASSWORD`를 채우고 `docker compose up -d`를 실행한다. DB와 계정은 자동으로 만들어지므로 "처음 실행하기"의 1번은 건너뛴다. 이미 `DB_PORT`를 쓰는 MariaDB가 있으면 포트를 바꾼다.
