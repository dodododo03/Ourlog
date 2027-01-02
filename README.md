# OurLog

두 사람이 함께 쓰는 커플 다이어리다. API 서버와 화면(`frontend/`)이 함께 있다. 기분만 골라도 일기가 저장된다.

- FastAPI, Pydantic v2, SQLAlchemy 2.0(동기) + psycopg 3, Alembic, Pillow, pytest
- PostgreSQL 17 (운영은 Neon), 사진은 Vercel Blob
- 화면: React 19, TypeScript, Vite
- 화면을 만들 때 볼 문서: [API.md](API.md)

## 처음 실행하기

Python 3.12 이상과 PostgreSQL 17이 필요하다. 명령은 모두 이 폴더의 PowerShell에서 실행한다.

1. PostgreSQL에 `ourlog`와 `ourlog_test` DB를 만든다. 개발 PC에는 `%LOCALAPPDATA%\OurLog`에 준비돼 있고 아래 명령으로 켠다. PC를 다시 켠 뒤에도 한 번 실행한다.

   ```powershell
   python scripts/local_db.py start
   ```

2. 패키지를 설치하고 설정 파일을 만든다. `.env`가 이미 있으면 복사하지 않는다.

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   Copy-Item .env.example .env
   ```

3. `.env`를 열어 DB 주소와 `PHOTO_DIR`을 채운다.

4. 테이블을 만들고 서버를 켠다.

   ```powershell
   .venv\Scripts\python -m alembic upgrade head
   .venv\Scripts\python -m uvicorn app.main:app --reload
   ```

http://localhost:8000 을 열면 화면이, http://localhost:8000/docs 를 열면 API를 눌러 볼 수 있는 문서가 나온다. 서버가 안내하는 `127.0.0.1:8000`으로 열어도 `localhost`로 이동한다. 아직 화면을 빌드하지 않았다면 첫 주소도 문서로 이동한다. 다음부터는 마지막 명령만 실행하면 된다. 끄려면 Ctrl+C를 누른다.

## 화면

서버는 빌드한 결과인 `frontend/dist`를 같은 주소에서 보여준다. 이 폴더는 커밋하지 않으므로, 새로 내려받았거나 화면 코드를 고쳤다면 다시 빌드한다. [Node.js](https://nodejs.org) 22 이상이 필요하고, 서버는 다시 켜지 않아도 된다.

```powershell
cd frontend
npm ci
npm run build
```

고치면서 바로 보려면 API 서버를 켜 둔 채 `npm run dev`를 실행하고 http://localhost:5173 을 연다.

- **데모:** 로그인 화면의 "데모로 둘러보기"는 서버에 아무것도 보내지 않고 그 브라우저의 `localStorage`만 쓴다. `src/lib/demo.ts`가 API와 같은 모양으로 응답하므로 화면 코드는 하나다. API 응답을 바꾸면 이 파일도 맞춘다.
- **아직 없는 것:** 비밀번호 찾기, 이용약관과 개인정보 안내문.
- **알림:** 우리 > 설정에서 기기마다 켠다. 저녁 알림은 Vercel 예약 작업이 `/api/cron/reminders`를 하루 한 번 부를 때 나간다. 아이폰은 홈 화면에 추가한 앱에서만 받을 수 있다.

## 환경 변수

| 이름 | 설명 |
|---|---|
| `DATABASE_URL` | 앱이 쓰는 DB. Neon에서는 pooled 주소 |
| `DATABASE_URL_UNPOOLED` | 마이그레이션이 쓰는 direct 주소 |
| `TEST_DATABASE_URL` | 테스트가 비우는 DB. 이름이 `ourlog_test`가 아니거나 실제 DB와 같으면 테스트가 멈춘다 |
| `PHOTO_STORAGE` | `local`(폴더) 또는 `blob`(Vercel Blob private). Vercel에서는 `blob`이 기본값이다 |
| `APP_ORIGIN` | 서비스 주소. 상태를 바꾸는 요청은 이 주소와 `CORS_ORIGINS`에서만 받는다 |
| `CORS_ORIGINS` | 개발용 프론트 주소. 쉼표로 구분하고 운영에서는 비운다 |
| `PHOTO_DIR` | 사진을 저장할 폴더(절대 경로). 웹에 공개되는 폴더나 OneDrive 안에 두지 않는다 |
| `VAPID_PRIVATE_KEY` | 알림 서명 키. 비우면 알림을 보내지 않는다. 바꾸면 모든 기기에서 알림을 다시 켜야 한다 |
| `CRON_SECRET` | 예약 작업을 부를 때 쓰는 비밀값. 비우면 저녁 알림이 실행되지 않는다 |
| `COOKIE_SECURE` | 기본값 `true`. 로컬 http 개발에서만 `false` |

`.env`는 커밋하지 않는다. 새 변수를 추가하면 `.env.example`에도 이름을 적는다.

## 테스트

```powershell
.venv\Scripts\python -m pytest
```

실제 PostgreSQL의 `ourlog_test`에서 돌아가며, 매번 그 안의 데이터를 지운다. 사진은 임시 폴더와 가짜 Blob을 쓴다. 같은 DB를 쓰므로 동시에 두 번 실행하지 않는다.

## 비밀번호 재설정

사용자가 비밀번호를 잊으면 관리자가 서버에서 실행한다. 새 비밀번호는 화면에 보이지 않게 입력받고, 그 사용자의 모든 기기가 로그아웃된다.

```powershell
.venv\Scripts\python -m app.cli reset-password user@example.com
```

## 남은 사진 정리

일기를 지울 때 사진 파일 삭제가 실패하면 파일이 남을 수 있다. 먼저 개수를 확인하고, 출력된 DB와 저장소가 맞으면 `--delete`를 붙인다.

```powershell
.venv\Scripts\python -m app.cli clean-photos
.venv\Scripts\python -m app.cli clean-photos --delete
```

## 폴더 구조

```
app/
  main.py          앱 생성, 미들웨어와 라우터 등록
  config.py        환경 변수
  database.py      DB 연결
  dependencies.py  DB 세션, 로그인한 사용자
  security.py      비밀번호 해시, 세션 토큰, Origin 검사, 요청 크기 제한
  rate_limit.py    요청 횟수 제한
  errors.py        공통 에러 형식
  cli.py           관리자 명령
  storage.py       사진 저장소(폴더 또는 Vercel Blob)
  frontend.py      빌드한 화면 보여주기
  models/ schemas/ services/ routers/
