# OurLog API 문서

커플 다이어리 화면(프론트엔드)을 만드는 사람 또는 AI를 위한 문서다. 이 문서만 보고 화면을 연결할 수 있다. 이 문서대로 연결한 화면이 `frontend/`에 있다.

**서비스 목표:** 두 사람이 폰과 컴퓨터에서 쉽게 함께 쓴다. **기분만 골라도 일기가 저장되어야 한다.** 제목, 본문, 사진은 언제나 선택이다.

## 꼭 지킬 것

1. 모든 요청에 `credentials: "include"`를 넣는다. 빠지면 로그인이 유지되지 않는다.
2. 날짜는 **사용자 현지 날짜**로 보낸다. `toISOString()`은 UTC라서 한국에서는 오전 9시 전에 어제 날짜가 나온다.
3. 새 일기의 `request_id`는 작성 화면을 열 때 한 번 만들고, **저장에 성공할 때까지 같은 값**을 쓴다. 그래야 다시 보내도 일기가 두 개 생기지 않는다.
4. 수정할 때는 마지막으로 받은 `version`을 보낸다. 409가 오면 사용자에게 묻지 않고 덮어쓰지 않는다.
5. `mood`는 영문 코드로 보낸다. 한글 이름과 아이콘은 화면에서 붙인다.
6. 제목, 본문, 닉네임은 일반 텍스트다. `innerHTML`로 넣지 않는다.
7. 화면 프로젝트에 딸린 Express/tRPC 서버와 Manus 로그인은 쓰지 않는다. 이 API만 쓴다.

없는 기능: 소셜 로그인, 비밀번호 찾기·변경, 회원 탈퇴, 프로필 사진, 댓글, 공유 링크, 실시간 동기화.

## 1. 접속

| 환경 | 방법 |
|---|---|
| 운영 | 화면과 API가 같은 도메인이다. `/api/...` 상대 경로로 요청한다. |
| 로컬 개발 | API 주소는 `http://localhost:8000`이다. 화면은 `http://localhost:5173` 또는 `http://localhost:3000`에서 띄운다. |

- 다른 포트를 쓰려면 서버 `.env`의 `CORS_ORIGINS`에 그 주소를 추가하고 서버를 다시 시작해야 한다.
- 로컬에서는 화면도 API도 `localhost`로 연다. `127.0.0.1`과 섞으면 쿠키가 전송되지 않는다.
- 주소 끝에 `/`를 붙이지 않는다.
- 요청과 응답 본문은 JSON이다. 사진 업로드만 `multipart/form-data`다. 204 응답에는 본문이 없다.

## 2. 쿠키 인증

- 가입하거나 로그인하면 서버가 `diary_session` 쿠키를 준다. 유효 기간은 로그인한 때부터 30일이고, 사용해도 늘어나지 않는다.
- 쿠키는 HttpOnly라서 자바스크립트로 읽을 수 없다. 토큰을 따로 저장하거나 `Authorization` 헤더를 만들지 않는다.
- 상태를 바꾸는 요청(POST, PUT, PATCH, DELETE)은 서버가 `Origin` 헤더를 검사한다. 브라우저가 자동으로 붙이므로 직접 넣지 않는다.

### 요청 함수

그대로 가져다 쓸 수 있다.

```js
const API_BASE = ""; // 운영은 빈 문자열, 로컬 개발은 "http://localhost:8000"

class ApiError extends Error {
  constructor(status, body, retryAfter) {
    super(body?.error?.message ?? "요청을 처리하지 못했습니다.");
    this.status = status;
    this.code = body?.error?.code ?? "UNKNOWN";
    this.details = body?.error?.details ?? []; // 422일 때 필드별 오류
    this.current = body?.current ?? null; // 409일 때 서버에 있는 최신 일기
    this.retryAfter = retryAfter; // 429일 때 기다릴 초
  }
}

async function api(method, path, body) {
  const options = { method, credentials: "include" };
  if (body instanceof FormData) {
    options.body = body; // Content-Type은 브라우저가 정한다. 직접 넣으면 업로드가 깨진다.
  } else if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const res = await fetch(API_BASE + path, options); // 네트워크가 끊기면 TypeError
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(res.status, data, Number(res.headers.get("Retry-After")) || null);
  }
  return data;
}

// 사용자 현지 날짜를 YYYY-MM-DD로 만든다.
function localDate(d = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
```

## 3. 에러

모든 에러는 같은 형식이다. 화면 분기는 `message`가 아니라 `code`로 한다.

