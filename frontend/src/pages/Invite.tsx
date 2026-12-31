import { useEffect, useState } from "react";
import { ArrowRight, Heart, LockKeyhole, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Link, useLocation } from "wouter";
import { Avatars, CardPage, LoadError, Loading } from "@/components/Shared";
import { api, serverRequest } from "@/lib/api";
import { errorMessage, hasCode } from "@/lib/errors";
import { useLoad } from "@/lib/hooks";
import { forgetInviteToken, takeInviteToken } from "@/lib/invite";
import { useSession } from "@/lib/session";
import type { Couple } from "@/lib/types";

export default function Invite() {
  const { user, demo } = useSession();
  const [token, setToken] = useState(takeInviteToken);
  useEffect(() => {
    // 같은 탭에서 다른 초대 링크를 연 경우
    const onHash = () => window.location.hash.length > 1 && setToken(takeInviteToken());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  if (token) return <RealInvite key={token} token={token} />;
  return user && !demo ? <NoToken /> : <DemoInvite />;
}

function InviteLetter({ inviter }: { inviter: string }) {
  const { user } = useSession();
  return (
    <>
      <div className="invite-sparkles"><Sparkles size={17} /><span>JUST FOR TWO</span></div>
      <div className="invite-avatars"><Avatars me={user?.nickname ?? "나"} partner={inviter} /><span className="invite-heart"><Heart size={15} fill="currentColor" /></span></div>
      <span className="invite-kicker">초대장이 도착했어요</span>
      <h1><b>{inviter}</b>님이<br />둘만의 공간에 초대했어요.</h1>
      <p className="invite-description">초대를 수락하면 사진과 글을 함께 기록하고<br className="desktop-break" /> 달력에서 둘의 추억을 모아볼 수 있어요.</p>
      <div className="invite-preview-row"><div className="invite-preview-photo" /><div><strong>OurLog</strong><small>둘만 볼 수 있는 커플 다이어리</small></div><LockKeyhole size={16} /></div>
    </>
  );
}

function RealInvite({ token }: { token: string }) {
  const { user, couple, demo, endDemo, setCouple, refresh } = useSession();
  const [, navigate] = useLocation();
  const [busy, setBusy] = useState(false);
  const { data, error, reload } = useLoad(
    () => serverRequest<{ inviter_nickname: string; expires_at: string }>("POST", "/api/invites/check", { token }),
    [token],
  );

  // 실제 초대는 데모가 아닌 실제 계정으로만 받는다.
  useEffect(() => {
    if (demo) void endDemo();
  }, [demo, endDemo]);

  async function accept() {
    setBusy(true);
    try {
      const joined = await serverRequest<Couple>("POST", "/api/invites/accept", { token });
      forgetInviteToken();
      setCouple(joined);
      toast.success("이제 함께 기록할 수 있어요.");
      navigate("/");
    } catch (failure) {
      toast.error(errorMessage(failure));
      if (hasCode(failure, "INVITE_INVALID")) reload();
      if (hasCode(failure, "ALREADY_IN_COUPLE")) void refresh();
      setBusy(false);
    }
  }

  if (hasCode(error, "INVITE_INVALID") || hasCode(error, "VALIDATION_ERROR")) {
    return (
      <CardPage>
        <h1>사용할 수 없는 초대예요.</h1>
        <p className="invite-description">초대는 한 번만 쓸 수 있고 7일이 지나면 만료돼요.<br />상대에게 새 초대 링크를 부탁해 주세요.</p>
        <div className="card-links"><Link href="/" onClick={() => forgetInviteToken()}>홈으로 가기</Link></div>
      </CardPage>
    );
  }
  if (error) return <CardPage><LoadError error={error} onRetry={reload} /></CardPage>;
  if (!data || demo) return <CardPage><Loading /></CardPage>;

  return (
    <CardPage>
      <InviteLetter inviter={data.inviter_nickname} />
      {!user ? <>
        <Link className="button button-primary invite-accept" href="/signup?next=/invite">회원가입하고 참여하기 <ArrowRight size={17} /></Link>
        <p className="invite-login">이미 계정이 있다면 <Link href="/login?next=/invite">로그인</Link></p>
      </> : couple ? <>
        <p className="invite-notice" role="status">{couple.members.length === 2 ? "이미 두 사람이 함께 쓰는 공간이 있어요. 한 사람은 한 공간에만 있을 수 있어요." : "내가 만든 공간이 있어서 바로 참여할 수 없어요. 우리 공간에서 나간 뒤 이 초대를 다시 열어 주세요. 지금까지 쓴 기록은 보관함으로 옮겨져요."}</p>
        <Link className="button button-secondary" href="/our-space">우리 공간으로 가기</Link>
      </> : <>
        <button className="button button-primary invite-accept" type="button" disabled={busy} onClick={() => void accept()}>{busy ? "참여하는 중…" : "초대 수락하기"} <ArrowRight size={17} /></button>
        <p className="invite-privacy"><LockKeyhole size={13} /> 이 공간은 두 사람만 볼 수 있어요.</p>
      </>}
    </CardPage>
  );
}

function DemoInvite() {
  const { demo, startDemo, setCouple } = useSession();
  const [, navigate] = useLocation();

  async function accept() {
    try {
      if (!demo) await startDemo();
      setCouple(await api<Couple>("POST", "/api/invites/accept"));
      toast.message("데모 공간에 들어왔어요.", { description: "실제 초대를 수락한 것은 아니에요." });
      navigate("/");
    } catch (error) {
      toast.error(errorMessage(error));
    }
  }

  return (
    <CardPage>
      <InviteLetter inviter="민준" />
      <button className="button button-primary invite-accept" type="button" onClick={() => void accept()}>데모 초대 수락해 보기 <ArrowRight size={17} /></button>
      <p className="invite-login">실제로 시작하려면 <Link href="/signup">회원가입</Link></p>
      <p className="auth-footnote invite-footnote">이 화면은 데모예요. 실제 초대는 상대가 보낸 초대 링크로 열려요.</p>
    </CardPage>
  );
}

function NoToken() {
  return (
    <CardPage>
      <h1>초대 링크로 열어 주세요.</h1>
      <p className="invite-description">상대가 보낸 링크 전체를 눌러야 초대를 확인할 수 있어요.<br />내가 초대하려면 우리 공간에서 링크를 만들어 주세요.</p>
      <div className="card-links"><Link href="/our-space">우리 공간으로 가기</Link></div>
    </CardPage>
  );
}
