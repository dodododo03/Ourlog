import { useState } from "react";
import { toast } from "sonner";
import { Link } from "wouter";
import { PlainPage } from "@/components/AppFrame";
import { MoodSticker } from "@/components/moods/MoodSticker";
import { LoadError, Loading, Picture } from "@/components/Shared";
import { api } from "@/lib/api";
import { entryTitle, formatLongDate, moodInfo } from "@/lib/diary";
import { errorMessage, hasCode } from "@/lib/errors";
import { useLoad } from "@/lib/hooks";
import type { ArchivedEntry, Page } from "@/lib/types";

const SIZE = 20;

/** 닫힌 공간에서 내가 쓴 기록. 공간이 없어도 열 수 있다. */
export default function Archive() {
  const [page, setPage] = useState(1);
  const { data, error, reload } = useLoad(() => api<Page<ArchivedEntry>>("GET", `/api/archive?page=${page}&size=${SIZE}`), [page]);

  async function remove(entry: ArchivedEntry) {
    if (!window.confirm("이 기록을 영구히 삭제할까요? 사진도 함께 지워지고 되돌릴 수 없어요.")) return;
    try {
      await api("DELETE", `/api/archive/${entry.id}`);
      toast.success("기록을 삭제했어요.");
    } catch (failure) {
      if (!hasCode(failure, "ENTRY_NOT_FOUND")) return void toast.error(errorMessage(failure));
    }
    if (data?.items.length === 1 && page > 1) setPage(page - 1);
    else reload();
  }

  return (
    <PlainPage wide>
      <Link href="/" className="entry-back" aria-label="돌아가기">‹</Link>
      <h1>지난 기록 보관함</h1>
      <p className="plain-text">닫힌 공간에서 내가 쓴 기록이에요. 나만 볼 수 있고 수정은 할 수 없어요.</p>
      {error ? <LoadError error={error} onRetry={reload} /> : !data ? <Loading /> : data.total === 0 ? <p className="state">보관된 기록이 없어요. 공간을 나가면 내가 쓴 기록이 이곳에 남아요.</p> : (
        <>
          {data.items.map((entry) => (
            <article className="archive-entry" key={entry.id}>
              <div className="entry-top"><time dateTime={entry.entry_date}>{formatLongDate(entry.entry_date)}</time><button type="button" className="text-action" onClick={() => void remove(entry)}>삭제</button></div>
              <h2 className={entry.title ? "entry-title" : "sr-only"}>{entryTitle(entry)}</h2>
              <p className="entry-mood"><MoodSticker mood={entry.mood} className="mood-sticker" />{moodInfo(entry.mood).label}</p>
              {entry.content && <p className="entry-body">{entry.content}</p>}
              {entry.photo && <div className="entry-photo"><Picture src={entry.photo.url} width={entry.photo.width} height={entry.photo.height} alt={`${entryTitle(entry)} 사진`} fallback={<p className="feed-empty">사진을 불러오지 못했어요.</p>} /></div>}
            </article>
          ))}
          {data.total > SIZE && <div className="plain-links"><button type="button" className="text-action" disabled={page === 1} onClick={() => setPage(page - 1)}>이전</button><button type="button" className="text-action" disabled={page * SIZE >= data.total} onClick={() => setPage(page + 1)}>다음</button></div>}
        </>
      )}
    </PlainPage>
  );
}
