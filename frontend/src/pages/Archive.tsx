import { useState } from "react";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";
import { Link } from "wouter";
import { Brand, DemoNote, LoadError, Loading, Picture } from "@/components/Shared";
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
    <main className="archive-page">
      <header><Brand /><DemoNote /></header>
      <Link href="/" className="back-link"><ArrowLeft size={17} /> 돌아가기</Link>
      <div className="page-heading-row"><div><h1>지난 기록 보관함</h1><p>닫힌 공간에서 내가 쓴 기록이에요. 나만 볼 수 있고 수정은 할 수 없어요.</p></div></div>
      {error ? <LoadError error={error} onRetry={reload} /> : !data ? <Loading /> : data.total === 0 ? <div className="empty-memory"><h2>보관된 기록이 없어요.</h2><p>공간을 나가면 내가 쓴 기록이 이곳에 남아요.</p></div> : (
        <div className="archive-list">
          {data.items.map((entry) => (
            <article className="archive-card" key={entry.id}>
              <Picture src={entry.photo?.url} alt={`${entryTitle(entry)} 사진`} fallback={null} />
              <div><small>{formatLongDate(entry.entry_date)} · {moodInfo(entry.mood).label}</small><h2>{entryTitle(entry)}</h2>{entry.content && <p>{entry.content}</p>}<button type="button" className="button button-secondary" onClick={() => void remove(entry)}>삭제</button></div>
            </article>
          ))}
          {data.total > SIZE && <div className="conflict-actions"><button type="button" className="button button-secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>이전</button><button type="button" className="button button-secondary" disabled={page * SIZE >= data.total} onClick={() => setPage(page + 1)}>다음</button></div>}
        </div>
      )}
    </main>
  );
}
