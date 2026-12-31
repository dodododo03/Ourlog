import { readStore, writeStore } from "./storage";

// 가입이나 로그인을 마치고 돌아올 때까지만 이 탭에 보관한다.
const KEY = "ourlog.invite";

/** 주소의 # 뒤에 있는 토큰을 꺼내고 주소창에서는 지운다. */
export function takeInviteToken(): string | null {
  const token = window.location.hash.slice(1);
  if (!token) return readStore("sessionStorage", KEY);
  if (writeStore("sessionStorage", KEY, token)) window.history.replaceState(null, "", "/invite");
  return token;
}
export const forgetInviteToken = () => writeStore("sessionStorage", KEY, null);
// # 뒤는 서버로 전송되지 않아 접근 로그에 남지 않는다.
export const inviteLink = (token: string) => `${window.location.origin}/invite#${token}`;
