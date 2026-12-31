/**
 * 데모 모드. 서버 대신 이 브라우저의 localStorage로 API와 같은 모양의 응답을 만든다.
 * 화면 코드는 데모인지 몰라도 된다. 요청은 서버로 하나도 나가지 않는다.
 */
import { addDays, dateKey } from "./diary";
import { ApiError } from "./errors";
import { readStore, writeStore } from "./storage";
import type { ArchivedEntry, Couple, Entry, Member, MonthItem, User } from "./types";

const FLAG = "ourlog.demo";
const DATA = "ourlog.demo.data.v1";
const PHOTO_EDGE = 1000;

type DemoEntry = Omit<Entry, "author"> & { mine: boolean };
type DemoData = {
  nickname: string;
  couple: { started_on: string | null; partner: boolean } | null;
  entries: DemoEntry[];
  archive: DemoEntry[];
};

export const isDemo = () => readStore("localStorage", FLAG) === "on";
export const setDemo = (on: boolean) => writeStore("localStorage", FLAG, on ? "on" : null);
export const resetDemo = () => writeStore("localStorage", DATA, null);

function samples(): DemoData {
  const today = dateKey(new Date());
  const sample = (days: number, fields: Pick<DemoEntry, "id" | "mood" | "title" | "content" | "mine" | "hearts"> & { cafe?: boolean }): DemoEntry => {
    const { cafe, ...rest } = fields;
    const at = new Date(Date.now() - days * 86_400_000).toISOString();
    return {
      ...rest,
      entry_date: addDays(today, -days),
      photo: cafe ? { url: "/images/couple-cafe.jpg", width: 1400, height: 933 } : null,
      version: 1,
      created_at: at,
      updated_at: at,
    };
  };
  return {
    nickname: "도경",
    couple: { started_on: addDays(today, -27), partner: true },
    entries: [
      sample(0, { id: "sample-cafe", mood: "calm", title: "비 오는 날, 커피 한 잔", content: "창밖에 비가 내리고 우리는 따뜻한 커피를 마셨어. 별 얘기 아닌데도 같이 있으니 오래 기억하고 싶다.", mine: true, hearts: { count: 1, by_me: false }, cafe: true }),
      sample(3, { id: "sample-walk", mood: "happy", title: "집 앞을 천천히 걷던 밤", content: "한 바퀴만 돌자고 나왔는데 이야기가 길어져서 평소보다 멀리 걸었다. 다음엔 따뜻한 옷 꼭 챙기기!", mine: false, hearts: { count: 1, by_me: true } }),
      sample(7, { id: "sample-dinner", mood: "excited", title: "같이 만든 저녁 식탁", content: "조금 서툴렀지만 같이 만들어서 더 맛있었던 파스타. 다음에는 디저트까지 만들어보자.", mine: true, hearts: { count: 0, by_me: false } }),
    ],
    archive: [],
  };
}

function read(): DemoData {
  try {
    const data = JSON.parse(readStore("localStorage", DATA) ?? "null") as DemoData | null;
    if (data && Array.isArray(data.entries) && Array.isArray(data.archive)) return data;
  } catch {
    // 망가진 데이터는 샘플로 되돌린다.
  }
  const fresh = samples();
  writeStore("localStorage", DATA, JSON.stringify(fresh));
  return fresh;
}

function save(data: DemoData): void {
  if (!writeStore("localStorage", DATA, JSON.stringify(data))) {
    throw new ApiError(507, "DEMO_FULL", "이 브라우저의 저장 공간이 부족해요. 사진이 있는 데모 기록을 지워 주세요.");
  }
}

const PARTNER = "민준";
const members = (data: DemoData): Member[] => [
  { nickname: data.nickname, is_me: true },
  ...(data.couple?.partner ? [{ nickname: PARTNER, is_me: false }] : []),
];
const toCouple = (data: DemoData): Couple => ({ started_on: data.couple!.started_on, members: members(data) });
const toEntry = (data: DemoData, { mine, ...entry }: DemoEntry): Entry => ({
  ...entry,
  author: { nickname: mine ? data.nickname : PARTNER, is_me: mine },
});
const toUser = (data: DemoData): User => ({ id: 0, email: "", nickname: data.nickname, created_at: "" });
const newestFirst = (a: DemoEntry, b: DemoEntry) =>
  b.entry_date.localeCompare(a.entry_date) || b.created_at.localeCompare(a.created_at);

/** 달력 목록에는 사진 주소가 없으므로 id로 만든다. */
export function photoSrc(id: string): string {
  if (!isDemo()) return `/api/entries/${id}/photo`;
  return read().entries.find((entry) => entry.id === id)?.photo?.url ?? "";
}

