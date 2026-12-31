export type User = { id: number; email: string; nickname: string; created_at: string };
export type Member = { nickname: string; is_me: boolean };
export type Couple = { started_on: string | null; members: Member[] };
export type Mood = "happy" | "calm" | "excited" | "longing" | "proud" | "tired" | "upset";
export type Photo = { url: string; width: number; height: number };
export type Hearts = { count: number; by_me: boolean };
export type Entry = {
  id: string;
  entry_date: string;
  mood: Mood;
  title: string | null;
  content: string | null;
  photo: Photo | null;
  author: Member;
  hearts: Hearts;
  version: number;
  created_at: string;
  updated_at: string;
};
export type MonthItem = Pick<Entry, "id" | "entry_date" | "mood" | "title" | "author"> & {
  has_content: boolean;
  has_photo: boolean;
};
export type ArchivedEntry = Pick<Entry, "id" | "entry_date" | "mood" | "title" | "content" | "photo" | "created_at">;
export type Page<T> = { items: T[]; page: number; size: number; total: number };
export type EntryFields = Pick<Entry, "entry_date" | "mood" | "title" | "content">;
