/** 로그인 후 돌아갈 주소. 다른 사이트로 보내는 값은 무시한다. */
export function safeNext(search: string): string {
  const next = new URLSearchParams(search).get("next") ?? "/";
  return /^\/(?![/\\])/.test(next) ? next : "/";
}
