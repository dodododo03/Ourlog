# Vercel + Neon 배포 순서

무료 요금제만 쓴다. 카드 등록이나 유료 플랜을 권하는 화면이 나오면 진행하지 않는다.
비밀번호와 주소는 Vercel 환경 변수와 이 PC의 `.env`에만 넣는다.

## 1. 계정과 프로젝트

1. https://vercel.com 에서 GitHub 계정으로 **Hobby(무료)** 에 가입한다.
2. **아직 저장소를 가져오지 않는다.** 환경 변수가 없는 첫 배포는 API가 실패한다.

## 2. Neon DB

1. https://neon.com 에서 **Free** 로 가입하고 프로젝트를 만든다.
   - Region: **AWS Asia Pacific (Singapore)**. 나중에 바꿀 수 없다. Vercel 함수도 싱가포르(`sin1`)에서 돈다.
   - Postgres 17, 이름은 `ourlog`
2. **Connect** 창에서 주소 두 개를 복사한다.
   - Connection pooling **켬**(호스트에 `-pooler` 있음) → `DATABASE_URL`
   - Connection pooling **끔** → `DATABASE_URL_UNPOOLED`

## 3. 표 만들기

이 PC의 `.env`를 바꾸지 않고, 이 PowerShell 창에서만 운영 DB를 가리키게 한다.
`Read-Host`에 붙여넣으므로 명령 기록에 비밀번호가 남지 않는다.

```powershell
$env:DATABASE_URL_UNPOOLED = Read-Host "direct 주소"
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m alembic current
Remove-Item Env:DATABASE_URL_UNPOOLED
```

가장 최근 번호 뒤에 `(head)`가 나오면 된다. 앱은 표를 자동으로 바꾸지 않으므로, 마이그레이션이 늘어날 때마다 새 코드를 배포하기 전에 이 명령을 실행한다.

## 4. Vercel 프로젝트

1. `vercel-neon` 브랜치를 `main`에 합치고 GitHub에 올린다. Vercel은 `main`을 운영으로 배포하므로, 합치기 전에 가져오면 예전 MariaDB 코드가 배포된다.
2. Vercel의 **Add New → Project** 에서 `Ourlog` 저장소를 고른다.
   - Root Directory와 빌드 설정은 그대로 둔다. `vercel.json`에 들어 있다.
3. **Environment Variables** 에 아래 값을 넣는다. 환경은 **Production만** 고른다. Preview에 넣으면 시험 배포가 실제 일기를 건드린다.

   | 이름 | 값 |
   |---|---|
   | `DATABASE_URL` | Neon의 pooled 주소 |
   | `VAPID_PRIVATE_KEY` | 알림 서명 키. 한 번 정하면 바꾸지 않는다 |
   | `CRON_SECRET` | 저녁 알림을 부를 때 쓰는 비밀값 |

   알림 키 두 개는 아래 명령으로 만든다. 첫 줄이 `VAPID_PRIVATE_KEY`, 둘째 줄이 `CRON_SECRET`이다.

   ```powershell
   .venv\Scripts\python -c "import base64, secrets; from cryptography.hazmat.primitives.asymmetric import ec; k = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value; print(base64.urlsafe_b64encode(k.to_bytes(32, 'big')).rstrip(b'=').decode()); print(secrets.token_urlsafe(32))"
   ```

   `DATABASE_URL_UNPOOLED`는 넣지 않는다. 마이그레이션은 이 PC에서 한다.
   `APP_ORIGIN`은 비우면 Vercel의 운영 주소를 쓴다. 직접 산 도메인을 연결하면 `https://내도메인`으로 넣는다.
4. **Deploy** 를 누른다. 첫 배포는 화면만 정상이고 사진은 5번을 마쳐야 된다.

## 5. 사진 저장소

1. 프로젝트의 **Storage → Create → Blob** 에서 만든다.
   - Access: **Private**, Region: **Singapore (sin1)**. 둘 다 나중에 바꿀 수 없다.
   - 연결할 환경: **Production만**
2. **Deployments** 에서 가장 최근 배포를 **Redeploy** 한다. 환경 변수는 다시 배포해야 적용된다.

## 6. 확인

1. 운영 주소에서 가입 → 공간 만들기 → 초대 링크 → 시크릿 창에서 다른 계정으로 수락
2. 일기에 사진을 올리고 두 창에서 모두 보이는지 확인
3. 로그아웃한 창에서 사진 주소(`/api/entries/.../photo`)를 열면 `UNAUTHENTICATED`가 나오는지 확인
4. 아이폰에서 사진을 골라 올려 보기
5. 우리 → **우리 기록 내려받기** 로 ZIP이 열리는지 확인

## 운영하면서

- **백업:** Neon 무료 요금제의 복구 기간은 짧다. 한 달에 한 번은 내려받아 둔다.
- **저녁 알림:** 무료 요금제의 예약 작업은 정각이 아니라 저녁 8시에서 9시 사이에 한 번 돈다. 시각은 `vercel.json`의 `crons`에 UTC로 적는다.
- **DB가 깨어날 때:** 5분 넘게 안 쓰면 DB가 잠들어 첫 화면이 몇 초 늦을 수 있다.
- **비밀번호 재설정:** 3번처럼 `$env:DATABASE_URL`에 pooled 주소를 넣고 `python -m app.cli reset-password 이메일`을 실행한 뒤 변수를 지운다.
- **검색어:** 지금 화면에는 검색이 없다. 화면에 넣게 되면 검색어가 Vercel 요청 기록에 남지 않도록 POST로 바꾼다.
- **사진 용량:** 무료 1GB, 300KB면 약 3,000장이다. 한도를 넘으면 요금 대신 사진이 잠시 막힌다.