```json
{ "error": { "code": "INVALID_CREDENTIALS", "message": "이메일 또는 비밀번호가 올바르지 않습니다." } }
```

| 상태 | code | 언제 | 화면에서 할 일 |
|---|---|---|---|
| 401 | `UNAUTHENTICATED` | 로그인하지 않았거나 세션이 만료됨 | 쓰던 내용을 보관하고 로그인 화면으로 |
| 401 | `INVALID_CREDENTIALS` | 로그인 실패 | `message` 표시. 무엇이 틀렸는지는 알 수 없다 |
| 403 | `NO_COUPLE` | 공간 없이 일기 API를 부름 | 공간 만들기 화면으로 |
| 403 | `NOT_AUTHOR` | 상대의 일기를 바꾸려 함 | 수정·삭제 버튼은 `author.is_me`일 때만 보여준다 |
| 403 | `ORIGIN_NOT_ALLOWED` | 허용되지 않은 주소에서 요청 | 개발 설정 문제. 1번의 주소를 확인 |
| 404 | `NO_COUPLE` | `/api/couple`을 불렀는데 공간이 없음 | 에러가 아니라 공간 만들기 화면을 보여준다 |
| 404 | `ENTRY_NOT_FOUND` | 일기가 없거나 볼 수 없음 | "기록을 찾지 못했어요" |
| 404 | `PHOTO_NOT_FOUND` | 사진이 없음 | 사진 자리를 비운다 |
| 404 / 405 | `NOT_FOUND` / `METHOD_NOT_ALLOWED` | 주소나 메서드가 틀림 | 코드를 확인 |
| 409 | `EMAIL_TAKEN` | 이미 가입된 이메일 | `message` 표시, 로그인 안내 |
| 409 | `ALREADY_IN_COUPLE` | 이미 공간에 속해 있음 | [4. 커플 공간](#4-커플-공간) |
| 409 | `COUPLE_FULL` | 이미 두 사람임 | 초대 버튼을 숨긴다 |
| 409 | `VERSION_CONFLICT` | 다른 기기에서 일기를 먼저 고침 | [7. 409 처리](#7-409-처리) |
| 409 | `REQUEST_ID_REUSED` | 이미 저장된 요청인데 내용이 다름 | [7. 409 처리](#7-409-처리) |
| 410 | `INVITE_INVALID` | 초대가 만료됐거나 이미 쓰였거나 없음 | 새 초대를 받으라고 안내 |
| 413 | `PHOTO_TOO_LARGE` | 사진이 4MB를 넘음 | 올리기 전에 브라우저에서 줄인다 |
| 413 | `BODY_TOO_LARGE` | 요청 본문이 너무 큼 | 정상적인 화면에서는 생기지 않는다 |
| 415 | `PHOTO_INVALID` | JPG, PNG, WebP가 아니거나 깨진 사진 | `message` 표시 |
| 503 | `DB_UNAVAILABLE` | 쉬던 DB가 깨어나는 중이거나 연결이 끊김 | `message` 표시, 잠시 후 다시 시도 |
| 503 | `PHOTO_UNAVAILABLE` | 사진 저장소에 연결하지 못함 | `message` 표시. 글은 이미 저장돼 있다 |
| 422 | `VALIDATION_ERROR` | 입력 형식이 틀림 | `details`로 필드별 표시 |
| 429 | `RATE_LIMITED` | 요청이 너무 많음 | `Retry-After` 헤더의 초만큼 버튼을 막는다 |
| 500 | `INTERNAL_ERROR` | 서버 오류 | 쓰던 내용을 지우지 말고 다시 시도 버튼 표시 |

화면과 API의 포트가 다르면 500은 브라우저에서 CORS 오류(`TypeError`)로 보일 수 있다. 이때는 서버 로그를 먼저 확인한다.

`VALIDATION_ERROR`에는 `details`가 있다. 그 안의 `message`는 영어일 수 있으므로 `field`와 `type`을 보고 한국어 문구를 직접 만든다.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "입력값을 확인해 주세요.",
    "details": [
      { "field": "password", "type": "string_too_short", "message": "String should have at least 8 characters" }
    ]
  }
}
```

### 인증 API

| 요청 | 본문 | 응답 |
|---|---|---|
| POST `/api/auth/signup` | `email`, `password`(8~128자), `nickname`(1~30자) | 201 사용자 + 쿠키. 바로 로그인된다 |
| POST `/api/auth/login` | `email`, `password` | 200 사용자 + 쿠키 |
| POST `/api/auth/logout` | 없음 | 204. 이 기기에서만 로그아웃된다 |
| GET `/api/auth/me` | 없음 | 200 사용자, 로그인하지 않았으면 401 |
| PATCH `/api/auth/me` | `{ "nickname": "다나" }` (1~30자) | 200 사용자. 이미 쓴 일기의 작성자 이름도 함께 바뀐다 |

```json
{ "id": 1, "email": "dana@example.com", "nickname": "다나", "created_at": "2027-01-01T03:00:00.123456Z" }
```

횟수 제한: 가입은 같은 IP에서 1시간에 5회(실패도 셈), 로그인은 5분 동안 같은 IP와 이메일로 5회, 같은 IP로 20회까지다.

## 4. 커플 공간

일기를 쓰려면 먼저 공간이 있어야 한다. 한 사람은 한 공간에만 속하고, 한 공간에는 두 사람까지 들어간다. 상대가 들어오기 전에 혼자 써도 된다.

```json
{
  "started_on": "2026-05-01",
  "members": [
    { "nickname": "도경", "is_me": true },
    { "nickname": "민준", "is_me": false }
  ]
}
```

- `started_on`은 사귄 날짜이고 없으면 `null`이다. "N일째"는 화면에서 계산한다.
- `members`가 한 명이면 아직 상대가 없는 것이다. 상대 이름 자리에 초대 버튼을 보여준다.

| 요청 | 본문 | 응답 |
|---|---|---|
| POST `/api/couple` | `{ "started_on": "2026-05-01" }` 또는 `{}` | 201 공간 / 409 `ALREADY_IN_COUPLE` |
| GET `/api/couple` | 없음 | 200 공간 / 404 `NO_COUPLE` |
| PATCH `/api/couple` | `{ "started_on": "2026-05-01" }` (`null`이면 지움) | 200 공간. 둘 다 바꿀 수 있다 |
| POST `/api/couple/invites` | 없음 | 201 초대 / 409 `COUPLE_FULL` |
| POST `/api/invites/check` | `{ "token": "..." }` | 200 초대한 사람 / 410. **로그인 없이** 된다 |
| POST `/api/invites/accept` | `{ "token": "..." }` | 200 공간 / 410 / 409 |
| DELETE `/api/couple/members/me` | 없음 | 204. 공간 나가기 |

### 초대

초대를 만들면 토큰을 **한 번만** 받는다. 서버에는 해시만 있어 다시 볼 수 없다.

```json
{ "token": "KzsCVfuyZPLN47ie6Q_Qy8e7NLh7VHUDfFroqaazN6Q", "expires_at": "2027-01-08T03:00:00.123456Z" }
```

초대 확인 응답

```json
{ "inviter_nickname": "도경", "expires_at": "2027-01-08T03:00:00.123456Z" }
```

- 링크는 화면에서 만든다: `` `${location.origin}/invite#${token}` ``. **`?`가 아니라 `#` 뒤에 붙인다.** `#` 뒤는 서버로 전송되지 않아 접근 로그에 남지 않는다. 읽을 때는 `location.hash.slice(1)`이다.
- 초대는 한 번만 쓸 수 있고 7일 뒤 만료된다. 새 초대를 만들면 이전 초대는 바로 무효가 된다.
- 초대받은 사람이 로그인하지 않았으면 토큰을 `sessionStorage`에 잠시 두고, 가입이나 로그인을 마친 뒤 수락하게 한다. 수락하면 지운다.
- 초대 확인과 수락은 합쳐서 같은 IP에서 5분에 30회까지다.

**수락하기 전에 알려야 할 것**

- 초대하는 사람에게: "상대가 들어오면 지금까지 이 공간에 쓴 기록도 함께 보여요."
- 수락하려는데 409 `ALREADY_IN_COUPLE`이면 이미 다른 공간에 있는 것이다. 혼자 쓰던 공간이라면 나간 뒤 다시 수락할 수 있다고 안내한다.

### 나가기

한 명이 나가면 **공간이 닫히고 두 사람 모두** 일기를 볼 수 없게 된다. 각자 자기가 쓴 일기와 사진만 [보관함](#8-보관함)에서 볼 수 있고, 되돌릴 수 없다. 다시 초대해도 빈 공간에서 시작한다. 화면에서 이 내용을 보여주고 한 번 더 확인받는다.

상대가 나갔다면 다음 일기 요청에서 403 `NO_COUPLE`이 온다. 이때 `GET /api/couple`을 다시 불러 화면을 바꾼다.

## 5. 일기

### 일기 형식

```json
{
  "id": "9b2d6c1e-3f4a-4c55-8a51-0d3c1f0e7a11",
  "entry_date": "2027-01-01",
  "mood": "happy",
  "title": "새해 첫날",
  "content": "떡국 먹었다 🍲",
  "photo": {
    "url": "/api/entries/9b2d6c1e-3f4a-4c55-8a51-0d3c1f0e7a11/photo?v=3fa94c10",
    "width": 1600,
    "height": 1200
  },
  "author": { "nickname": "도경", "is_me": true },
  "hearts": { "count": 1, "by_me": false },
  "version": 2,
  "created_at": "2027-01-01T03:00:00.123456Z",
  "updated_at": "2027-01-01T04:10:00.654321Z"
}
```

- `title`, `content`, `photo`는 없으면 `null`이다. 셋 다 없는 일기도 정상이므로 기분 이름을 제목 대신 보여준다.
- 하루에 여러 개를 쓸 수 있다. 화면 주소는 `/entry/{id}`로 한다.
- `entry_date`는 사용자 현지 날짜, `created_at`과 `updated_at`은 UTC 시각이다.

| mood | 이름 |
|---|---|
| `happy` | 행복 |
| `calm` | 평온 |
| `excited` | 설렘 |
| `longing` | 그리움 |
| `proud` | 뿌듯 |
| `tired` | 지침 |
| `upset` | 속상 |

### 목록

| 요청 | 용도 | 응답 |
|---|---|---|
| GET `/api/entries?month=2027-01` | 달력 | 날짜순. 본문 없이 요약만 |
| GET `/api/entries/recent?limit=5` | 홈 | `{ "items": [일기] }`, 최신순. `limit`은 1~20 |
| GET `/api/entries/search?q=떡국&page=1&size=20` | 검색 | 제목과 본문에서 찾음, 최신순 |

달력 응답

```json
{
  "month": "2027-01",
  "items": [
    {
      "id": "9b2d6c1e-3f4a-4c55-8a51-0d3c1f0e7a11",
      "entry_date": "2027-01-01",
      "mood": "happy",
      "title": "새해 첫날",
      "has_content": true,
      "has_photo": true,
      "author": { "nickname": "도경", "is_me": true }
    }
  ]
}
```

검색 응답은 `{ "items": [일기], "page": 1, "size": 20, "total": 1 }`이다. `q`는 1~100자이고 `encodeURIComponent`로 감싼다. `size`는 1~50이다. `page * size >= total`이면 마지막 페이지다.

### POST /api/entries (새로 쓰기)

| 필드 | 필수 | 규칙 |
|---|---|---|
| `request_id` | 예 | `crypto.randomUUID()`로 만든 UUID. 저장에 성공할 때까지 같은 값 |
| `entry_date` | 예 | `YYYY-MM-DD`, 1900-01-01부터 오늘까지 |
| `mood` | 예 | 위의 7개 값 |
| `title` | 아니요 | 60자까지 |
| `content` | 아니요 | 2,000자까지 |

```json
{ "request_id": "5f0c6c1e-8d2b-4b8e-9a57-6f1f3f2f9c01", "entry_date": "2027-01-01", "mood": "happy" }
```

응답은 새로 만들면 201, 같은 요청을 다시 보내면 200이고 둘 다 일기 형식이다.

- `crypto.randomUUID()`는 https나 localhost에서만 된다. 폰에서 `http://192.168...`로 시험하면 없으므로 주의한다.
- 시간대 차이 때문에 서버는 내일 날짜까지 받는다. 화면에서 미래 날짜를 막는다.
- 글자 수는 `[...text].length`로 센다. `text.length`는 이모지 하나를 2 이상으로 센다.
- 공백뿐인 제목과 본문은 `null`로 저장된다. 제목은 앞뒤 공백을 지운다.

### PATCH /api/entries/{id} (수정, 작성자만)

`version`은 필수다. 나머지는 바꿀 것만 보낸다.

```json
{ "version": 1, "mood": "calm", "content": null }
```

| 보낸 값 | 결과 |
|---|---|
| 필드를 생략 | 그대로 둔다 |
| `title`이나 `content`에 `null` | 지운다 |
| 값 | 그 값으로 바꾼다 (`entry_date`도 바꿀 수 있다) |

응답 200, `version`이 1 늘어난 일기. 사진은 이 요청으로 바뀌지 않는다.

### 그 밖의 요청

| 요청 | 응답 |
|---|---|
| GET `/api/entries/{id}` | 200 일기 |
| DELETE `/api/entries/{id}` | 204. 작성자만. 사진도 함께 지워지고 되돌릴 수 없다 |
| PUT `/api/entries/{id}/heart` | 200 `{ "count": 1, "by_me": true }` |
| DELETE `/api/entries/{id}/heart` | 200 `{ "count": 0, "by_me": false }` |

하트는 토글이 아니다. 켤 때 PUT, 끌 때 DELETE를 보낸다. 같은 요청을 여러 번 보내도 결과가 같다. 두 사람 모두 어느 일기에나 누를 수 있고, 하트는 `version`을 바꾸지 않는다.

## 6. 사진

일기 하나에 한 장이다. **일기를 먼저 저장하고**, 받은 `id`로 사진을 따로 올린다. 사진이 실패해도 글은 남으므로 사진만 다시 올리면 된다.

| 요청 | 응답 |
|---|---|
| PUT `/api/entries/{id}/photo` | 200 일기. 이미 있으면 교체. 작성자만 |
| GET `/api/entries/{id}/photo` | 200 WebP 이미지. 두 사람 모두 |
| DELETE `/api/entries/{id}/photo` | 200 일기. 작성자만 |

- `multipart/form-data`의 필드 이름은 `file`이다. JPG, PNG, WebP를 4MB까지 받는다. 화면은 긴 변 1600px, 약 300KB로 줄여 보낸다.
- 서버가 긴 변을 1600px 이하로 줄이고 위치 정보를 지운다.
- 서버는 HEIC를 받지 않는다. 화면의 `frontend/src/lib/photo.ts`가 WebP나 JPG로 바꿔 보낸다.
- 주소는 응답의 `photo.url`을 그대로 쓴다. 사진을 바꾸면 주소도 바뀐다.
- 로컬 개발처럼 포트가 다르면 `<img src={API_BASE + photo.url}>`로 쓴다. `localhost`끼리는 쿠키가 함께 전송된다.

```js
// form: { request_id, entry_date, mood, title, content }
// file: 고른 사진. 없으면 null
async function createEntry(form, file) {
  const entry = await api("POST", "/api/entries", form);
  if (!file) return { entry, photoError: null };
  try {
    return { entry: await uploadPhoto(entry.id, file), photoError: null };
  } catch (photoError) {
    return { entry, photoError }; // 글은 저장됐다. "사진만 다시 올리기"를 보여준다.
  }
}

async function uploadPhoto(id, file) {
  const body = new FormData();
  body.append("file", file);
  return api("PUT", `/api/entries/${id}/photo`, body);
}
```

## 7. 409 처리

일기 저장의 409에는 `current`에 서버의 최신 일기가 들어 있다.

```json
{
  "error": { "code": "VERSION_CONFLICT", "message": "다른 곳에서 먼저 수정된 일기입니다." },
  "current": {
    "id": "9b2d6c1e-3f4a-4c55-8a51-0d3c1f0e7a11",
    "entry_date": "2027-01-01",
    "mood": "calm",
    "title": null,
    "content": "폰에서 고친 글",
    "photo": null,
    "author": { "nickname": "도경", "is_me": true },
    "hearts": { "count": 0, "by_me": false },
    "version": 3,
    "created_at": "2027-01-01T03:00:00.123456Z",
    "updated_at": "2027-01-01T05:00:00.111111Z"
  }
}
```

| code | 상황 | 할 일 |
|---|---|---|
| `VERSION_CONFLICT` | 내 다른 기기에서 먼저 고쳤다 | 최신 내용과 내 내용 중 고르게 한다 |
| `REQUEST_ID_REUSED` | 저장은 됐는데 응답이 끊겼고, 그 뒤 글을 고쳐 다시 보냈다 | `current.id`와 `current.version`으로 PATCH한다 |

`REQUEST_ID_REUSED`의 `current`가 `null`이면 그 일기는 이미 닫힌 공간에 저장된 것이다. 새 `request_id`를 만들어 다시 저장한다.

수정하던 중 다른 기기에서 삭제했다면 409가 아니라 404 `ENTRY_NOT_FOUND`가 온다. 쓰던 글을 남겨 두고 새 일기로 저장할지 묻는다.

```js
// changes: 바뀐 필드만. 예: { mood: "calm", content: "..." }
// askUser(current): 사용자가 "내 내용으로 저장"을 고르면 true로 끝나는 함수
async function updateEntry(entry, changes, askUser) {
  let version = entry.version;
  while (true) {
    try {
      return await api("PATCH", `/api/entries/${entry.id}`, { version, ...changes });
    } catch (e) {
      if (e.code !== "VERSION_CONFLICT") throw e;
      // 저장은 됐는데 응답만 끊겨 다시 보낸 경우: 이미 내 내용이므로 묻지 않는다.
      if (Object.keys(changes).every((key) => e.current[key] === changes[key])) return e.current;
      if (!(await askUser(e.current))) return e.current; // 최신 내용을 화면에 보여준다.
      version = e.current.version;
    }
  }
}
```

## 8. 보관함

공간이 닫힌 뒤 **내가 쓴 일기만** 읽고 지울 수 있다. 공간이 없어도 된다. 수정은 할 수 없다.

| 요청 | 응답 |
|---|---|
| GET `/api/archive?page=1&size=20` | 200 목록, 최신순. `size`는 1~50 |
| GET `/api/archive/{id}/photo` | 200 이미지 |
| DELETE `/api/archive/{id}` | 204. 되돌릴 수 없다 |
| GET `/api/backup?after={id}` | 우리 공간의 일기 200개씩. 응답은 `items`와 `next_after`이고, `next_after`가 null이 아니면 `after`에 넣어 이어 받는다. 사진은 각 일기의 `photo.url`에서 한 장씩 받는다 |

```json
{
  "items": [
    {
      "id": "9b2d6c1e-3f4a-4c55-8a51-0d3c1f0e7a11",
      "entry_date": "2027-01-01",
      "mood": "happy",
      "title": "새해 첫날",
      "content": "떡국 먹었다 🍲",
      "photo": null,
      "created_at": "2027-01-01T03:00:00.123456Z"
    }
  ],
  "page": 1,
  "size": 20,
  "total": 1
}
```

## 9. 알림

웹 푸시를 쓴다. 설정은 계정이 아니라 기기(브라우저)마다 저장한다.

| 요청 | 설명 |
|---|---|
| `GET /api/push` | `{"public_key": "..."}`. 구독할 때 `applicationServerKey`로 쓴다. 서버에 키가 없으면 `null` |
| `POST /api/push/status` | `{"endpoint": "..."}`를 보내면 이 기기의 `{"reminder": true, "partner": false}` |
| `PUT /api/push` | `{"endpoint", "keys": {"p256dh", "auth"}, "reminder", "partner"}`. 둘 다 `false`면 기기를 지운다 |

- `reminder`: 한국 시간으로 오늘 날짜의 일기가 없으면 저녁 8시에서 9시 사이에 한 번 보낸다.
- `partner`: 상대가 새 일기를 저장하면 보낸다. 수정, 사진, 하트는 보내지 않는다.
- 알림에는 일기 내용과 이름을 넣지 않는다.

## 10. 화면별 호출 순서

| 화면 | 호출 |
|---|---|
| 앱 시작 | `GET /api/auth/me` → 401이면 로그인. 200이면 `GET /api/couple` → 404면 공간 만들기 |
| 홈 `/` | `GET /api/couple`, `GET /api/entries/recent`, `GET /api/entries?month=` |
| 달력 `/calendar` | `GET /api/entries?month=` 한 번으로 달력과 날짜별 목록을 모두 그린다 |
| 작성 `/write` | `POST /api/entries` → 사진이 있으면 `PUT .../photo` |
| 수정 `/write?edit={id}` | `GET /api/entries/{id}` → `PATCH` |
| 상세 `/entry/{id}` | `GET /api/entries/{id}`, 하트는 PUT / DELETE |
| 초대 `/invite#토큰` | `POST /api/invites/check` → 로그인 → `POST /api/invites/accept` |
| 우리 공간 `/our-space` | `GET`·`PATCH /api/couple`, 초대 만들기, 나가기, 로그아웃, 알림 설정 |

- 실시간 동기화가 없다. 화면이 다시 보일 때(`visibilitychange`) 목록을 새로 불러온다.
- 앱을 켜 둔 채 자정이 지날 수 있으므로, 오늘 날짜는 작성 화면을 열 때 계산한다.
- 저장에 실패하면 쓰던 글과 `request_id`를 그대로 둔다.
