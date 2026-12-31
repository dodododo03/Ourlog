import { ArrowLeft, ArrowRight, ChevronLeft, ChevronRight, Heart, Plus } from "lucide-react";
import { Link, useLocation, useSearch } from "wouter";
import { AppShell, LoadError, Loading, Picture } from "@/components/Shared";
import { getMonth } from "@/lib/api";
import { photoSrc } from "@/lib/demo";
import { addDays, dateKey, entryTitle, formatLongDate, formatMonth, formatShortDate, isDateKey, moodInfo, parseDate } from "@/lib/diary";
import { useLoad, useToday } from "@/lib/hooks";

export default function CalendarPage() {
  const today = useToday();
  const [, navigate] = useLocation();
  // 고른 날짜를 주소에 두어 상세에서 돌아와도 같은 날이 보인다.
  const asked = new URLSearchParams(useSearch()).get("date");
  const selected = isDateKey(asked) ? asked : today;
  const month = parseDate(`${selected.slice(0, 8)}01`);
  const { data, error, reload } = useLoad(() => getMonth(selected.slice(0, 7)), [selected.slice(0, 7)], true);

  const cells = Array.from({ length: 42 }, (_, index) => new Date(month.getFullYear(), month.getMonth(), 1 - month.getDay() + index));
  const written = new Set(data?.map((item) => item.entry_date));
  const entries = data?.filter((item) => item.entry_date === selected) ?? [];
  const future = selected > today;

  const select = (date: string) => isDateKey(date) && navigate(`/calendar?date=${date}`, { replace: true });
  const moveMonth = (amount: number) => select(dateKey(new Date(month.getFullYear(), month.getMonth() + amount, 1)));

  return (
    <AppShell title="달력">
      <div className="page-heading-row"><div><span className="eyebrow">OUR CALENDAR</span><h1>우리의 달력</h1><p>기록이 쌓인 날을 눌러 다시 만나보세요.</p></div><Link href="/write" className="button button-primary"><Plus size={17} /> 기록 남기기</Link></div>
      <div className="calendar-page-grid">
        <section className="calendar-panel">
          <div className="calendar-panel-head"><div><span className="calendar-overline">MONTHLY MEMORIES</span><h2 aria-live="polite">{formatMonth(month)}</h2></div><div className="calendar-controls"><button type="button" onClick={() => moveMonth(-1)} aria-label="이전 달"><ChevronLeft size={19} /></button><button type="button" className="today-button" onClick={() => select(today)}>오늘</button><button type="button" onClick={() => moveMonth(1)} aria-label="다음 달"><ChevronRight size={19} /></button></div></div>
          <div className="calendar-grid calendar-grid--labels" aria-hidden="true">{[..."일월화수목금토"].map((day, index) => <span key={day} className={index === 0 ? "weekend-sun" : index === 6 ? "weekend-sat" : ""}>{day}</span>)}</div>
          <div className="calendar-grid calendar-grid--days">{cells.map((date) => {
            const key = dateKey(date);
            const has = written.has(key);
            const classes = ["calendar-day", date.getMonth() !== month.getMonth() && "is-outside", key === selected && "is-selected", key === today && "is-today", date.getDay() === 0 && "is-sunday", date.getDay() === 6 && "is-saturday"];
            return <button type="button" key={key} onClick={() => select(key)} className={classes.filter(Boolean).join(" ")} aria-label={`${formatLongDate(key)}${key === today ? ", 오늘" : ""}${has ? ", 기록 있음" : ""}`} aria-pressed={key === selected}><span>{date.getDate()}</span>{has && <i className="calendar-dot" />}</button>;
          })}</div>
          <div className="calendar-legend"><span><i className="calendar-dot" /> 기록이 있는 날</span><span><i className="calendar-today-key" /> 오늘</span></div>
        </section>
        <aside className="selected-day-panel"><div className="selected-day-top"><span className="eyebrow">SELECTED DAY</span><span className="selected-day-icon"><Heart size={17} /></span></div><h2>{formatLongDate(selected)}</h2>
          {error ? <LoadError error={error} onRetry={reload} /> : !data ? <Loading /> : <>
            <p className="selected-day-caption">{entries.length ? `이날의 기록 ${entries.length}개` : "아직 이 날의 기록이 없어요"}</p>
            {entries.length ? <div className="selected-entry-list">{entries.map((entry) => <Link className="selected-entry-card" href={`/entry/${entry.id}`} key={entry.id}><span className="selected-entry-thumb"><Picture src={entry.has_photo ? photoSrc(entry.id) : null} alt="" fallback={<span aria-hidden="true">{moodInfo(entry.mood).icon}</span>} /></span><span className="selected-entry-copy"><small>{formatShortDate(entry.entry_date)} · {entry.author.nickname}</small><strong>{entryTitle(entry)}</strong></span><ArrowRight size={16} /></Link>)}</div>
              : <div className="empty-day"><span className="empty-day-heart"><Heart size={22} /></span>{future ? <><strong>아직 오지 않은 날이에요.</strong><span>그날이 오면 함께 기록해요.</span></> : <><strong>{selected === today ? "오늘의 순간을 남겨볼까요?" : "이날의 순간을 남겨볼까요?"}</strong><span>작은 기록도 나중엔 큰 추억이 돼요.</span><Link className="button button-secondary" href={`/write?date=${selected}`}><Plus size={16} /> 이 날짜에 기록하기</Link></>}</div>}
          </>}
          <div className="day-panel-foot"><button type="button" onClick={() => select(addDays(selected, -1))}><ArrowLeft size={15} /> 전날</button><button type="button" onClick={() => select(addDays(selected, 1))}>다음 날 <ArrowRight size={15} /></button></div>
        </aside>
      </div>
    </AppShell>
  );
}
