import type { ReactNode } from "react";
import { Link } from "wouter";
import { DemoNote } from "./Shared";

const navItems = [
  { href: "/", label: "홈", icon: <path d="m3.5 10.5 8.5-7 8.5 7v9.2a1.4 1.4 0 0 1-1.4 1.4h-5.2v-6.4h-3.8v6.4H4.9a1.4 1.4 0 0 1-1.4-1.4z" /> },
  { href: "/calendar", label: "달력", icon: <><rect x="3.5" y="5" width="17" height="16" rx="1.8" /><path d="M7.5 3v4M16.5 3v4M4 9.5h16" /></> },
  { href: "/write", label: "쓰기", icon: <path d="M12 4.5v15M4.5 12h15" /> },
  { href: "/our-space", label: "우리", icon: <><circle cx="9" cy="8" r="3.2" /><path d="M3.3 20c.5-3.4 2.4-5.2 5.7-5.2s5.2 1.8 5.7 5.2m1.1-11.2a3.2 3.2 0 0 1 0 6.2m.4 1.5c2.4.4 3.9 1.6 4.3 3.5" /></> },
];

function Navigation({ active, writeHref, className }: { active: string; writeHref: string; className: string }) {
  return (
    <nav className={className} aria-label="주요 메뉴">
      {navItems.map(({ href, label, icon }) => (
        <Link key={href} href={href === "/write" ? writeHref : href} className={`frame-nav-item ${active === href ? "is-active" : ""} ${href === "/write" ? "is-write" : ""}`} aria-current={active === href ? "page" : undefined}>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{icon}</svg>
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  );
}

/** 메뉴가 있는 화면의 틀 */
export function AppFrame({ active, writeHref = "/write", label, children }: { active: string; writeHref?: string; label?: string; children: ReactNode }) {
  return (
    <div className="app-frame">
      <aside className="frame-rail">
        <Link href="/" className="frame-brand">Ourlog</Link>
        <Navigation active={active} writeHref={writeHref} className="frame-rail-nav" />
      </aside>
      <div className="frame-main">
        <header className="frame-topbar"><Link href="/" className="frame-brand">Ourlog</Link><DemoNote />{label && <span className="frame-label">{label}</span>}</header>
        <main className="frame-content">{children}</main>
      </div>
      <Navigation active={active} writeHref={writeHref} className="frame-tabbar" />
    </div>
  );
}

/** 로그인, 초대처럼 메뉴가 없는 화면의 틀. wide는 긴 글을 읽는 화면에 쓴다. */
export function PlainPage({ wide = false, children }: { wide?: boolean; children: ReactNode }) {
  return (
    <div className={`plain ${wide ? "plain--wide" : ""}`}>
      <header className="frame-topbar"><Link href="/" className="frame-brand">Ourlog</Link><DemoNote /></header>
      <main>{children}</main>
    </div>
  );
}
