import type { ReactNode } from "react";
import { Toaster } from "sonner";
import { Redirect, Route, Switch, useLocation, useSearch } from "wouter";
import ErrorBoundary from "@/components/ErrorBoundary";
import { LoadError, Loading } from "@/components/Shared";
import { safeNext } from "@/lib/next";
import { SessionProvider, useSession } from "@/lib/session";
import Archive from "@/pages/Archive";
import CalendarPage from "@/pages/Calendar";
import CreateSpace from "@/pages/CreateSpace";
import EntryDetail from "@/pages/EntryDetail";
import Home from "@/pages/Home";
import Invite from "@/pages/Invite";
import Login from "@/pages/Login";
import NotFound from "@/pages/NotFound";
import OurSpace from "@/pages/OurSpace";
import Signup from "@/pages/Signup";
import WriteEntry from "@/pages/WriteEntry";

function Private({ children }: { children: ReactNode }) {
  const { user } = useSession();
  const [location] = useLocation();
  const search = useSearch();
  if (user) return children;
  const here = location + (search ? `?${search}` : "");
  return <Redirect to={here === "/" ? "/login" : `/login?next=${encodeURIComponent(here)}`} replace />;
}

/** 일기는 함께 쓰는 공간 안에만 있다. 공간이 없으면 만들기 화면을 보여준다. */
function InSpace({ children }: { children: ReactNode }) {
  const { couple } = useSession();
  return <Private>{couple ? children : <CreateSpace />}</Private>;
}

/** 데모를 보다가 실제 계정으로 로그인할 수 있도록 데모는 막지 않는다. */
function GuestOnly({ children }: { children: ReactNode }) {
  const { user, demo } = useSession();
  const search = useSearch();
  return user && !demo ? <Redirect to={safeNext(search)} replace /> : children;
}

function Router() {
  const { status, user, refresh } = useSession();
  if (status === "loading") return <div className="plain"><main><Loading /></main></div>;
  if (status === "error") return <div className="plain"><main><LoadError error={null} message="서버에 연결하지 못했어요." onRetry={() => void refresh()} /></main></div>;
  return (
    // 계정이 바뀌면 앞 사람의 화면 상태가 남지 않게 모두 새로 그린다.
    <Switch key={user?.id ?? "guest"}>
      <Route path="/login"><GuestOnly><Login /></GuestOnly></Route>
      <Route path="/signup"><GuestOnly><Signup /></GuestOnly></Route>
      <Route path="/invite"><Invite /></Route>
      <Route path="/archive"><Private><Archive /></Private></Route>
      <Route path="/calendar"><InSpace><CalendarPage /></InSpace></Route>
      <Route path="/write"><InSpace><WriteEntry /></InSpace></Route>
      <Route path="/entry/:id">{({ id }) => <InSpace><EntryDetail id={id} /></InSpace>}</Route>
      <Route path="/our-space"><InSpace><OurSpace /></InSpace></Route>
      <Route path="/"><InSpace><Home /></InSpace></Route>
      <Route component={NotFound} />
    </Switch>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <Toaster position="top-center" />
      <SessionProvider><Router /></SessionProvider>
    </ErrorBoundary>
  );
}