async function shrink(file: File): Promise<Entry["photo"]> {
  try {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, PHOTO_EDGE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    canvas.getContext("2d")!.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    return { url: canvas.toDataURL("image/webp", 0.8), width: canvas.width, height: canvas.height };
  } catch {
    throw new ApiError(415, "PHOTO_INVALID", "사진을 읽지 못했어요. 다른 사진을 골라 주세요.");
  }
}

export async function demoRequest(method: string, path: string, body?: any): Promise<unknown> {
  const url = new URL(path, window.location.origin);
  const [, , area, first, second] = url.pathname.split("/"); // /api/area/first/second
  const data = read();
  const route = `${method} ${area}`;

  if (area === "auth") {
    if (method === "PATCH") {
      data.nickname = body.nickname;
      save(data);
    }
    return toUser(data);
  }
  if (route === "POST invites") {
    data.couple = { started_on: data.couple?.started_on ?? null, partner: true };
    save(data);
    return toCouple(data);
  }
  if (route === "POST couple") {
    data.couple = { started_on: body.started_on ?? null, partner: false };
    save(data);
    return toCouple(data);
  }
  if (area === "archive") {
    if (method === "DELETE") {
      data.archive = data.archive.filter((entry) => entry.id !== first);
      save(data);
      return null;
    }
    const page = Number(url.searchParams.get("page") ?? 1);
    const size = Number(url.searchParams.get("size") ?? 20);
    const items: ArchivedEntry[] = [...data.archive].sort(newestFirst).slice((page - 1) * size, page * size);
    return { items, page, size, total: data.archive.length };
  }

  if (!data.couple) throw new ApiError(404, "NO_COUPLE", "아직 함께 쓰는 공간이 없어요.");
  if (area === "couple") {
    if (method === "DELETE") {
      data.archive.push(...data.entries.filter((entry) => entry.mine));
      data.entries = [];
      data.couple = null;
      save(data);
      return null;
    }
    if (method === "PATCH") {
      data.couple.started_on = body.started_on;
      save(data);
    }
    return toCouple(data);
  }

  // 여기부터 /api/entries
  if (!first) {
    if (method === "GET") {
      const month = url.searchParams.get("month")!;
      const items: MonthItem[] = data.entries
        .filter((entry) => entry.entry_date.startsWith(month))
        .sort((a, b) => newestFirst(b, a))
        .map((entry) => {
          const { id, entry_date, mood, title, author } = toEntry(data, entry);
          return { id, entry_date, mood, title, author, has_content: !!entry.content, has_photo: !!entry.photo };
        });
      return { month, items };
    }
    const { request_id: id, ...fields } = body;
    const sent = data.entries.find((entry) => entry.id === id);
    if (sent) return toEntry(data, sent);
    const now = new Date().toISOString();
    const created: DemoEntry = { ...fields, id, photo: null, mine: true, hearts: { count: 0, by_me: false }, version: 1, created_at: now, updated_at: now };
    data.entries.push(created);
    save(data);
    return toEntry(data, created);
  }
  if (first === "recent") {
    const limit = Number(url.searchParams.get("limit") ?? 5);
    return { items: [...data.entries].sort(newestFirst).slice(0, limit).map((entry) => toEntry(data, entry)) };
  }

  const file = body instanceof FormData ? (body.get("file") as File) : null;
  const photo = file ? await shrink(file) : null;
  // 사진을 줄이는 동안 다른 요청이 저장했을 수 있어 다시 읽는다.
  const latest = file ? read() : data;
  const entry = latest.entries.find((item) => item.id === decodeURIComponent(first));
  if (!entry) throw new ApiError(404, "ENTRY_NOT_FOUND", "기록을 찾지 못했어요.");
  if (method === "GET") return toEntry(latest, entry);
  if (second === "heart") {
    const on = method === "PUT";
    if (entry.hearts.by_me !== on) {
      entry.hearts = { count: entry.hearts.count + (on ? 1 : -1), by_me: on };
      save(latest);
    }
    return entry.hearts;
  }
  if (!entry.mine) throw new ApiError(403, "NOT_AUTHOR", "내가 쓴 기록만 바꿀 수 있어요.");
  if (second === "photo") {
    entry.photo = photo; // DELETE면 null
  } else if (method === "DELETE") {
    latest.entries = latest.entries.filter((item) => item !== entry);
  } else {
    const { version, ...changes } = body;
    if (version !== entry.version) {
      throw new ApiError(409, "VERSION_CONFLICT", "다른 곳에서 먼저 수정된 일기입니다.", [], toEntry(latest, entry));
    }
    Object.assign(entry, changes, { version: version + 1, updated_at: new Date().toISOString() });
  }
  save(latest);
  return method === "DELETE" && !second ? null : toEntry(latest, entry);
}
