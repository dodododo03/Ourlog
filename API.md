# 다이어리 API 문서

화면(프론트엔드)을 만드는 사람 또는 AI를 위한 문서다. 이 문서만 보고 화면을 만들 수 있다.

**서비스 목표:** 다이어리를 꾸준히 쓰기 어려워하는 사람이 폰과 컴퓨터에서 쉽게 쓴다. **기분만 골라도 그날 일기가 저장되어야 한다.** 본문은 언제나 선택이다.

## 꼭 지킬 것

1. 모든 요청에 `credentials: "include"`를 넣는다. 빠지면 로그인이 유지되지 않는다.
2. 날짜는 **사용자 현지 날짜**로 보낸다. `toISOString()`은 UTC라서 한국에서는 오전 9시 전에 어제 날짜가 나온다.
3. 수정할 때는 마지막으로 받은 `version`을 보낸다. 409가 오면 사용자에게 묻지 않고 덮어쓰지 않는다.
4. `mood`는 이모지가 아닌 영문 코드로 보낸다. 이모지와 문구는 화면에서 붙인다.
5. 본문은 일반 텍스트다. `innerHTML`로 넣지 말고 `textContent`나 프레임워크의 기본 출력을 쓴다.

없는 기능: 사진 첨부, 소셜 로그인, 알림, 비밀번호 찾기·변경, 회원 탈퇴, 프로필 수정. 이런 버튼은 만들지 않는다.

## 1. 접속

| 환경 | 방법 |
|---|---|
| 운영 | 화면과 API가 같은 도메인이다. `/api/...` 상대 경로로 요청한다. |
| 로컬 개발 | API 주소는 `http://localhost:8000`이다. 화면은 `http://localhost:5173` 또는 `http://localhost:3000`에서 띄운다. |

- 다른 포트를 쓰려면 서버 `.env`의 `CORS_ORIGINS`에 그 주소를 추가하고 서버를 다시 시작해야 한다.
- 로컬에서는 화면도 API도 `localhost`로 연다. `127.0.0.1`과 섞으면 다른 사이트로 취급되어 쿠키가 전송되지 않는다.
- 주소 끝에 `/`를 붙이지 않는다. (`/api/entries?month=...`)
- 요청과 응답 본문은 JSON이다. 204 응답에는 본문이 없다.

## 2. 쿠키 인증

- 가입하거나 로그인하면 서버가 `diary_session` 쿠키를 준다. 유효 기간은 로그인한 때부터 30일이고, 사용해도 늘어나지 않는다.
- 쿠키는 HttpOnly라서 자바스크립트로 읽을 수 없다. 토큰을 따로 저장하거나 `Authorization` 헤더를 만들 필요가 없다.
- 로그인 여부는 앱을 시작할 때 `GET /api/auth/me`로 확인한다. 200이면 로그인 상태, 401이면 로그인 화면을 보여준다.
- 상태를 바꾸는 요청(POST, PUT, DELETE)은 서버가 `Origin` 헤더를 검사한다. 브라우저가 자동으로 붙이므로 직접 넣지 않는다.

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
    this.current = body?.current ?? null; // 409 VERSION_CONFLICT일 때 최신 일기
    this.retryAfter = retryAfter; // 429일 때 기다릴 초
  }
}

