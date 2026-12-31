import { ArrowRight, CalendarDays, ChevronRight, Heart, Plus, Sparkles } from "lucide-react";
import { Link } from "wouter";
import { AppShell, CoupleAvatars, LoadError, Loading, Picture } from "@/components/Shared";
import { getMonth, getRecent } from "@/lib/api";
import { daysTogether, entryTitle, formatMonth, formatShortDate, moodInfo, parseDate } from "@/lib/diary";
import { useLoad, useToday } from "@/lib/hooks";
import { useSpace } from "@/lib/session";
import type { Entry, MonthItem } from "@/lib/types";

function MiniCalendar({ today, items }: { today: string; items: MonthItem[] }) {
  const month = parseDate(today);
  const offset = new Date(month.getFullYear(), month.getMonth(), 1).getDay();
  const length = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const written = new Set(items.map((item) => item.entry_date));
  return (
    <div className="mini-calendar">
      <div className="mini-calendar-head"><span>{formatMonth(month)}</span><Link href="/calendar" aria-label="달력 전체 보기"><ChevronRight size={16} /></Link></div>
      <div aria-hidden="true">
        <div className="mini-calendar-grid mini-calendar-grid--week">{[..."일월화수목금토"].map((day) => <span key={day}>{day}</span>)}</div>
        <div className="mini-calendar-grid">
          {Array.from({ length: offset }, (_, index) => <span className="mini-day mini-day--blank" key={`blank-${index}`} />)}
          {Array.from({ length }, (_, index) => {
            const key = `${today.slice(0, 8)}${String(index + 1).padStart(2, "0")}`;
            return <span className={`mini-day ${key === today ? "mini-day--today" : ""}`} key={key}>{index + 1}{written.has(key) && <i />}</span>;
          })}
        </div>
      </div>
      <div className="mini-calendar-legend"><i /> 이번 달 기록이 있는 날 {written.size}일</div>
    </div>
  );
}

function RecentCard({ entry }: { entry: Entry }) {
  const title = entryTitle(entry);
  return (
    <Link href={`/entry/${entry.id}`} className="recent-card">
      <div className={`recent-thumb ${entry.photo ? "recent-thumb--photo" : `recent-thumb--${entry.mood === "happy" ? "peach" : "lilac"}`}`}>
        <Picture src={entry.photo?.url} alt="" fallback={<span className="thumb-mark" aria-hidden="true">{moodInfo(entry.mood).icon}</span>} />
      </div>
      <div className="recent-card-body"><span className="recent-date">{formatShortDate(entry.entry_date)} · {entry.author.nickname}</span><strong>{title}</strong>{entry.content && <span className="recent-excerpt">{entry.content}</span>}</div>
      <span className={`recent-like ${entry.hearts.by_me ? "is-liked" : ""}`} aria-label={`하트 ${entry.hearts.count}개`}><Heart size={15} fill={entry.hearts.by_me ? "currentColor" : "none"} />{entry.hearts.count}</span>
    </Link>
  );
}

function Featured({ entry }: { entry: Entry }) {
  const title = entryTitle(entry);
  return (
    <article className="featured-memory">
      <div className="featured-photo"><Picture src={entry.photo?.url} alt={`${title} 사진`} fallback={<div className="featured-placeholder"><span>우리의 순간</span><Heart size={30} fill="currentColor" /></div>} /><span className="photo-date-pill">{formatShortDate(entry.entry_date)}</span><span className="photo-caption-chip"><Heart size={13} fill="currentColor" /> 우리 둘의 기록</span></div>
      <div className="featured-copy"><div className="featured-meta"><span className="mood-dot mood-dot--rose" /> 가장 최근의 기억 · {moodInfo(entry.mood).label}</div><h2>{title}</h2>{entry.content && <p>{entry.content}</p>}<div className="featured-footer"><div className="featured-authors"><span>{entry.author.nickname}님이 남겼어요</span></div><Link href={`/entry/${entry.id}`} className="text-link">기록 보기 <ArrowRight size={15} /></Link></div></div>
    </article>
  );
}

export default function Home() {
  const { user, couple, partner } = useSpace();
  const today = useToday();
  const recent = useLoad(() => getRecent(3), [], true);
  const month = useLoad(() => getMonth(today.slice(0, 7)), [today.slice(0, 7)], true);
  return (
    <AppShell title="홈">
      <div className="home-intro">
        <div><span className="eyebrow"><Sparkles size={14} /> 둘만의 기록장</span><h1>오늘도, 우리를<br className="mobile-only" /> 기록해요.</h1><p>함께 보낸 순간을 하나씩 모아볼까요?</p></div>
        <Link className="button button-primary home-write-button" href="/write" aria-label="오늘 기록 남기기"><Plus size={18} /> 오늘 기록 남기기</Link>
      </div>
      <div className="home-grid">
        <section className="home-main-column">
          {recent.error ? <LoadError error={recent.error} onRetry={recent.reload} /> : !recent.data ? <Loading /> : recent.data.length === 0 ? (
            <div className="empty-memory"><span className="empty-day-heart"><Heart size={22} /></span><h2>첫 기록을 남겨볼까요?</h2><p>오늘의 기분만 골라도 저장돼요.</p><Link href="/write" className="button button-primary"><Plus size={17} /> 첫 기록 남기기</Link></div>
          ) : <>
            <Featured entry={recent.data[0]} />
            <section className="recent-section"><div className="section-heading"><div><span className="eyebrow">LITTLE MOMENTS</span><h2>최근에 남긴 기록</h2></div><Link href="/calendar" className="text-link">모두 보기 <ArrowRight size={15} /></Link></div>
              <div className="recent-list">{recent.data.map((entry) => <RecentCard key={entry.id} entry={entry} />)}</div>
            </section>
          </>}
        </section>
        <aside className="home-side-column">
          <div className="together-card"><div className="together-card-top"><span className="together-icon"><Heart size={18} fill="currentColor" /></span><span className="together-label">우리의 시간</span><span className="together-spark" aria-hidden="true">✦</span></div>{couple.started_on ? <><strong>{daysTogether(couple.started_on, today).toLocaleString()}<small>일째</small></strong><p>서로의 하루를 나누고 있어요</p></> : <><strong className="is-text">우리가 시작한 날은<br />언제인가요?</strong><p><Link href="/our-space">날짜 정하기</Link></p></>}<div className="together-avatars"><CoupleAvatars /><span className="wrap-anywhere">{user.nickname}{partner && <> <b>·</b> {partner.nickname}</>}</span></div><div className="together-wave" /></div>
          <MiniCalendar today={today} items={month.data ?? []} />
          <Link href="/our-space" className="invite-banner"><span className="invite-banner-icon"><Heart size={17} /></span><span>{partner ? <><strong>둘만의 공간이에요</strong><small>기록은 우리 둘만 볼 수 있어요</small></> : <><strong>상대를 초대해 보세요</strong><small>초대 링크를 보내면 함께 쓸 수 있어요</small></>}</span><CalendarDays size={17} /></Link>
          <Link href="/write" className="quick-add-card"><span className="quick-add-icon"><Plus size={18} /></span><span><strong>오늘의 마음 남기기</strong><small>짧은 문장 하나도 좋아요</small></span><ChevronRight size={17} /></Link>
        </aside>
      </div>
    </AppShell>
  );
}
