import { demoRequest, isDemo } from "./demo";
import { ApiError } from "./errors";
import type { Couple, Entry, EntryFields, MonthItem } from "./types";

export const SESSION_CHANGED = "ourlog:session-changed";
const JSON_TIMEOUT = 20_000;
const UPLOAD_TIMEOUT = 120_000;

/** 실제 서버에 보낸다. 데모 중에도 로그인과 가입은 이 함수를 직접 쓴다. */
export async function serverRequest<T>(method: string, path: string, body?: unknown): Promise<T> {
  const upload = body instanceof FormData;
  let res: Response;
  let data: any = null;
  try {
    res = await fetch(path, {
      method,
      credentials: "include",
      // FormData의 Content-Type은 브라우저가 정한다.
      headers: body === undefined || upload ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : upload ? body : JSON.stringify(body),
      signal: AbortSignal.timeout(upload ? UPLOAD_TIMEOUT : JSON_TIMEOUT),
    });
    if (res.status !== 204) data = await res.json();
  } catch {
    throw new ApiError(0, "NETWORK", "서버에 연결하지 못했어요. 잠시 후 다시 시도해 주세요.");
  }
  if (res.ok) return data as T;
  const error = new ApiError(
    res.status,
    data?.error?.code ?? "UNKNOWN",
    data?.error?.message ?? "요청을 처리하지 못했어요.",
    data?.error?.details,
    data?.current ?? null,
    Number(res.headers.get("Retry-After")) || null,
  );
  // 로그인이 끊겼거나 상대가 공간을 나갔다. 화면 상태를 다시 확인한다.
  if (error.code === "UNAUTHENTICATED" || (error.code === "NO_COUPLE" && res.status === 403)) {
    window.dispatchEvent(new Event(SESSION_CHANGED));
  }
  throw error;
}

export const api = <T>(method: string, path: string, body?: unknown): Promise<T> =>
  isDemo() ? (demoRequest(method, path, body) as Promise<T>) : serverRequest<T>(method, path, body);

/** 공간이 없는 것은 오류가 아니라 null이다. */
export async function findCouple(): Promise<Couple | null> {
  try {
    return await api<Couple>("GET", "/api/couple");
  } catch (error) {
    if (error instanceof ApiError && error.code === "NO_COUPLE") return null;
    throw error;
  }
}

export const getMonth = async (month: string) =>
  (await api<{ items: MonthItem[] }>("GET", `/api/entries?month=${month}`)).items;
export const getRecent = async (limit: number) =>
  (await api<{ items: Entry[] }>("GET", `/api/entries/recent?limit=${limit}`)).items;
export const getEntry = (id: string) => api<Entry>("GET", `/api/entries/${encodeURIComponent(id)}`);

/** 응답이 끊겨 다시 보내도 같은 requestId면 일기가 두 개 생기지 않는다. */
export async function createEntry(requestId: string, fields: EntryFields): Promise<Entry> {
  try {
    return await api<Entry>("POST", "/api/entries", { request_id: requestId, ...fields });
  } catch (error) {
    if (!(error instanceof ApiError) || error.code !== "REQUEST_ID_REUSED") throw error;
    // 먼저 보낸 글이 이미 저장돼 있다. 그 뒤에 고친 내용으로 수정한다.
    if (error.current) return updateEntry(error.current, fields);
    return api<Entry>("POST", "/api/entries", { request_id: crypto.randomUUID(), ...fields });
  }
}

/** 바뀐 것만 보낸다. 다른 기기에서 먼저 고쳤으면 VERSION_CONFLICT를 던진다. */
export async function updateEntry(saved: Entry, fields: EntryFields): Promise<Entry> {
  const keys = (Object.keys(fields) as (keyof EntryFields)[]).filter((key) => fields[key] !== saved[key]);
  if (keys.length === 0) return saved;
  const changes = Object.fromEntries(keys.map((key) => [key, fields[key]]));
  try {
    return await api<Entry>("PATCH", `/api/entries/${saved.id}`, { version: saved.version, ...changes });
  } catch (error) {
    const current = error instanceof ApiError && error.code === "VERSION_CONFLICT" ? error.current : null;
    // 저장은 됐는데 응답만 끊겨 다시 보낸 경우: 이미 내 내용이다.
    if (current && keys.every((key) => current[key] === fields[key])) return current;
    throw error;
  }
}

export function uploadPhoto(id: string, file: File): Promise<Entry> {
  const body = new FormData();
  body.append("file", file);
  return api<Entry>("PUT", `/api/entries/${id}/photo`, body);
}
