import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { toast } from "sonner";
import { Link } from "wouter";
import { AppFrame } from "@/components/AppFrame";
import { api } from "@/lib/api";
import { downloadBackup, type BackupProgress } from "@/lib/backup";
import { resetDemo } from "@/lib/demo";
import { countChars, daysTogether, formatLongDate } from "@/lib/diary";
import { errorMessage, hasCode } from "@/lib/errors";
import { useToday } from "@/lib/hooks";
import { inviteLink } from "@/lib/invite";
import { useSession, useSpace } from "@/lib/session";
import { loadPush, needsHomeScreen, savePush, type PushState } from "@/lib/push";
import { getTheme, setTheme, type Theme } from "@/lib/theme";
import type { Couple, User } from "@/lib/types";

export default function OurSpace() {
  const { couple, partner, user } = useSpace();
  const { demo } = useSession();
  const today = useToday();
  return (
    <AppFrame active="/our-space" label="우리">
      <div className="space-layout">
        <section>
          <h1 className="space-title">{couple.started_on ? `함께한 지 ${daysTogether(couple.started_on, today).toLocaleString()}일` : "우리의 공간"}</h1>
          <h2 className="space-heading">함께하는 사람 {couple.members.length} / 2</h2>
          <div className="space-row"><span className="space-copy"><strong>{user.nickname}</strong></span><span className="space-value">나</span></div>
          {partner ? <div className="space-row"><span className="space-copy"><strong>{partner.nickname}</strong></span><span className="space-value">함께 쓰는 중</span></div>
            : demo ? <p className="state">아직 상대가 없어요. 데모에서는 초대 화면을 둘러볼 수 있어요.</p> : <InvitePartner />}
          {demo && <Link href="/invite" className="text-action">초대 화면 보기</Link>}
        </section>
        <div>
          <Settings />
          <LeaveSpace />
        </div>
      </div>
    </AppFrame>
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
    <div className="space-invite">
      <p className="plain-text">상대가 들어오면 <b>지금까지 이 공간에 쓴 기록도 함께 보여요.</b> 링크를 가진 사람은 누구나 한 번 들어올 수 있으니 상대에게만 보내 주세요.</p>
      {invite && (
        <div className="field">
          <label htmlFor="invite-link">초대 링크 · {invite.expires}까지, 한 번만 쓸 수 있어요</label>
          <div className="field-row">
            <input id="invite-link" readOnly value={invite.link} onFocus={(event) => event.target.select()} />
            <button type="button" className="text-action" onClick={() => void copy()}>복사</button>
          </div>
        </div>
      )}
      <button type="button" className={invite ? "text-action" : "main-action"} disabled={busy} onClick={() => void create()}>{invite ? "새 링크 만들기 (이전 링크는 못 쓰게 돼요)" : "초대 링크 만들기"}</button>
    </div>
  );
}

/** 누르면 아래에 입력칸이 펼쳐지는 설정 한 줄 */
function EditableRow({ title, value, children }: { title: string; value: string; children: (close: () => void) => ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="space-row" aria-expanded={open} onClick={() => setOpen(!open)}><Copy title={title}>{value}</Copy><span className="space-value">{open ? "닫기" : "바꾸기"}</span></button>
      {open && children(() => setOpen(false))}
    </>
  );
}

function Copy({ title, children }: { title: string; children: ReactNode }) {
  return <span className="space-copy"><strong>{title}</strong><small>{children}</small></span>;
}

const themes: { value: Theme; label: string }[] = [
  { value: "system", label: "기기 설정대로" },
  { value: "light", label: "라이트" },
  { value: "dark", label: "다크" },
];

function ThemeRow() {
  const [theme, setChosen] = useState(getTheme);
  return (
    <fieldset className="space-theme">
      <legend>화면 모드</legend>
      {themes.map(({ value, label }) => (
        <label className="check" key={value}><input type="radio" name="theme" value={value} checked={theme === value} onChange={() => { setTheme(value); setChosen(value); }} />{label}</label>
      ))}
    </fieldset>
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
    <form className="field space-form" onSubmit={submit} noValidate>
      <label htmlFor="profile-name">이름</label>
      <div className="field-row">
        <input id="profile-name" autoComplete="nickname" value={name} onChange={(event) => { setName(event.target.value); setError(""); }} aria-invalid={Boolean(error)} aria-describedby={error ? "profile-name-error" : undefined} />
        <button type="submit" className="text-action" disabled={busy}>저장</button>
      </div>
      {error && <p className="form-error" id="profile-name-error" role="alert">{error}</p>}
    </form>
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
    <form className="field space-form" onSubmit={submit} noValidate>
      <label htmlFor="couple-started-on">우리가 시작한 날</label>
      <div className="field-row">
        <input id="couple-started-on" type="date" min="1900-01-01" max={today} value={date} onChange={(event) => { setDate(event.target.value); setError(""); }} aria-invalid={Boolean(error)} aria-describedby={error ? "started-on-error" : undefined} />
        <button type="submit" className="text-action" disabled={busy}>저장</button>
      </div>
      {error && <p className="form-error" id="started-on-error" role="alert">{error}</p>}
    </form>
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
    <button type="button" className="space-row" disabled={progress !== null} onClick={() => void start()}><span className="space-copy"><strong>우리 기록 내려받기</strong><small aria-live="polite">{progress ? `받는 중이에요. 사진 ${progress.done} / ${progress.total}장` : "두 사람의 일기와 사진을 ZIP 파일로 저장해요"}</small></span></button>
  );
}