api/index.py       Vercel이 실행하는 입구
migrations/
tests/
frontend/src/
  lib/             API 요청, 로그인 상태, 데모
  components/ pages/
```

## 설계 이유

| 선택 | 이유 |
|---|---|
| JWT 대신 DB 세션 | 로그아웃과 비밀번호 재설정이 즉시 적용된다 |
| 토큰은 SHA-256, 비밀번호는 Argon2id | 토큰은 추측할 수 없는 난수라 빠른 해시로 충분하고, 비밀번호는 추측하기 쉬워 느린 해시가 필요하다 |
| `version` 비교 | 폰과 컴퓨터에서 같이 써도 한쪽 글이 조용히 사라지지 않는다 |
| `request_id` | 응답이 끊겨 다시 보내도 일기가 두 개 생기지 않는다 |
| 쓰기 전에 `couples` 행 잠금 | 한 공간의 쓰기를 차례대로 처리한다. 동시에 수락해도 두 명을 넘지 않고, 교착도 생기지 않는다 |
| `couple_members`의 자리 번호(1, 2) | 코드에 실수가 있어도 DB가 세 번째 사람을 거부한다 |
| 사진 재인코딩 | 위치 정보가 지워지고, 사진인 척하는 파일이 저장되지 않는다 |
| 나가면 공간을 닫고 각자 쓴 것만 보관 | 헤어진 뒤 상대가 내 글을 계속 보지 못하고, 내 기록은 남는다 |
| 격리 수준 READ COMMITTED | 충돌 후 다시 읽을 때 최신 일기가 보여야 한다 |
| 횟수 제한을 DB에 저장 | Vercel은 서버가 여러 개 뜨거나 사라져 메모리에 센 횟수가 맞지 않는다 |
| 사진을 서버가 대신 읽어 전달 | 볼 때마다 로그인과 공간 권한을 확인하고, 저장소 주소를 알리지 않는다 |
| 백업 ZIP을 브라우저에서 만듦 | Vercel 응답은 4.5MB까지라 한 번에 묶어 보낼 수 없다 |

## 배포

Vercel + Neon 순서는 [DEPLOY.md](DEPLOY.md)에 있다. Vercel에서는 화면을 CDN이, `/api`를 `api/index.py`가 맡고 둘의 주소가 같다.

- 실제 사용자를 더 받으려면 이용약관과 개인정보 안내문을 만들어 가입 화면에 연결한다.

## Docker Compose

`compose.yaml`은 로컬 개발용 PostgreSQL만 띄운다. **개발 PC에 Docker가 없어 실제로 실행해 검증하지 못했다.** `.env`에 `POSTGRES_PASSWORD`를 채우고 `docker compose up -d`를 실행한다.