async function api(method, path, body) {
  const options = { method, credentials: "include" };
  if (body !== undefined) {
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
| 401 | `INVALID_CREDENTIALS` | 로그인 실패 | `message` 표시. 이메일과 비밀번호 중 무엇이 틀렸는지는 알 수 없다 |
| 403 | `ORIGIN_NOT_ALLOWED` | 허용되지 않은 주소에서 요청 | 개발 설정 문제. 1번의 주소를 확인 |
| 404 | `ENTRY_NOT_FOUND` | 그 날짜에 일기가 없음 | 에러가 아니라 빈 작성 화면을 보여준다 |
| 404 | `NOT_FOUND` | 없는 API 주소 | 요청 경로를 확인 |
| 405 | `METHOD_NOT_ALLOWED` | 메서드가 틀림 | 요청 메서드를 확인 |
| 409 | `EMAIL_TAKEN` | 이미 가입된 이메일 | `message` 표시, 로그인 화면 안내 |
| 409 | `VERSION_CONFLICT` | 다른 곳에서 일기가 바뀜 | [6. 409 처리](#6-409-처리) |
| 422 | `VALIDATION_ERROR` | 입력 형식이 틀림 | `details`로 필드별 표시 |
| 422 | `INVALID_ENTRY_DATE` | 미래이거나 1900년 이전 날짜 | `message` 표시 |
| 429 | `RATE_LIMITED` | 요청이 너무 많음 | `Retry-After` 헤더의 초만큼 버튼을 막는다 |
| 500 | `INTERNAL_ERROR` | 서버 오류 | 쓰던 내용을 지우지 말고 다시 시도 버튼 표시 |

로컬 개발처럼 화면과 API의 포트가 다르면, 500은 브라우저에서 CORS 오류(`TypeError`)로 보일 수 있다. 이때는 CORS 설정보다 서버 로그를 먼저 확인한다.

`VALIDATION_ERROR`에는 `details`가 있다. 그 안의 `message`는 영어이므로 `field`와 `type`을 보고 한국어 문구를 직접 만든다.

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

## 4. 인증 API

### POST /api/auth/signup

가입하고 바로 로그인된다.

| 필드 | 규칙 |
|---|---|
| `email` | 이메일 형식. 대소문자를 구분하지 않고 소문자로 저장 |
| `password` | 8~128자 |
| `nickname` | 1~30자. 앞뒤 공백은 제거 |

```json
{ "email": "dana@example.com", "password": "password-123", "nickname": "다나" }
```

응답 201 + 쿠키

```json
{ "id": 1, "email": "dana@example.com", "nickname": "다나", "created_at": "2027-01-01T03:00:00.123456Z" }
```

에러: 409 `EMAIL_TAKEN`, 422, 429(같은 IP에서 1시간에 5회까지, 실패한 가입도 셈)

### POST /api/auth/login

```json
{ "email": "dana@example.com", "password": "password-123" }
```

응답 200 + 쿠키. 본문은 가입 응답과 같다.

에러: 401 `INVALID_CREDENTIALS`, 422, 429(5분 동안 같은 IP와 이메일로 5회, 같은 IP로 20회까지)

### POST /api/auth/logout

요청 본문 없음. 응답 204. 이 기기에서만 로그아웃된다. 이미 로그아웃된 상태에서 불러도 204다.

### GET /api/auth/me

응답 200. 본문은 가입 응답과 같다. 로그인하지 않았으면 401 `UNAUTHENTICATED`.

## 5. 일기 API

모두 로그인이 필요하다. 하루에 일기는 하나다.

### 일기 형식

```json
{
  "entry_date": "2027-01-01",
  "mood": "great",
  "content": "떡국 먹었다 🍲",
  "version": 2,
  "created_at": "2027-01-01T03:00:00.123456Z",
  "updated_at": "2027-01-01T04:10:00.654321Z"
}
```

- `entry_date`는 사용자 현지 날짜, `created_at`과 `updated_at`은 UTC 시각이다.
- `content`는 본문이 없으면 `null`이다.

| mood | 의미 | 이모지 예시 |
|---|---|---|
| `great` | 아주 좋음 | 😄 |
| `good` | 좋음 | 🙂 |
| `okay` | 보통 | 😐 |
| `bad` | 나쁨 | 🙁 |
| `awful` | 아주 나쁨 | 😢 |

### GET /api/entries?month=2027-01

달력용 월별 목록. 일기가 있는 날만 날짜순으로 온다. 본문은 없고 본문이 있는지만 알려준다.

```json
{
  "month": "2027-01",
  "items": [
    { "entry_date": "2027-01-01", "mood": "great", "has_content": true },
    { "entry_date": "2027-01-02", "mood": "okay", "has_content": false }
  ]
}
```

### GET /api/entries/search?q=떡국&page=1&size=20

본문 검색. 최신 날짜부터 온다. `q`는 1~100자이고 `encodeURIComponent`로 감싼다. `page`는 1부터, `size`는 1~50(기본 20)이다. 영문 대소문자는 구분하지 않는다.

```json
{
  "items": [
    {
      "entry_date": "2027-01-01",
      "mood": "great",
      "content": "떡국 먹었다 🍲",
      "version": 2,
      "created_at": "2027-01-01T03:00:00.123456Z",
      "updated_at": "2027-01-01T04:10:00.654321Z"
    }
  ],
  "page": 1,
  "size": 20,
  "total": 1
}
```

`page * size >= total`이면 마지막 페이지다. 결과가 없으면 `items`가 빈 배열이다.

### GET /api/entries/{date}

응답 200, 본문은 일기 형식. 일기가 없으면 404 `ENTRY_NOT_FOUND`.

### PUT /api/entries/{date}

없으면 만들고 있으면 수정한다.

| 필드 | 필수 | 규칙 |
|---|---|---|
| `mood` | 항상 | 위의 5개 값 |
| `content` | 선택 | 최대 10,000자 또는 `null` |
| `version` | 수정할 때 | 마지막으로 받은 정수. 새 일기면 보내지 않는다 |

**처음 저장** → 응답 201, `version`은 1

```json
{ "mood": "good" }
```

**수정** → 응답 200, `version`이 1 늘어난다. 다음 수정에는 새 `version`을 쓴다.

```json
{ "mood": "great", "content": "떡국 먹었다 🍲", "version": 1 }
```

수정할 때 `content`에 따라 결과가 다르다.

| 보낸 값 | 결과 |
|---|---|
| 필드를 생략 | 기존 본문 유지 (기분만 바꿀 때) |
| `null`, 빈 문자열, 공백뿐인 문자열 | 본문 삭제, `null`로 저장 |
| 문자열 | 그 내용으로 교체 |

- 날짜는 1900-01-01부터 오늘까지 쓸 수 있다. 시간대 차이 때문에 서버는 하루 정도 여유를 두므로, 화면에서 미래 날짜를 막는다.
- 글자 수는 자바스크립트에서 `[...text].length`로 센다. `text.length`는 이모지 하나를 2 이상으로 센다.

에러: 409 `VERSION_CONFLICT`, 422

### DELETE /api/entries/{date}

응답 204. 일기가 없으면 404. 되돌릴 수 없고 `version`도 확인하지 않으므로, 화면에서 한 번 확인받는다.

## 6. 409 처리

폰과 컴퓨터에서 같은 날 일기를 쓰면 한쪽이 옛 내용을 들고 있을 수 있다. 이때 서버는 덮어쓰지 않고 409와 최신 일기를 돌려준다.

```json
{
  "error": { "code": "VERSION_CONFLICT", "message": "다른 곳에서 먼저 저장된 일기가 있습니다." },
  "current": {
    "entry_date": "2027-01-01",
    "mood": "bad",
    "content": "폰에서 쓴 글",
    "version": 3,
    "created_at": "2027-01-01T03:00:00.123456Z",
    "updated_at": "2027-01-01T05:00:00.111111Z"
  }
}
```

| 상황 | `current` | 화면에서 할 일 |
|---|---|---|
| `version`이 옛날 값 | 최신 일기 | 둘 중 고르게 한다 |
| `version` 없이 보냈는데 이미 일기가 있음 | 최신 일기 | 둘 중 고르게 한다 |
| `version`을 보냈는데 다른 기기에서 삭제됨 | `null` | "삭제된 일기입니다. 새로 저장할까요?"라고 묻는다 |

**사용자에게 보여줄 선택지**

- **최신 내용 보기:** `current`를 화면에 넣는다. 쓰던 글은 복사할 수 있게 남겨 둔다.
- **내 내용으로 저장:** `current.version`을 넣어 다시 PUT한다. `current`가 `null`이면 `version` 없이 PUT한다.

자동으로 "내 내용으로 저장"을 하면 다른 기기에서 쓴 글이 사라진다. 예외는 하나다. 저장은 됐는데 응답만 끊겨서 다시 보낸 경우에는 `current`가 내 내용과 같으므로, 묻지 않고 저장된 것으로 처리한다.

```js
// saved: 서버에서 마지막으로 받은 일기. 없으면 null
// draft: { mood, content }
// askUser(current): 사용자가 "내 내용으로 저장"을 고르면 true로 끝나는 함수
async function saveEntry(date, draft, saved, askUser) {
  const content = draft.content?.trim() ? draft.content.normalize("NFC") : null;
  let version = saved?.version;
  while (true) {
    const body = { mood: draft.mood, content };
    if (version !== undefined) body.version = version;
    try {
      return await api("PUT", `/api/entries/${date}`, body);
    } catch (e) {
      if (e.code !== "VERSION_CONFLICT") throw e;
      const current = e.current;
      if (current && current.mood === draft.mood && current.content === content) return current;
      if (!(await askUser(current))) return current; // 최신 내용을 화면에 보여준다
      version = current?.version;
    }
  }
}
```

돌려받은 일기를 다음 저장의 `saved`로 쓴다. 자동 저장을 만든다면 **앞의 저장이 끝난 뒤** 다음 저장을 보낸다. 동시에 보내면 같은 `version`을 두 번 써서 자기 자신과 409가 난다.

## 7. 화면별 호출 순서

| 화면 | 호출 |
|---|---|
| 앱 시작 | `GET /api/auth/me` → 401이면 로그인 화면 |
| 오늘 일기 | `GET /api/entries/{오늘}` → 404면 빈 화면. 기분을 누르면 바로 PUT |
| 달력 | `GET /api/entries?month=` → 날짜를 누르면 `GET /api/entries/{date}` |
| 검색 | 입력이 멈추고 0.3초쯤 뒤에 `GET /api/entries/search` |

- 앱을 켜 둔 채 자정이 지날 수 있으므로, 오늘 날짜는 화면이 다시 보일 때 새로 계산한다.
- 저장에 실패하면 쓰던 글을 화면에 그대로 둔다.
