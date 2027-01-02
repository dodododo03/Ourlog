import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Link } from "wouter";
import { PlainPage } from "@/components/AppFrame";
import { api } from "@/lib/api";
import { errorMessage, hasCode } from "@/lib/errors";
import { useToday } from "@/lib/hooks";
import { useSession } from "@/lib/session";
import type { Couple } from "@/lib/types";

/** 로그인했지만 아직 함께 쓰는 공간이 없을 때 */
export default function CreateSpace() {
  const { demo, setCouple, refresh, logout } = useSession();
  const today = useToday();
  const [startedOn, setStartedOn] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      setCouple(await api<Couple>("POST", "/api/couple", { started_on: startedOn || null }));
      toast.success("우리 공간을 만들었어요.");
    } catch (error) {
      // 다른 탭이나 기기에서 이미 만들었다.
      if (hasCode(error, "ALREADY_IN_COUPLE")) void refresh();
      else toast.error(errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <PlainPage>
      <h1>둘만의 공간을 만들어 볼까요?</h1>
      <p className="plain-text">혼자 먼저 기록을 시작하고, 상대는 나중에 초대해도 괜찮아요. 초대를 받았다면 공간을 만들지 말고, 받은 초대 링크를 열어 주세요.</p>
      <form onSubmit={submit}>
        <div className="field">
          <label htmlFor="started-on">우리가 시작한 날 (선택)</label>
          <input id="started-on" type="date" min="1900-01-01" max={today} value={startedOn} onChange={(event) => setStartedOn(event.target.value)} />
        </div>
        <button type="submit" className="main-action" disabled={busy}>{busy ? "만드는 중…" : "우리 공간 만들기"}</button>
      </form>
      <div className="plain-links">
        <Link className="text-action" href="/archive">지난 기록 보관함</Link>
        {/* 데모 끝내기는 위쪽 데모 안내에 있다. */}
        {!demo && <button className="text-action" type="button" onClick={() => logout().catch((error) => toast.error(errorMessage(error)))}>로그아웃</button>}
      </div>
    </PlainPage>
  );
}
