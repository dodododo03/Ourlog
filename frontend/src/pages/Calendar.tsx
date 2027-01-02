import { useLocation, useSearch } from "wouter";
import { AppFrame } from "@/components/AppFrame";
import { DiaryEntry } from "@/components/DiaryEntry";
import { MoodSticker } from "@/components/moods/MoodSticker";
import { LoadError, Loading } from "@/components/Shared";
import { getEntry, getMonth } from "@/lib/api";
import { dateKey, formatLongDate, formatMonth, isDateKey, parseDate } from "@/lib/diary";
import { hasCode } from "@/lib/errors";
import { useLoad, useToday } from "@/lib/hooks";
import { useSpace } from "@/lib/session";
import type { Entry } from "@/lib/types";

/** 한 달 목록에는 글이 없어서 고른 날의 기록만 하나씩 불러온다. */
async function getEntries(ids: string[]): Promise<Entry[]> {
  const entries = await Promise.all(ids.map((id) => getEntry(id).catch((error) => {
    if (hasCode(error, "ENTRY_NOT_FOUND")) return null; // 그 사이 지워졌다.
    throw error;
  })));
  return entries.filter((entry) => entry !== null);
}

function SelectedEntries({ ids }: { ids: string[] }) {
  const { data, error, reload } = useLoad(() => getEntries(ids), [ids.join()], true);
  if (error) return <LoadError error={error} onRetry={reload} />;
  if (!data) return <Loading />;
  return data.map((entry) => <DiaryEntry key={entry.id} entry={entry} compact />);
}

export default function CalendarPage() {
  const { user, partner } = useSpace();
  const today = useToday();
  const [, navigate] = useLocation();
  // 고른 날짜를 주소에 두어 상세에서 돌아와도 같은 날이 보인다.
  const asked = new URLSearchParams(useSearch()).get("date");
  // 앞날에는 쓸 수 없으므로 고를 수도 없다.
  const selected = isDateKey(asked) && asked <= today ? asked : today;
  const month = parseDate(`${selected.slice(0, 8)}01`);
  const { data, error, reload } = useLoad(() => getMonth(selected.slice(0, 7)), [selected.slice(0, 7)], true);

  const days = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const ids = data?.filter((item) => item.entry_date === selected).map((item) => item.id) ?? [];
  /** 그날 나와 상대가 마지막으로 남긴 기분. 나, 상대 순서다. */
  const moodsOn = (date: string) => [true, false].flatMap((mine) => data?.filter((item) => item.entry_date === date && item.author.is_me === mine).slice(-1) ?? []);

  const select = (date: string) => isDateKey(date) && navigate(`/calendar?date=${date}`, { replace: true });
  const moveMonth = (amount: number) => select(dateKey(new Date(month.getFullYear(), month.getMonth() + amount, 1)));

  return (
    <AppFrame active="/calendar" label="달력" writeHref={selected < today ? `/write?date=${selected}` : "/write"}>
      <div className="cal-layout">
        <section aria-label={`${formatMonth(month)} 달력`}>
          <div className="cal-head">
            <h1 aria-live="polite">{formatMonth(month)}</h1>
            <div><button type="button" aria-label="이전 달" onClick={() => moveMonth(-1)}>‹</button><button type="button" aria-label="다음 달" disabled={selected.slice(0, 7) >= today.slice(0, 7)} onClick={() => moveMonth(1)}>›</button></div>
          </div>
          <div className="cal-grid cal-weekdays" aria-hidden="true">{[..."일월화수목금토"].map((day) => <span key={day}>{day}</span>)}</div>
          <div className="cal-grid">
            {Array.from({ length: days }, (_, index) => {
              const date = `${selected.slice(0, 8)}${String(index + 1).padStart(2, "0")}`;
              const moods = moodsOn(date);
              return (
                <button key={date} type="button" disabled={date > today} className={`cal-day ${date === selected ? "is-selected" : ""}`} style={index === 0 ? { gridColumnStart: month.getDay() + 1 } : undefined} aria-pressed={date === selected} aria-label={`${formatLongDate(date)}${date === today ? ", 오늘" : ""}${moods.length ? ", 기록 있음" : ""}`} onClick={() => select(date)}>
                  <span className="cal-day-number">{index + 1}</span>
                  <span className="cal-day-moods">{moods.map((item) => <MoodSticker key={item.id} mood={item.mood} className="mood-sticker" />)}</span>
                </button>
              );
            })}
          </div>
          {partner && <p className="cal-legend"><MoodSticker mood="happy" className="mood-sticker" /><MoodSticker mood="calm" className="mood-sticker" /><span>{user.nickname} · {partner.nickname} 순서</span></p>}
        </section>
        <section className="cal-selected" aria-labelledby="selected-day-heading">
          <div className="cal-selected-head"><h2 id="selected-day-heading">{formatLongDate(selected).replace(/^\d+년 /, "")}</h2>{data && <span>함께 쓴 기록 {ids.length}개</span>}</div>
          {error ? <LoadError error={error} onRetry={reload} /> : !data ? <Loading /> : ids.length ? <SelectedEntries ids={ids} /> : <p className="feed-empty">이날은 아직 기록이 없어요.</p>}
        </section>
      </div>
    </AppFrame>
  );
}
