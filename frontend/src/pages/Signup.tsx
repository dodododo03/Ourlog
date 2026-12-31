import { useState, type FormEvent } from "react";
import { ArrowRight, Eye, EyeOff, Heart, LockKeyhole, Mail, UserRound } from "lucide-react";
import { Link, useSearch } from "wouter";
import { Brand } from "@/components/Shared";
import { countChars } from "@/lib/diary";
import { ApiError, errorMessage } from "@/lib/errors";
import { useCooldown } from "@/lib/hooks";
import { useSession } from "@/lib/session";

function validEmail(value: string) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

type Errors = { name?: string; email?: string; password?: string; confirm?: string; terms?: string };

export default function Signup() {
  const { signup } = useSession();
  const search = useSearch();
  const [busy, setBusy] = useState(false);
  const [cooldown, setCooldown] = useCooldown();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [terms, setTerms] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [notice, setNotice] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next: Errors = {};
    if (!name.trim()) next.name = "이름을 입력해 주세요.";
    else if (countChars(name.trim()) > 30) next.name = "이름은 30자까지 쓸 수 있어요.";
    if (!validEmail(email)) next.email = "이메일 주소를 확인해 주세요.";
    const length = [...password].length;
    if (length < 8 || length > 128) next.password = "비밀번호는 8자 이상 128자 이하여야 해요.";
    if (password !== confirm) next.confirm = "비밀번호가 서로 달라요.";
    if (!terms) next.terms = "필수 약관에 동의해 주세요.";
    setErrors(next);
    setNotice("");
    if (Object.keys(next).length > 0) return;
    setBusy(true);
    try {
      await signup(email.trim(), password, name.trim()); // 가입하면 바로 로그인된다.
    } catch (error) {
      setBusy(false);
      if (error instanceof ApiError && error.code === "EMAIL_TAKEN") {
        setErrors({ email: "이미 가입된 이메일이에요. 로그인해 주세요." });
      } else if (error instanceof ApiError && error.code === "VALIDATION_ERROR") {
        const fields = new Set(error.details.map((detail) => detail.field));
        setErrors({
          email: fields.has("email") ? "이메일 주소를 확인해 주세요." : undefined,
          password: fields.has("password") ? "비밀번호를 확인해 주세요." : undefined,
          name: fields.has("nickname") ? "이름을 확인해 주세요." : undefined,
        });
      } else {
        if (error instanceof ApiError && error.retryAfter) setCooldown(error.retryAfter);
        setNotice(errorMessage(error));
      }
    }
  }

  return (
    <main className="auth-page auth-page--signup">
      <div className="auth-brand"><Brand /></div>
      <section className="auth-layout auth-layout--signup">
        <div className="auth-story">
          <div className="signup-art"><div className="orbit orbit--one" /><div className="orbit orbit--two" /><span className="signup-heart"><Heart size={34} fill="currentColor" /></span><span className="orbit-avatar orbit-avatar--a">너</span><span className="orbit-avatar orbit-avatar--b">나</span><span className="floating-star star-a">✳</span><span className="floating-star star-b">✦</span></div>
          <div className="story-caption"><span className="eyebrow">A LITTLE SPACE FOR US</span><h2>우리 둘의 이야기를<br />여기서 시작해요.</h2><p>함께 만든 순간을 모아<br className="desktop-break" /> 우리만의 이야기로 남겨요.</p></div>
          <div className="story-dots"><i /><i /><i /></div>
        </div>
        <div className="auth-card-wrap">
          <div className="auth-card auth-card--signup">
            <div className="auth-mobile-mark"><span><Heart size={20} fill="currentColor" /></span></div>
            <div className="auth-heading"><span className="auth-kicker">반가워요, 아워로그</span><h1>OurLog에서<br />시작해볼까요?</h1><p>너와 나의 오늘이 차곡차곡 쌓이는 둘만의 기록 공간</p></div>
            <form className="auth-form" onSubmit={submit} noValidate>
              <label className="field-label" htmlFor="signup-name">이름</label>
              <div className={`input-wrap ${errors.name ? "has-error" : ""}`}><UserRound size={18} /><input id="signup-name" autoComplete="name" placeholder="어떻게 불러드릴까요?" value={name} onChange={(e) => { setName(e.target.value); setErrors((v) => ({ ...v, name: undefined })); }} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "signup-name-error" : undefined} /></div>
              {errors.name && <p className="field-error" id="signup-name-error">{errors.name}</p>}
              <label className="field-label" htmlFor="signup-email">이메일</label>
              <div className={`input-wrap ${errors.email ? "has-error" : ""}`}><Mail size={18} /><input id="signup-email" type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={(e) => { setEmail(e.target.value); setErrors((v) => ({ ...v, email: undefined })); }} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "signup-email-error" : undefined} /></div>
              {errors.email && <p className="field-error" id="signup-email-error">{errors.email}</p>}
              <label className="field-label" htmlFor="signup-password">비밀번호</label>
              <div className={`input-wrap ${errors.password ? "has-error" : ""}`}><LockKeyhole size={18} /><input id="signup-password" type={showPassword ? "text" : "password"} autoComplete="new-password" placeholder="8자 이상 입력해 주세요" value={password} onChange={(e) => { setPassword(e.target.value); setErrors((v) => ({ ...v, password: undefined })); }} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "signup-password-error" : undefined} /><button className="icon-button" type="button" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "비밀번호 숨기기" : "비밀번호 보기"}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></div>
              {errors.password && <p className="field-error" id="signup-password-error">{errors.password}</p>}
              <label className="field-label" htmlFor="signup-confirm">비밀번호 확인</label>
              <div className={`input-wrap ${errors.confirm ? "has-error" : ""}`}><LockKeyhole size={18} /><input id="signup-confirm" type="password" autoComplete="new-password" placeholder="한 번 더 입력해 주세요" value={confirm} onChange={(e) => { setConfirm(e.target.value); setErrors((v) => ({ ...v, confirm: undefined })); }} aria-invalid={Boolean(errors.confirm)} aria-describedby={errors.confirm ? "signup-confirm-error" : undefined} /></div>
              {errors.confirm && <p className="field-error" id="signup-confirm-error">{errors.confirm}</p>}
              <label className={`terms-check ${errors.terms ? "terms-check--error" : ""}`}><input type="checkbox" checked={terms} aria-invalid={Boolean(errors.terms)} aria-describedby={errors.terms ? "signup-terms-error" : undefined} onChange={(e) => { setTerms(e.target.checked); setErrors((v) => ({ ...v, terms: undefined })); }} /><span className="fake-check"><span>✓</span></span><span><b>(필수)</b> 이용약관과 개인정보 안내에 동의해요.</span></label>
              {errors.terms && <p className="field-error" id="signup-terms-error">{errors.terms}</p>}
              {notice && <div className="form-notice" role="status">{notice}</div>}
              <button className="button button-primary auth-submit" type="submit" disabled={busy || cooldown > 0}>{cooldown > 0 ? `${Math.ceil(cooldown / 60)}분 뒤에 다시 시도` : busy ? "만드는 중…" : "계정 만들기"} <ArrowRight size={17} /></button>
            </form>
            <p className="auth-switch">이미 계정이 있나요? <Link href={search ? `/login?${search}` : "/login"}>로그인</Link></p>
          </div>
        </div>
      </section>
      <footer className="auth-footer"><span>© 2027 OurLog</span><span><Heart size={12} /> 둘만의 커플 다이어리</span></footer>
    </main>
  );
}
