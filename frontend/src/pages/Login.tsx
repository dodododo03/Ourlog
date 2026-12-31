import { useState, type FormEvent } from "react";
import { ArrowRight, Eye, EyeOff, Heart, LockKeyhole, Mail, Sparkles } from "lucide-react";
import { Link, useLocation, useSearch } from "wouter";
import { Brand } from "@/components/Shared";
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
    <main className="auth-page">
      <div className="auth-brand"><Brand /></div>
      <section className="auth-layout">
        <div className="auth-story">
          <div className="story-image-wrap">
            <img src="/images/couple-cafe.jpg" alt="커피 두 잔을 나란히 든 두 사람의 손" className="story-image" />
            <span className="story-sticker story-sticker--one"><Heart size={15} fill="currentColor" /></span>
            <span className="story-sticker story-sticker--two">같이여서 좋은 날</span>
          </div>
          <div className="story-caption"><span className="eyebrow">JUST FOR TWO</span><h2>오늘의 순간을<br />우리만의 이야기로</h2><p>둘만의 작은 기록을 남기고<br className="desktop-break" /> 언제든 다시 꺼내봐요.</p></div>
          <div className="story-dots"><i /><i /><i /></div>
        </div>
        <div className="auth-card-wrap">
          <div className="auth-card">
            <div className="auth-mobile-mark"><span><Heart size={20} fill="currentColor" /></span></div>
            <div className="auth-heading"><span className="auth-kicker">다시 만나 반가워요</span><h1>OurLog로<br />돌아올 시간이에요.</h1><p>너와 나의 오늘이 차곡차곡 쌓이는 둘만의 기록 공간</p></div>
            <form className="auth-form" onSubmit={submit} noValidate>
              <label className="field-label" htmlFor="login-email">이메일</label>
              <div className={`input-wrap ${errors.email ? "has-error" : ""}`}><Mail size={18} /><input id="login-email" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={(e) => { setEmail(e.target.value); setErrors((v) => ({ ...v, email: undefined })); }} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "login-email-error" : undefined} /></div>
              {errors.email && <p className="field-error" id="login-email-error">{errors.email}</p>}
              <div className="password-label-row"><label className="field-label" htmlFor="login-password">비밀번호</label><button className="text-button" type="button" onClick={() => setNotice("비밀번호 찾기는 아직 준비 중이에요. 관리자에게 재설정을 요청해 주세요.")}>비밀번호 찾기</button></div>
              <div className={`input-wrap ${errors.password ? "has-error" : ""}`}><LockKeyhole size={18} /><input id="login-password" type={showPassword ? "text" : "password"} autoComplete="current-password" placeholder="비밀번호를 입력해 주세요" value={password} onChange={(e) => { setPassword(e.target.value); setErrors((v) => ({ ...v, password: undefined })); }} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "login-password-error" : undefined} /><button className="icon-button" type="button" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "비밀번호 숨기기" : "비밀번호 보기"}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></div>
              {errors.password && <p className="field-error" id="login-password-error">{errors.password}</p>}
              {notice && <div className="form-notice" role="status">{notice}</div>}
              <button className="button button-primary auth-submit" type="submit" disabled={busy || cooldown > 0}>{cooldown > 0 ? `${cooldown}초 뒤에 다시 시도` : busy ? "로그인하는 중…" : "로그인"} <ArrowRight size={17} /></button>
            </form>
            <div className="auth-divider"><span />또는<span /></div>
            <button className="button button-secondary auth-demo" type="button" onClick={() => void openDemo()}><Sparkles size={16} /> 데모로 둘러보기</button>
            <p className="auth-switch">아직 계정이 없나요? <Link href={search ? `/signup?${search}` : "/signup"}>회원가입</Link></p>
            <p className="auth-footnote">데모는 로그인이 아니에요. 데모 기록은 이 브라우저에만 남고 계정으로 옮겨지지 않아요.</p>
          </div>
        </div>
      </section>
      <footer className="auth-footer"><span>© 2027 OurLog</span><span><Heart size={12} /> 둘만의 커플 다이어리</span></footer>
    </main>
  );
}
