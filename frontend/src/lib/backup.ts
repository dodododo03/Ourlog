import { downloadZip } from "client-zip";
import { api } from "./api";
import { ApiError } from "./errors";
import type { Couple, Entry } from "./types";

// 휴대폰 메모리가 부족하지 않게 이 크기마다 파일을 나눈다.
const PART_BYTES = 50 * 1024 * 1024;
type ZipFile = { name: string; input: Blob | string };
export type BackupProgress = { done: number; total: number };
export type BackupResult = { entries: number; photos: number; parts: number; missing: number };

async function fetchPhoto(url: string): Promise<Blob | null> {
  for (let attempt = 1; ; attempt++) {
    try {
      const response = await fetch(url, { credentials: "include", signal: AbortSignal.timeout(60_000) });
      if (response.ok) return await response.blob();
      if (response.status === 404) return null; // 그사이 지운 사진
      if (response.status === 401 || response.status === 403) throw new ApiError(response.status, "UNAUTHENTICATED", "로그인이나 공간 상태가 바뀌었어요. 새로고침한 뒤 다시 시도해 주세요.");
    } catch (error) {
      if (error instanceof ApiError) throw error;
    }
    if (attempt === 3) return null;
    await new Promise((resolve) => setTimeout(resolve, attempt * 1000));
  }
}

function saveFile(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** 일기는 나눠 받고 사진은 한 장씩 받아, ZIP은 브라우저에서 만든다. */
export async function downloadBackup(couple: Couple, today: string, onProgress: (progress: BackupProgress) => void): Promise<BackupResult> {
  const entries: Entry[] = [];
  let after: string | null = null;
  do {
    const page: { items: Entry[]; next_after: string | null } = await api("GET", `/api/backup${after ? `?after=${after}` : ""}`);
    entries.push(...page.items);
    after = page.next_after;
  } while (after);
  entries.sort((a, b) => a.entry_date.localeCompare(b.entry_date) || a.created_at.localeCompare(b.created_at));

  const total = entries.filter((entry) => entry.photo).length;
  const missing: string[] = [];
  const saved: object[] = [];
  let files: ZipFile[] = [];
  let bytes = 0;
  let parts = 0;
  let done = 0;
  const flush = async (last: boolean) => {
    parts++;
    const suffix = last && parts === 1 ? "" : `-${parts}`;
    saveFile(await downloadZip(files).blob(), `ourlog-${today}${suffix}.zip`);
    files = [];
    bytes = 0;
  };

  onProgress({ done, total });
  for (const entry of entries) {
    const { photo, hearts, author, ...rest } = entry;
    let file: string | null = null;
    if (photo) {
      const blob = await fetchPhoto(photo.url);
      if (blob) {
        file = `photos/${entry.entry_date}_${entry.id}.webp`;
        if (bytes && bytes + blob.size > PART_BYTES) await flush(false);
        files.push({ name: file, input: blob });
        bytes += blob.size;
      } else missing.push(entry.id);
      onProgress({ done: ++done, total });
    }
    saved.push({ ...rest, author: author.nickname, hearts: hearts.count, photo_file: file });
  }
  const diary = { app: "OurLog", exported_at: new Date().toISOString(), started_on: couple.started_on, members: couple.members.map((member) => member.nickname), entries: saved, missing_photos: missing };
  files.push({ name: "diary.json", input: JSON.stringify(diary, null, 2) });
  await flush(true);
  return { entries: entries.length, photos: total - missing.length, parts, missing: missing.length };
}
