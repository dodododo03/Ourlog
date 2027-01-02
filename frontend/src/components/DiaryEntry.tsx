import { Link } from "wouter";
import { formatShortDate, moodInfo } from "@/lib/diary";
import type { Entry } from "@/lib/types";
import { MoodSticker } from "./moods/MoodSticker";
import { Picture } from "./Shared";

/** compact: 날짜를 이미 고른 달력에서 쓴다. */
export function DiaryEntry({ entry, compact = false }: { entry: Entry; compact?: boolean }) {
  // 글은 선택이라 없을 수 있다. 그때는 제목을, 제목도 없으면 기분을 보여준다.
  const text = entry.content ?? entry.title;
  return (
    <article className={`feed-entry ${compact ? "feed-entry--compact" : ""}`}>
      <Link href={`/entry/${entry.id}`}>
        <div className="feed-entry-meta">{!compact && <><time dateTime={entry.entry_date}>{formatShortDate(entry.entry_date)}</time><span aria-hidden="true">·</span></>}<span className="feed-entry-author">{entry.author.nickname}</span></div>
        {text ? <p className="feed-entry-body">{text}</p> : <p className="feed-entry-mood"><MoodSticker mood={entry.mood} className="mood-sticker" />{moodInfo(entry.mood).label}</p>}
        <Picture src={entry.photo?.url} alt="일기 사진" fallback={null} />
      </Link>
    </article>
  );
}
