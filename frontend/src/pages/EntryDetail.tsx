import { useState } from "react";
import { toast } from "sonner";
import { Link, useLocation } from "wouter";
import { AppFrame } from "@/components/AppFrame";
import { MoodSticker } from "@/components/moods/MoodSticker";
import { EmptyCard, LoadError, Loading, Picture } from "@/components/Shared";
import { api, getEntry } from "@/lib/api";
import { entryTitle, formatLongDate, moodInfo } from "@/lib/diary";
import { errorMessage, hasCode } from "@/lib/errors";
import { useLoad } from "@/lib/hooks";
import type { Entry, Hearts } from "@/lib/types";

/** 없는 기록과 볼 수 없는 기록은 서버가 구분해 주지 않는다. */
export const isMissing = (error: unknown) => hasCode(error, "ENTRY_NOT_FOUND") || hasCode(error, "VALIDATION_ERROR");
export const MissingEntry = () => <EmptyCard title="기록을 찾지 못했어요." action={<Link href="/calendar" className="main-action">달력으로 돌아가기</Link>}>이미 삭제됐거나 주소가 바뀌었을 수 있어요.</EmptyCard>;

export default function EntryDetail({ id }: { id: string }) {
  const { data: entry, error, reload, setData } = useLoad(() => getEntry(id), [id], true);
  return (
    <AppFrame active="/calendar" label="일기">
      {isMissing(error) ? <MissingEntry /> : error ? <LoadError error={error} onRetry={reload} /> : !entry ? <Loading /> : <Detail entry={entry} onChange={setData} />}
    </AppFrame>
  );
}

function Detail({ entry, onChange }: { entry: Entry; onChange: (entry: Entry) => void }) {
  const [, navigate] = useLocation();
  const [busy, setBusy] = useState(false);
  const { author, hearts } = entry;
  const back = `/calendar?date=${entry.entry_date}`;

  async function toggleHeart() {
    const on = !hearts.by_me;
    setBusy(true);
    onChange({ ...entry, hearts: { count: hearts.count + (on ? 1 : -1), by_me: on } }); // 먼저 보여주고 서버 값으로 맞춘다.
    try {
      onChange({ ...entry, hearts: await api<Hearts>(on ? "PUT" : "DELETE", `/api/entries/${entry.id}/heart`) });
    } catch (error) {
      onChange(entry);
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm("이 기록을 삭제할까요? 사진도 함께 지워지고 되돌릴 수 없어요.")) return;
    setBusy(true);
    try {
      await api("DELETE", `/api/entries/${entry.id}`);
    } catch (error) {
      // 이미 지워졌다면 원하던 결과다.
      if (!hasCode(error, "ENTRY_NOT_FOUND")) {
        toast.error(errorMessage(error));
        setBusy(false);
        return;
      }
    }
    toast.success("기록을 삭제했어요.");
    navigate(back);
  }

  return (
    <article className="entry">
      <div className="entry-top">
        <Link href={back} className="entry-back" aria-label="달력으로">‹</Link>
        {author.is_me && <div><Link className="text-action" href={`/write?edit=${entry.id}`}>수정</Link><button className="text-action" type="button" disabled={busy} onClick={() => void remove()}>삭제</button></div>}
      </div>
      <p className="feed-entry-meta"><time dateTime={entry.entry_date}>{formatLongDate(entry.entry_date)}</time><span aria-hidden="true">·</span><span className="feed-entry-author">{author.nickname}</span></p>
      <h1 className={entry.title ? "entry-title" : "sr-only"}>{entryTitle(entry)}</h1>
      <p className="entry-mood"><MoodSticker mood={entry.mood} className="mood-sticker" />{moodInfo(entry.mood).label}</p>
      {entry.content && <p className="entry-body">{entry.content}</p>}
      {entry.photo && <div className="entry-photo"><Picture src={entry.photo.url} width={entry.photo.width} height={entry.photo.height} alt={`${entryTitle(entry)} 사진`} fallback={<p className="feed-empty">사진을 불러오지 못했어요.</p>} /></div>}
      <button type="button" className={`entry-heart ${hearts.by_me ? "is-liked" : ""}`} aria-disabled={busy} onClick={() => !busy && void toggleHeart()} aria-pressed={hearts.by_me}>
        <svg viewBox="0 0 24 24" fill={hearts.by_me ? "currentColor" : "none"} stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 20.2S3.6 15.3 3.6 9.3A4.6 4.6 0 0 1 12 6.7a4.6 4.6 0 0 1 8.4 2.6c0 6-8.4 10.9-8.4 10.9Z" /></svg>
        <span>{hearts.by_me ? "마음을 남겼어요" : "마음 남기기"}</span>{hearts.count}
      </button>
    </article>
  );
}
