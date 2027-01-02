import { Link, useLocation } from "wouter";
import { AppFrame } from "@/components/AppFrame";
import { DiaryEntry } from "@/components/DiaryEntry";
import { MoodPicker } from "@/components/MoodPicker";
import { LoadError, Loading } from "@/components/Shared";
import { getMonth, getRecent } from "@/lib/api";
import { daysTogether } from "@/lib/diary";
import { useLoad, useToday } from "@/lib/hooks";
import { useSpace } from "@/lib/session";
import type { Mood } from "@/lib/types";

export default function Home() {
  const { user, couple, partner } = useSpace();
  const [, navigate] = useLocation();
  const today = useToday();
  const recent = useLoad(() => getRecent(5), [], true);
  const month = useLoad(() => getMonth(today.slice(0, 7)), [today.slice(0, 7)], true);
  // 기분만 따로 저장하는 API는 없다. 오늘 내가 쓴 기록의 기분이 오늘 기분이다.
  const mine = month.data?.filter((item) => item.author.is_me && item.entry_date === today).at(-1);

  function pickMood(mood: Mood) {
    navigate(mine?.mood === mood ? `/entry/${mine.id}` : `/write?mood=${mood}`);
  }

  return (
    <AppFrame active="/">
      <div className="home-layout">
        <div className="home-lead">
          <p className="home-together">
            {user.nickname} · {partner ? partner.nickname : <Link href="/our-space">상대 초대하기</Link>}
            <span aria-hidden="true">|</span>
            {couple.started_on ? `함께한 지 ${daysTogether(couple.started_on, today).toLocaleString()}일` : <Link href="/our-space">시작한 날 정하기</Link>}
          </p>
          <MoodPicker title="오늘 기분 어때?" value={mine?.mood ?? null} onChange={pickMood} />
        </div>
        <section aria-labelledby="recent-entries-heading">
          <h1 className="feed-heading" id="recent-entries-heading">둘의 최근 일기</h1>
          {recent.error ? <LoadError error={recent.error} onRetry={recent.reload} /> : !recent.data ? <Loading />
            : recent.data.length === 0 ? <p className="feed-empty">아직 기록이 없어요.</p>
            : recent.data.map((entry) => <DiaryEntry key={entry.id} entry={entry} />)}
        </section>
      </div>
    </AppFrame>
  );
}
