import { useState, type FormEvent } from "react";
import { Link, useLocation, useSearch } from "wouter";
import { PlainPage } from "@/components/AppFrame";
import { ApiError, errorMessage } from "@/lib/errors";
import { useCooldown } from "@/lib/hooks";
import { safeNext } from "@/lib/next";
import { useSession } from "@/lib/session";

function validEmail(value: string) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

export default function Login() {
  const { login, startDemo } = useSession();
  const [, navigate] = useLocation();
  const search = useSearch();
  const [busy, setBusy] = useState(false);
  const [cooldown, setCooldown] = useCooldown();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [notice, setNotice] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next: typeof errors = {};
    if (!validEmail(email)) next.email = "이메일 주소를 확인해 주세요.";
    if ([...password].length < 8) next.password = "비밀번호를 8자 이상 입력해 주세요.";
    setErrors(next);
    setNotice("");
    if (Object.keys(next).length > 0) return;
    setBusy(true);
    try {
      await login(email.trim(), password); // 성공하면 App이 다음 화면으로 보낸다.
    } catch (error) {
      if (error instanceof ApiError && error.retryAfter) setCooldown(error.retryAfter);
      // 이메일과 비밀번호 중 무엇이 틀렸는지는 서버가 알려주지 않는다.
      setNotice(error instanceof ApiError && error.code === "VALIDATION_ERROR" ? "이메일 또는 비밀번호가 올바르지 않습니다." : errorMessage(error));
      setBusy(false);
    }
  }

  async function openDemo() {
    try {
      await startDemo();
      navigate(safeNext(search));
    } catch (error) {
      setNotice(errorMessage(error));
    }
  }

  return (
    <PlainPage>
      <h1>로그인</h1>
      <form onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="login-email">이메일</label>
          <input id="login-email" type="email" autoComplete="email" value={email} onChange={(e) => { setEmail(e.target.value); setErrors((v) => ({ ...v, email: undefined })); }} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "login-email-error" : undefined} />
          {errors.email && <p className="form-error" id="login-email-error">{errors.email}</p>}
        </div>
        <div className="field">
          <label htmlFor="login-password">비밀번호</label>
          <div className="field-row">
            <input id="login-password" type={showPassword ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => { setPassword(e.target.value); setErrors((v) => ({ ...v, password: undefined })); }} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "login-password-error" : undefined} />
            <button className="text-action" type="button" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "비밀번호 숨기기" : "비밀번호 보기"}>{showPassword ? "숨기기" : "보기"}</button>
          </div>
          {errors.password && <p className="form-error" id="login-password-error">{errors.password}</p>}
        </div>
        {notice && <p className="form-error" role="status">{notice}</p>}
        <button className="main-action" type="submit" disabled={busy || cooldown > 0}>{cooldown > 0 ? `${cooldown}초 뒤에 다시 시도` : busy ? "로그인하는 중…" : "로그인"}</button>
      </form>
      <div className="plain-links">
        <Link className="text-action" href={search ? `/signup?${search}` : "/signup"}>회원가입</Link>
        <button className="text-action" type="button" onClick={() => setNotice("비밀번호 찾기는 아직 준비 중이에요. 관리자에게 재설정을 요청해 주세요.")}>비밀번호 찾기</button>
      </div>
      <div className="plain-demo">
        <button className="text-action" type="button" onClick={() => void openDemo()}>데모로 둘러보기</button>
        <p>데모 기록은 이 브라우저에만 남고 계정으로 옮겨지지 않아요.</p>
      </div>
    </PlainPage>
  );
}
