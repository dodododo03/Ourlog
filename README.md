# 다이어리 백엔드

FastAPI + MariaDB로 만드는 다이어리 웹앱 API. 현재 인증과 일기 기능(3단계)까지 구현했다.

## 실행

Python 3.12 이상과 MariaDB 12.3이 필요하다.

1. 관리자 계정으로 DB와 전용 계정을 한 번만 만든다.

   ```sql
   CREATE DATABASE diary CHARACTER SET utf8mb4 COLLATE utf8mb4_uca1400_ai_ci;
   CREATE DATABASE diary_test CHARACTER SET utf8mb4 COLLATE utf8mb4_uca1400_ai_ci;
   CREATE USER 'diary_app'@'localhost' IDENTIFIED BY '비밀번호';
   GRANT ALL PRIVILEGES ON `diary`.* TO 'diary_app'@'localhost';
   GRANT ALL PRIVILEGES ON `diary\_test`.* TO 'diary_app'@'localhost';
   ```

2. `.env.example`을 `.env`로 복사하고 `DB_PASSWORD`를 채운다.
3. PowerShell에서 실행한다.

   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python -m alembic upgrade head
   .venv\Scripts\python -m uvicorn app.main:app --reload
   ```

API 문서는 http://localhost:8000/docs 에서 본다. `127.0.0.1`로 열면 Origin이 달라 POST가 403이 된다.

요청 횟수 제한을 메모리에 저장하므로 서버 프로세스는 1개만 띄운다(`--workers`를 늘리지 않는다).

## 테스트

```powershell
.venv\Scripts\python -m pytest
```

`diary_test` DB의 데이터를 지우면서 돌아간다. 연결된 DB가 `diary_test`가 아니면 바로 중단된다.

## 비밀번호 재설정

```powershell
.venv\Scripts\python -m app.cli reset-password user@example.com
```

새 비밀번호를 입력하면 그 사용자의 모든 세션이 지워진다.

## Docker Compose

`compose.yaml`은 MariaDB만 띄운다. **개발 PC에 Docker가 없어 실제로 실행해 검증하지 못했다.**