/** 알림은 계정이 아니라 지금 쓰는 기기마다 켠다. */
function NotificationRows() {
  const [push, setPush] = useState<PushState | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let current = true;
    loadPush().then((state) => current && setPush(state), () => current && setFailed(true));
    return () => {
      current = false;
    };
  }, []);

  if (failed || push?.publicKey === null) {
    const reason = failed ? "알림 설정을 불러오지 못했어요. 잠시 후 다시 열어 주세요." : needsHomeScreen() ? "공유 버튼을 눌러 홈 화면에 추가한 뒤, 그 아이콘으로 열면 켤 수 있어요" : "이 브라우저에서는 알림을 받을 수 없어요";
    return <div className="space-row"><Copy title="알림">{reason}</Copy></div>;
  }

  async function toggle(key: "reminder" | "partner") {
    if (!push) return;
    const next = { ...push, [key]: !push[key] };
    setBusy(true);
    try {
      await savePush(next);
      setPush(next);
      toast.success(next[key] ? "이 기기에서 알림을 켰어요." : "이 기기에서 알림을 껐어요.");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  }

  const row = (key: "reminder" | "partner", title: string, text: string) => (
    <button type="button" className="space-row" role="switch" aria-checked={Boolean(push?.[key])} disabled={!push || busy} onClick={() => void toggle(key)}><Copy title={title}>{text}</Copy><span className="space-value">{push?.[key] ? "켜짐" : "꺼짐"}</span></button>
  );
  return (
    <>
      {row("reminder", "저녁 알림", "오늘 기록이 없으면 저녁 8시에서 9시 사이에 알려줘요")}
      {row("partner", "상대의 새 기록 알림", "상대가 일기를 쓰면 알려줘요")}
    </>
  );
}

function Settings() {
  const { user, couple, partner } = useSpace();
  const { demo, logout, endDemo, refresh } = useSession();

  async function reset() {
    if (!window.confirm("데모를 처음 상태로 되돌릴까요? 이 브라우저에 쓴 데모 기록이 모두 지워져요.")) return;
    resetDemo();
    await refresh();
    toast.success("데모를 처음 상태로 되돌렸어요.");
  }

  return (
    <section>
      <h2 className="space-heading">설정</h2>
      <ThemeRow />
      <EditableRow title="내 이름" value={user.nickname}>{(close) => <NameForm close={close} />}</EditableRow>
      <EditableRow title="우리가 시작한 날" value={couple.started_on ? formatLongDate(couple.started_on) : "아직 정하지 않았어요"}>{(close) => <StartedOnForm close={close} />}</EditableRow>
      {!demo && <NotificationRows />}
      <div className="space-row"><Copy title="공간 공개 범위">{partner ? "함께하는 두 사람만 볼 수 있어요" : "지금은 나만, 초대한 뒤에는 둘만 볼 수 있어요"}</Copy></div>
      {!demo && <BackupRow />}
      <Link href="/archive" className="space-row"><Copy title="지난 기록 보관함">닫힌 공간에서 내가 쓴 기록</Copy></Link>
      {demo ? <>
        <button type="button" className="space-row" onClick={() => void reset()}><Copy title="데모 처음 상태로">샘플 기록으로 되돌려요</Copy></button>
        <button type="button" className="space-row" onClick={() => void endDemo()}><Copy title="데모 끝내기">데모 기록은 이 브라우저에 남아 있어요</Copy></button>
      </> : <button type="button" className="space-row" onClick={() => logout().catch((error) => toast.error(errorMessage(error)))}><Copy title="로그아웃">{user.email} · 이 기기에서만 로그아웃돼요</Copy></button>}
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

  if (!asking) return <button type="button" className="space-row" onClick={() => setAsking(true)}><span className="space-copy"><strong>공간 나가기</strong></span></button>;
  return (
    <div className="space-leave" role="alertdialog" aria-labelledby="leave-title" aria-describedby="leave-text">
      <h2 id="leave-title">{demo ? "데모 공간을 나갈까요?" : "정말 공간을 나갈까요?"}</h2>
      <p id="leave-text">공간이 닫히고 {partner ? "두 사람 모두" : "더 이상"} 이곳의 기록을 볼 수 없어요. 각자 자기가 쓴 기록만 보관함에서 볼 수 있고, <b>되돌릴 수 없어요.</b>{demo && " 데모라서 실제 계정이나 공간은 바뀌지 않아요."}</p>
      <div><button type="button" autoFocus className="text-action" disabled={busy} onClick={() => setAsking(false)}>취소</button><button type="button" className="text-action" disabled={busy} onClick={() => void leave()}>공간 닫고 나가기</button></div>
    </div>
  );
}
