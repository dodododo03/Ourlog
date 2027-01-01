import { useState, type FormEvent, type ReactNode } from "react";
import { Archive, Bell, CalendarHeart, ChevronRight, Download, Heart, Link2, LockKeyhole, LogOut, MessageCircleHeart, RotateCcw, ShieldCheck, UserRound } from "lucide-react";
import { toast } from "sonner";
import { Link } from "wouter";
import { AppShell, CoupleAvatars } from "@/components/Shared";
import { api } from "@/lib/api";
import { downloadBackup, type BackupProgress } from "@/lib/backup";
import { resetDemo } from "@/lib/demo";
import { countChars, daysTogether, firstLetter, formatLongDate } from "@/lib/diary";
import { errorMessage, hasCode } from "@/lib/errors";
import { useToday } from "@/lib/hooks";
import { inviteLink } from "@/lib/invite";
import { useSession, useSpace } from "@/lib/session";
import { readStore, writeStore } from "@/lib/storage";
import type { Couple, User } from "@/lib/types";

const REMINDER_KEY = "ourlog.reminders";

export default function OurSpace() {
  const { couple, partner, user } = useSpace();
  const { demo } = useSession();
  const today = useToday();
  return (
    <AppShell title="우리">
      <div className="space-page-head"><span className="eyebrow">A SPACE FOR TWO</span><h1>우리의 공간</h1><p>둘만의 기록과 설정을 살펴봐요.</p></div>
      <section className="space-hero"><div className="space-hero-orbit space-hero-orbit--one" /><div className="space-hero-orbit space-hero-orbit--two" /><div className="space-hero-content"><span className="space-kicker">OurLog · 아워로그</span><h2>{partner ? <>둘이 함께 만든<br />작은 기록장</> : <>둘이 함께 채울<br />작은 기록장</>}</h2><p className="wrap-anywhere">{partner ? `${user.nickname}님과 ${partner.nickname}님만 볼 수 있어요.` : "아직 나만 볼 수 있어요."}</p>{demo && <Link href="/invite" className="space-invite-link"><Link2 size={15} /> 초대 화면 보기</Link>}</div><div className="space-hero-avatars"><CoupleAvatars /><span className="space-heart-float"><Heart fill="currentColor" size={18} /></span></div>{couple.started_on && <div className="space-hero-bottom"><span><i /> 함께한 지</span><strong>{daysTogether(couple.started_on, today).toLocaleString()}일</strong></div>}</section>
      <section className="space-members-card">
        <div className="section-heading"><div><span className="eyebrow">OUR PEOPLE</span><h2>함께하는 사람</h2></div><span className="members-count">{couple.members.length} / 2</span></div>
        <div className="member-row"><span className="member-avatar member-avatar--peach" aria-hidden="true">{firstLetter(user.nickname)}</span><span className="member-info"><strong>{user.nickname}</strong><small>나</small></span></div>
        {partner ? <div className="member-row"><span className="member-avatar member-avatar--lilac" aria-hidden="true">{firstLetter(partner.nickname)}</span><span className="member-info"><strong>{partner.nickname}</strong><small>함께 기록하는 사람</small></span><span className="member-status member-status--active"><i /> 함께 쓰는 중</span></div>
          : demo ? <div className="member-row"><span className="member-info"><strong>아직 상대가 없어요</strong><small>데모에서는 초대 화면을 둘러볼 수 있어요.</small></span></div> : <InvitePartner />}
      </section>
      <Settings />
      <LeaveSpace />
      <div className="space-end-note"><MessageCircleHeart size={16} /> 너와 나의 오늘이 차곡차곡 쌓이는 둘만의 기록 공간</div>
    </AppShell>
  );
}

