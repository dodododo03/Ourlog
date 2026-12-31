import { readStore, writeStore } from "./storage";
import type { Entry, Mood } from "./types";

export const MAX_TITLE = 60;
export const MAX_CONTENT = 2_000;
export const MAX_PHOTO_BYTES = 10 * 1024 * 1024;
export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];

export const MOODS: { value: Mood; label: string; icon: string; tone: string }[] = [
  { value: "happy", label: "행복", icon: "☀", tone: "peach" },
  { value: "calm", label: "평온", icon: "☁", tone: "lilac" },
  { value: "excited", label: "설렘", icon: "✦", tone: "yellow" },
  { value: "longing", label: "그리움", icon: "♡", tone: "rose" },
  { value: "proud", label: "뿌듯", icon: "✿", tone: "mint" },
  { value: "tired", label: "피곤", icon: "☾", tone: "slate" },
  { value: "upset", label: "속상", icon: "☂", tone: "blue" },
];
export const moodInfo = (mood: Mood) => MOODS.find((m) => m.value === mood)!;
/** 제목과 글이 없어도 정상적인 기록이므로 기분을 제목으로 보여준다. */
export const entryTitle = (entry: Pick<Entry, "title" | "mood">) => entry.title ?? `기분 · ${moodInfo(entry.mood).label}`;

const pad = (n: number) => String(n).padStart(2, "0");
/** 사용자 현지 날짜. toISOString()은 UTC라서 쓰지 않는다. */
export const dateKey = (d: Date) => `${String(d.getFullYear()).padStart(4, "0")}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const parseDate = (value: string) => new Date(`${value}T12:00:00`);

export function isDateKey(value: string | null | undefined): value is string {
  return !!value && /^\d{4}-\d{2}-\d{2}$/.test(value) && value >= "1900-01-01" && dateKey(parseDate(value)) === value;
}
export function addDays(value: string, amount: number): string {
  const date = parseDate(value);
  date.setDate(date.getDate() + amount);
  return dateKey(date);
}
/** 시작한 날이 1일째다. */
export const daysTogether = (startedOn: string, today: string) =>
  Math.round((parseDate(today).getTime() - parseDate(startedOn).getTime()) / 86_400_000) + 1;

const format = (options: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("ko-KR", options);
const long = format({ year: "numeric", month: "long", day: "numeric", weekday: "long" });
const short = format({ month: "long", day: "numeric" });
const month = format({ year: "numeric", month: "long" });
export const formatLongDate = (value: string) => long.format(parseDate(value));
export const formatShortDate = (value: string) => short.format(parseDate(value));
export const formatMonth = (date: Date) => month.format(date);

/** 이모지도 한 글자로 센다. 서버와 같은 방식이다. */
export const countChars = (text: string) => [...text.normalize("NFC")].length;
export const firstLetter = (name: string) => [...name][0] ?? "";
/** 서버가 저장하는 모양과 같게 다듬는다. 공백뿐이면 null이다. */
export const cleanTitle = (text: string) => text.trim().normalize("NFC") || null;
export const cleanContent = (text: string) => (text.trim() ? text.normalize("NFC") : null);

export function photoProblem(file: File): string | null {
  if (!PHOTO_TYPES.includes(file.type)) return "JPG, PNG, WebP 사진만 올릴 수 있어요.";
  if (file.size > MAX_PHOTO_BYTES) return "10MB 이하 사진을 선택해 주세요.";
  return null;
}

// 저장하려는 순간 로그인이 만료됐을 때만 글을 잠시 보관한다. 탭을 닫으면 사라진다.
const DRAFT_KEY = "ourlog.draft";
export type Draft = { userId: number; entryId: string | null; requestId: string; date: string; mood: Mood | null; title: string; content: string };
export const keepDraft = (draft: Draft) => writeStore("sessionStorage", DRAFT_KEY, JSON.stringify(draft));
export const clearDraft = () => writeStore("sessionStorage", DRAFT_KEY, null);
export function readDraft(userId: number, entryId: string | null): Draft | null {
  try {
    const draft = JSON.parse(readStore("sessionStorage", DRAFT_KEY) ?? "null") as Draft | null;
    return draft?.userId === userId && draft.entryId === entryId ? draft : null;
  } catch {
    return null;
  }
}
