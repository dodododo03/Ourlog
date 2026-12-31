import { useCallback, useEffect, useRef, useState, type DependencyList } from "react";
import { dateKey } from "./diary";

type LoadState<T> = { data?: T; error?: unknown };

/**
 * deps가 바뀔 때마다 다시 불러온다. 늦게 도착한 옛 응답은 버린다.
 * live면 화면으로 돌아왔을 때도 조용히 새로 불러와 상대가 쓴 기록을 보여준다.
 */
export function useLoad<T>(load: () => Promise<T>, deps: DependencyList, live = false) {
  const [state, setState] = useState<LoadState<T>>({});
  const [attempt, setAttempt] = useState(0);
  const loadedFor = useRef<string>(undefined);
  useEffect(() => {
    let current = true;
    const key = JSON.stringify(deps);
    if (loadedFor.current !== key) setState({});
    loadedFor.current = key;
    load().then(
      (data) => current && setState({ data }),
      // 이미 보여주던 내용이 있으면 새로고침 실패로 지우지 않는다.
      (error) => current && setState((now) => (now.data === undefined ? { error } : now)),
    );
    return () => {
      current = false;
    };
  }, [...deps, attempt]);
  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  useEffect(() => {
    if (!live) return;
    const onVisible = () => document.visibilityState === "visible" && reload();
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [live, reload]);
  const setData = useCallback((data: T) => setState({ data }), []);
  return { ...state, reload, setData };
}

/** 앱을 켜 둔 채 자정이 지나도 오늘 날짜가 맞게 바뀐다. */
export function useToday(): string {
  const [today, setToday] = useState(() => dateKey(new Date()));
  useEffect(() => {
    const update = () => setToday(dateKey(new Date()));
    const timer = window.setInterval(update, 30_000);
    document.addEventListener("visibilitychange", update);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", update);
    };
  }, []);
  return today;
}

/** 429를 받았을 때 버튼을 막아 둘 남은 초 */
export function useCooldown(): [number, (seconds: number) => void] {
  const [left, setLeft] = useState(0);
  useEffect(() => {
    if (left <= 0) return;
    const timer = window.setTimeout(() => setLeft(left - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [left]);
  return [left, setLeft];
}
