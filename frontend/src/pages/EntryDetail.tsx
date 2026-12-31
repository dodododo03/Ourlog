import { useState } from "react";
import { ArrowLeft, CalendarDays, Heart, Pencil, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Link, useLocation } from "wouter";
import { AppShell, CoupleAvatars, EmptyCard, LoadError, Loading, Picture } from "@/components/Shared";
import { api, getEntry } from "@/lib/api";
import { entryTitle, firstLetter, formatLongDate, moodInfo } from "@/lib/diary";
import { errorMessage, hasCode } from "@/lib/errors";
import { useLoad } from "@/lib/hooks";
import type { Entry, Hearts } from "@/lib/types";

/** 없는 기록과 볼 수 없는 기록은 서버가 구분해 주지 않는다. */
export const isMissing = (error: unknown) => hasCode(error, "ENTRY_NOT_FOUND") || hasCode(error, "VALIDATION_ERROR");
export const MissingEntry = () => <EmptyCard title="기록을 찾지 못했어요." action={<Link href="/calendar" className="button button-primary">달력으로 돌아가기</Link>}>이미 삭제됐거나 주소가 바뀌었을 수 있어요.</EmptyCard>;

export default function EntryDetail({ id }: { id: string }) {
  const { data: entry, error, reload, setData } = useLoad(() => getEntry(id), [id], true);
  return (
    <AppShell title="기록 상세">
      {isMissing(error) ? <MissingEntry /> : error ? <LoadError error={error} onRetry={reload} /> : !entry ? <Loading /> : <Detail entry={entry} onChange={setData} />}
    </AppShell>
  );
}

function Detail({ entry, onChange }: { entry: Entry; onChange: (entry: Entry) => void }) {
  const [, navigate] = useLocation();
  const [busy, setBusy] = useState(false);
  const { author, hearts } = entry;
  const mood = moodInfo(entry.mood);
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
    <>
      <div className="detail-topline"><Link href={back} className="back-link"><ArrowLeft size={17} /> 달력으로</Link><div className="detail-actions">{author.is_me && <><Link className="icon-action" href={`/write?edit=${entry.id}`} aria-label="기록 수정"><Pencil size={17} /></Link><button className="icon-action icon-action--danger" type="button" disabled={busy} onClick={() => void remove()} aria-label="기록 삭제"><Trash2 size={17} /></button></>}</div></div>
      <article className="detail-card">
        <div className="detail-cover"><Picture src={entry.photo?.url} alt={`${entryTitle(entry)} 사진`} fallback={<div className="detail-cover-placeholder"><span>우리의 작은 순간</span><Heart size={38} fill="currentColor" /></div>} /><span className="detail-cover-date"><CalendarDays size={15} /> {formatLongDate(entry.entry_date)}</span></div>
        <div className="detail-content">
          <div className="detail-author-row"><div className={`detail-author-avatar avatar--${author.is_me ? "peach" : "lilac"}`} aria-hidden="true">{firstLetter(author.nickname)}</div><div><strong>{author.nickname}</strong><span>OurLog에 남긴 기록</span></div><CoupleAvatars small /></div>
          <h1>{entryTitle(entry)}</h1>
          <p className={`detail-body ${entry.content ? "" : "detail-body--empty"}`}>{entry.content ?? (entry.photo ? "사진으로 남긴 순간이에요." : "기분으로 남긴 하루예요.")}</p>
          <span className={`mood-pill mood-pill--${mood.tone}`}><i /> 이날의 기분 · {mood.label}</span>
          <div className="detail-reaction-row"><button type="button" className={`heart-reaction ${hearts.by_me ? "is-liked" : ""}`} aria-disabled={busy} onClick={() => !busy && void toggleHeart()} aria-pressed={hearts.by_me}><Heart size={19} fill={hearts.by_me ? "currentColor" : "none"} /><span>{hearts.by_me ? "마음을 남겼어요" : "마음 남기기"}</span><b>{hearts.count}</b></button><span className="detail-private-note">둘만 보는 기록</span></div>
        </div>
      </article>
      <div className="detail-footer-note"><Heart size={14} /> 다시 꺼내보고 싶은 날을 여기에 모아둘게요.</div>
    </>
  );
}
