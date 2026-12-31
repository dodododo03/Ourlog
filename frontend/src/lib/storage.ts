// 사생활 보호 모드 등에서는 저장소 접근 자체가 예외를 던진다.
export function readStore(store: "localStorage" | "sessionStorage", key: string): string | null {
  try {
    return window[store].getItem(key);
  } catch {
    return null;
  }
}

/** value가 null이면 지운다. 저장하지 못하면 false. */
export function writeStore(store: "localStorage" | "sessionStorage", key: string, value: string | null): boolean {
  try {
    if (value === null) window[store].removeItem(key);
    else window[store].setItem(key, value);
    return true;
  } catch {
    return false;
  }
}