function InvitePartner() {
  const { refresh } = useSession();
  const [invite, setInvite] = useState<{ link: string; expires: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function create() {
    setBusy(true);
    try {
      const { token, expires_at } = await api<{ token: string; expires_at: string }>("POST", "/api/couple/invites");
      setInvite({ link: inviteLink(token), expires: new Intl.DateTimeFormat("ko-KR", { month: "long", day: "numeric", hour: "numeric", minute: "2-digit" }).format(new Date(expires_at)) });
    } catch (error) {
      if (hasCode(error, "COUPLE_FULL")) void refresh(); // 그사이 상대가 들어왔다.
      else toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(invite!.link);
      toast.success("초대 링크를 복사했어요.");
    } catch {
      toast.error("복사하지 못했어요. 링크를 길게 눌러 직접 복사해 주세요.");
    }
  }

  return (
    <div className="member-invite">
      <p className="invite-notice">상대가 들어오면 <b>지금까지 이 공간에 쓴 기록도 함께 보여요.</b> 링크를 가진 사람은 누구나 한 번 들어올 수 있으니 상대에게만 보내 주세요.</p>
      {invite ? <div className="setting-form"><label htmlFor="invite-link">초대 링크 · {invite.expires}까지, 한 번만 쓸 수 있어요<input id="invite-link" readOnly value={invite.link} onFocus={(event) => event.target.select()} /></label><button type="button" className="button button-primary" onClick={() => void copy()}>복사</button></div> : null}
      <button type="button" className={`button ${invite ? "button-quiet" : "button-primary"}`} disabled={busy} onClick={() => void create()}><Link2 size={16} /> {invite ? "새 링크 만들기 (이전 링크는 못 쓰게 돼요)" : "초대 링크 만들기"}</button>
    </div>
  );
}

/** 누르면 아래에 입력칸이 펼쳐지는 설정 한 줄 */
function EditableRow({ icon, title, value, children }: { icon: ReactNode; title: string; value: string; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="setting-row setting-row--button" aria-expanded={open} onClick={() => setOpen(!open)}>{icon}<span className="setting-copy"><strong>{title}</strong><small className="wrap-anywhere">{value}</small></span><ChevronRight size={17} /></button>
      {open && children(() => setOpen(false))}
    </>
  );
}

function NameForm({ close }: { close: () => void }) {
  const { user, setUser, refresh } = useSession();
  const [name, setName] = useState(user!.nickname);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const nickname = name.trim();
    if (!nickname || countChars(nickname) > 30) return setError("이름은 1자에서 30자까지 쓸 수 있어요.");
    setBusy(true);
    try {
      setUser(await api<User>("PATCH", "/api/auth/me", { nickname }));
      void refresh();
      toast.success("이름을 바꿨어요.");
      close();
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  return (
    <form className="setting-form" onSubmit={submit} noValidate><label htmlFor="profile-name">이름<input id="profile-name" autoComplete="nickname" value={name} onChange={(event) => { setName(event.target.value); setError(""); }} aria-invalid={Boolean(error)} aria-describedby={error ? "profile-name-error" : undefined} /></label><button type="submit" className="button button-primary" disabled={busy}>저장</button>{error && <p className="field-error" id="profile-name-error" role="alert">{error}</p>}</form>
  );
}

function StartedOnForm({ close }: { close: () => void }) {
  const { couple, setCouple } = useSession();
  const today = useToday();
  const [date, setDate] = useState(couple!.started_on ?? "");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (date > today) return setError("오늘까지의 날짜를 골라 주세요.");
    setBusy(true);
    try {
      setCouple(await api<Couple>("PATCH", "/api/couple", { started_on: date || null }));
      toast.success("시작한 날을 저장했어요.");
      close();
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  return (
    <form className="setting-form" onSubmit={submit} noValidate><label htmlFor="couple-started-on">우리가 시작한 날<input id="couple-started-on" type="date" min="1900-01-01" max={today} value={date} onChange={(event) => { setDate(event.target.value); setError(""); }} aria-invalid={Boolean(error)} aria-describedby={error ? "started-on-error" : undefined} /></label><button type="submit" className="button button-primary" disabled={busy}>저장</button>{error && <p className="field-error" id="started-on-error" role="alert">{error}</p>}</form>
  );
}

function BackupRow() {
  const { couple } = useSpace();
  const today = useToday();
  const [progress, setProgress] = useState<BackupProgress | null>(null);

  async function start() {
    setProgress({ done: 0, total: 0 });
    try {
      const result = await downloadBackup(couple, today, setProgress);
      const summary = `일기 ${result.entries}개, 사진 ${result.photos}장${result.parts > 1 ? ` · 파일 ${result.parts}개로 나눴어요` : ""}`;
      if (result.missing) toast.warning(`사진 ${result.missing}장은 받지 못했어요.`, { description: `${summary}. 잠시 후 다시 받아 주세요.`, duration: 10_000 });
      else toast.success("백업 파일을 저장했어요.", { description: summary });
    } catch (error) {
      toast.error(`백업하지 못했어요. ${errorMessage(error)}`);
    } finally {
      setProgress(null);
    }
  }

  return (
    <button type="button" className="setting-row setting-row--button" disabled={progress !== null} onClick={() => void start()}><span className="setting-icon setting-icon--yellow"><Download size={17} /></span><span className="setting-copy"><strong>우리 기록 내려받기</strong><small aria-live="polite">{progress ? `받는 중이에요. 사진 ${progress.done} / ${progress.total}장` : "두 사람의 일기와 사진을 ZIP 파일로 저장해요"}</small></span><ChevronRight size={17} /></button>
  );
}

function Settings() {
  const { user, couple, partner } = useSpace();
  const { demo, logout, endDemo, refresh } = useSession();
  const [reminders, setReminders] = useState(() => readStore("localStorage", REMINDER_KEY) === "on");

  function toggleReminders() {
    const next = !reminders;
    writeStore("localStorage", REMINDER_KEY, next ? "on" : null);
    setReminders(next);
    toast.message(next ? "알림을 받는 것으로 저장했어요." : "알림을 받지 않는 것으로 저장했어요.", { description: "알림 보내기는 아직 준비 중이라 실제로 오지는 않아요." });
  }
  async function reset() {
    if (!window.confirm("데모를 처음 상태로 되돌릴까요? 이 브라우저에 쓴 데모 기록이 모두 지워져요.")) return;
    resetDemo();
    await refresh();
    toast.success("데모를 처음 상태로 되돌렸어요.");
  }

  return (
    <section className="space-settings-card">
      <div className="section-heading"><div><span className="eyebrow">PREFERENCES</span><h2>설정</h2></div></div>
      <button type="button" className="setting-row setting-row--button" role="switch" aria-checked={reminders} onClick={toggleReminders}><span className="setting-icon setting-icon--peach"><Bell size={17} /></span><span className="setting-copy"><strong>새 기록 알림</strong><small>준비 중이에요. 지금은 이 브라우저에 설정만 저장돼요</small></span><span className={`switch ${reminders ? "is-on" : ""}`}><i /></span></button>
      <EditableRow icon={<span className="setting-icon setting-icon--lilac"><UserRound size={17} /></span>} title="내 이름" value={user.nickname}>{(close) => <NameForm close={close} />}</EditableRow>
      <EditableRow icon={<span className="setting-icon setting-icon--peach"><CalendarHeart size={17} /></span>} title="우리가 시작한 날" value={couple.started_on ? formatLongDate(couple.started_on) : "아직 정하지 않았어요"}>{(close) => <StartedOnForm close={close} />}</EditableRow>
      <div className="setting-row"><span className="setting-icon setting-icon--yellow"><ShieldCheck size={17} /></span><span className="setting-copy"><strong>공간 공개 범위</strong><small>{partner ? "함께하는 두 사람만 볼 수 있어요" : "지금은 나만, 초대한 뒤에는 둘만 볼 수 있어요"}</small></span><LockKeyhole size={16} /></div>
      {!demo && <BackupRow />}
      <Link href="/archive" className="setting-row setting-row--button"><span className="setting-icon setting-icon--lilac"><Archive size={17} /></span><span className="setting-copy"><strong>지난 기록 보관함</strong><small>닫힌 공간에서 내가 쓴 기록</small></span><ChevronRight size={17} /></Link>
      {demo ? <>
        <button type="button" className="setting-row setting-row--button" onClick={() => void reset()}><span className="setting-icon setting-icon--yellow"><RotateCcw size={17} /></span><span className="setting-copy"><strong>데모 처음 상태로</strong><small>샘플 기록으로 되돌려요</small></span><ChevronRight size={17} /></button>
        <button type="button" className="setting-row setting-row--button" onClick={() => void endDemo()}><span className="setting-icon setting-icon--peach"><LogOut size={17} /></span><span className="setting-copy"><strong>데모 끝내기</strong><small>데모 기록은 이 브라우저에 남아 있어요</small></span><ChevronRight size={17} /></button>
      </> : <button type="button" className="setting-row setting-row--button" onClick={() => logout().catch((error) => toast.error(errorMessage(error)))}><span className="setting-icon setting-icon--peach"><LogOut size={17} /></span><span className="setting-copy"><strong>로그아웃</strong><small className="wrap-anywhere">{user.email} · 이 기기에서만 로그아웃돼요</small></span><ChevronRight size={17} /></button>}
    </section>
  );
}

function LeaveSpace() {
  const { demo, setCouple } = useSession();
  const { partner } = useSpace();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  async function leave() {
    setBusy(true);
    try {
      await api("DELETE", "/api/couple/members/me");
    } catch (error) {
      if (!hasCode(error, "NO_COUPLE")) {
        toast.error(errorMessage(error));
        setBusy(false);
        return;
      }
    }
    toast.success(demo ? "데모 공간을 나갔어요. 실제 계정은 바뀌지 않았어요." : "공간을 나갔어요. 내가 쓴 기록은 보관함에 있어요.");
    setCouple(null);
  }

  return (
    <section className="space-bottom-actions">
      {asking ? (
        <div className="conflict-card leave-confirm" role="alertdialog" aria-labelledby="leave-title" aria-describedby="leave-text">
          <h2 id="leave-title">{demo ? "데모 공간을 나갈까요?" : "정말 공간을 나갈까요?"}</h2>
          <p id="leave-text">공간이 닫히고 {partner ? "두 사람 모두" : "더 이상"} 이곳의 기록을 볼 수 없어요. 각자 자기가 쓴 기록만 보관함에서 볼 수 있고, <b>되돌릴 수 없어요.</b>{demo && " 데모라서 실제 계정이나 공간은 바뀌지 않아요."}</p>
          <div className="conflict-actions"><button type="button" autoFocus className="button button-secondary" disabled={busy} onClick={() => setAsking(false)}>취소</button><button type="button" className="button button-primary" disabled={busy} onClick={() => void leave()}>공간 닫고 나가기</button></div>
        </div>
      ) : <button type="button" className="space-danger-action" onClick={() => setAsking(true)}><LogOut size={16} /> 공간 나가기 <ChevronRight size={16} /></button>}
    </section>
  );
}
