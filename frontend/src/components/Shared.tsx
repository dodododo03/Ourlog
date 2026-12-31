import { useState, type ReactNode } from "react";
import { CalendarDays, Heart, House, NotebookPen, Sparkles, UsersRound } from "lucide-react";
import { Link, useLocation } from "wouter";
import { daysTogether, firstLetter } from "@/lib/diary";
import { errorMessage } from "@/lib/errors";
import { useToday } from "@/lib/hooks";
import { useSession, useSpace } from "@/lib/session";

const navigation = [
  { href: "/", label: "홈", icon: House },
  { href: "/calendar", label: "달력", icon: CalendarDays },
  { href: "/write", label: "기록", icon: NotebookPen },
  { href: "/our-space", label: "우리", icon: UsersRound },
];

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className={`brand ${compact ? "brand--compact" : ""}`} aria-label="OurLog 아워로그 홈">
      <span className="brand-mark"><Heart size={18} fill="currentColor" strokeWidth={2.3} /></span>
      {!compact && <span className="brand-copy"><strong>OurLog</strong><small>아워로그</small></span>}
    </Link>
  );
}

/** 나는 항상 복숭아색, 상대는 라벤더색이다. 상대가 없으면 ?로 자리를 보여준다. */
export function Avatars({ me, partner, small = false }: { me: string; partner: string | null; small?: boolean }) {
  return (
    <div className={`couple-avatars ${small ? "couple-avatars--small" : ""}`} role="img" aria-label={partner ? `${me}, ${partner}` : `${me}, 상대는 아직 없음`}>
      <span className="avatar avatar--peach">{firstLetter(me)}</span>
      <span className={`avatar ${partner ? "avatar--lilac" : "avatar--empty"}`}>{partner ? firstLetter(partner) : "?"}</span>
    </div>
  );
}

export function CoupleAvatars({ small = false }: { small?: boolean }) {
  const { user, partner } = useSpace();
  return <Avatars me={user.nickname} partner={partner?.nickname ?? null} small={small} />;
}

function NavItems({ mobile = false }: { mobile?: boolean }) {
  const [location] = useLocation();
  return navigation.map(({ href, label, icon: Icon }) => {
    const active = location === href || (href === "/calendar" && location.startsWith("/entry/"));
    return (
      <Link key={href} href={href} className={`nav-item ${active ? "is-active" : ""} ${mobile ? "nav-item--mobile" : ""}`} aria-current={active ? "page" : undefined}>
        <Icon size={19} strokeWidth={active ? 2.3 : 1.8} />
        <span>{label}</span>
      </Link>
    );
  });
}

/** 데모임을 모든 화면에서 알린다. 모바일에서도 숨기지 않는다. */
export function DemoNote() {
  const { demo, endDemo } = useSession();
  if (!demo) return null;
  return (
    <div className="preview-note demo-note" role="note">
      <Sparkles size={14} />
      <span>데모 미리보기 · 기록은 이 브라우저에만 저장돼요</span>
      <button type="button" onClick={() => void endDemo()}>데모 끝내기</button>
    </div>
  );
}

export function Loading() {
  return <p className="load-state" role="status">불러오는 중이에요…</p>;
}

export function LoadError({ error, message, onRetry }: { error: unknown; message?: string; onRetry: () => void }) {
  return (
    <div className="load-state" role="alert">
      <p>{message ?? errorMessage(error)}</p>
      <button type="button" className="button button-secondary" onClick={onRetry}>다시 시도</button>
    </div>
  );
}

export function EmptyCard({ title, children, action }: { title: string; children: ReactNode; action: ReactNode }) {
  return <div className="not-found-card"><span className="empty-day-heart"><Heart size={22} /></span><h1>{title}</h1><p>{children}</p>{action}</div>;
}

/** 사진을 불러오지 못하면 깨진 그림 대신 fallback을 보여준다. */
export function Picture({ src, alt, fallback }: { src: string | null | undefined; alt: string; fallback: ReactNode }) {
  const [failed, setFailed] = useState<string | null>(null);
  if (!src || failed === src) return fallback;
  return <img src={src} alt={alt} onError={() => setFailed(src)} />;
}

export function AppShell({ children, title }: { children: ReactNode; title: string }) {
  const { user, couple, partner } = useSpace();
  const today = useToday();
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="sidebar-label">OUR SPACE</div>
        <nav className="sidebar-nav" aria-label="주 메뉴"><NavItems /></nav>
        <Link href="/write" className="sidebar-create"><NotebookPen size={17} /> 오늘 기록하기 <span>＋</span></Link>
        <div className="sidebar-spacer" />
        <div className="sidebar-couple-card">
          <div className="sidebar-couple-top"><CoupleAvatars small /></div>
          <strong className="wrap-anywhere">{user.nickname} <span>＆</span> {partner?.nickname ?? "초대를 기다려요"}</strong>
          {couple.started_on && <small>함께한 지 {daysTogether(couple.started_on, today).toLocaleString()}일</small>}
        </div>
        <Link href="/our-space" className="sidebar-profile"><span className="avatar avatar--peach avatar--mini" aria-hidden="true">{firstLetter(user.nickname)}</span><span className="sidebar-nickname">{user.nickname}님의 공간</span><span className="profile-chevron" aria-hidden="true">···</span></Link>
      </aside>
      <div className="main-area">
        <header className="topbar">
          <div className="topbar-title"><span className="topbar-mobile-brand"><Brand compact /></span><span>{title}</span></div>
          <div className="topbar-actions"><DemoNote /><Link href="/our-space" className="topbar-avatars" aria-label="우리 공간 설정"><CoupleAvatars small /></Link></div>
        </header>
        <main className="page-content">{children}</main>
      </div>
      <nav className="mobile-tabbar" aria-label="하단 메뉴"><NavItems mobile /></nav>
    </div>
  );
}

/** 로그인, 초대처럼 앱 메뉴가 없는 화면의 틀 */
export function CardPage({ children }: { children: ReactNode }) {
  return (
    <main className="invite-page">
      <header className="invite-top"><Brand /><DemoNote /></header>
      <section className="invite-card">{children}</section>
      <footer className="auth-footer"><span>© 2027 OurLog</span><span><Heart size={12} /> 둘만의 커플 다이어리</span></footer>
    </main>
  );
}
