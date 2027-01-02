import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, findCouple, serverRequest, SESSION_CHANGED } from "./api";
import { isDemo, setDemo } from "./demo";
import { clearDraft } from "./diary";
import { ApiError } from "./errors";
import { removeDevice } from "./push";
import type { Couple, User } from "./types";

type State = {
  status: "loading" | "error" | "ready";
  user: User | null;
  /** null이면 아직 함께 쓰는 공간이 없다. */
  couple: Couple | null;
  demo: boolean;
};
type SessionValue = State & {
  refresh: () => Promise<void>;
  setCouple: (couple: Couple | null) => void;
  setUser: (user: User) => void;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, nickname: string) => Promise<void>;
  logout: () => Promise<void>;
  startDemo: () => Promise<void>;
  endDemo: () => Promise<void>;
};
const SessionContext = createContext<SessionValue | null>(null);
const guest: State = { status: "ready", user: null, couple: null, demo: false };

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ ...guest, status: "loading" });
  const latest = useRef(0);

  const refresh = useCallback(async () => {
    const turn = ++latest.current; // 늦게 도착한 옛 응답은 버린다.
    const demo = isDemo();
    let next: State;
    try {
      const user = await api<User>("GET", "/api/auth/me");
      next = { status: "ready", user, couple: await findCouple(), demo };
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) next = guest;
      else {
        // 이미 화면을 쓰는 중이면 잠깐 끊긴 것으로 로그아웃시키지 않는다.
        if (turn === latest.current) setState((now) => (now.status === "ready" ? now : { ...now, status: "error" }));
        return;
      }
    }
    if (turn === latest.current) setState(next);
  }, []);

  useEffect(() => {
    void refresh();
    // 다른 탭에서 로그아웃했거나 상대가 공간에 들어오거나 나갔을 수 있다.
    const onVisible = () => document.visibilityState === "visible" && void refresh();
    let checking = false;
    const onChanged = async () => {
      if (checking) return; // refresh의 401이 다시 이 이벤트를 부른다.
      checking = true;
      await refresh();
      checking = false;
    };
    window.addEventListener(SESSION_CHANGED, onChanged);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.removeEventListener(SESSION_CHANGED, onChanged);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [refresh]);

  const value = useMemo<SessionValue>(() => {
    const enter = async (path: string, body: object) => {
      await serverRequest<User>("POST", path, body);
      setDemo(false);
      await refresh();
    };
    return {
      ...state,
      refresh,
      setCouple: (couple) => setState((now) => ({ ...now, couple })),
      setUser: (user) => setState((now) => ({ ...now, user })),
      login: (email, password) => enter("/api/auth/login", { email, password }),
      signup: (email, password, nickname) => enter("/api/auth/signup", { email, password, nickname }),
      logout: async () => {
        await removeDevice(); // 로그아웃한 기기에는 알림이 오지 않게 한다.
        await serverRequest("POST", "/api/auth/logout");
        clearDraft();
        latest.current++;
        setState(guest);
      },
      startDemo: async () => {
        if (!setDemo(true)) throw new ApiError(507, "DEMO_FULL", "이 브라우저에서는 저장 공간을 쓸 수 없어 데모를 열지 못했어요.");
        await refresh();
      },
      endDemo: async () => {
        setDemo(false);
        await refresh();
      },
    };
  }, [state, refresh]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession must be used inside SessionProvider");
  return value;
}

/** 함께 쓰는 공간이 있어야 열리는 화면에서만 쓴다. */
export function useSpace() {
  const { user, couple } = useSession();
  if (!user || !couple) throw new Error("useSpace must be used inside a space");
  return { user, couple, partner: couple.members.find((member) => !member.is_me) ?? null };
}
