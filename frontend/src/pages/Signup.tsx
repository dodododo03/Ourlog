import { useState, type FormEvent } from "react";
import { Link, useSearch } from "wouter";
import { PlainPage } from "@/components/AppFrame";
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
    <PlainPage>
      <h1>회원가입</h1>
      <form onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="signup-name">이름</label>
          <input id="signup-name" autoComplete="name" value={name} onChange={(e) => { setName(e.target.value); setErrors((v) => ({ ...v, name: undefined })); }} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "signup-name-error" : undefined} />
          {errors.name && <p className="form-error" id="signup-name-error">{errors.name}</p>}
        </div>
        <div className="field">
          <label htmlFor="signup-email">이메일</label>
          <input id="signup-email" type="email" autoComplete="email" value={email} onChange={(e) => { setEmail(e.target.value); setErrors((v) => ({ ...v, email: undefined })); }} aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "signup-email-error" : undefined} />
          {errors.email && <p className="form-error" id="signup-email-error">{errors.email}</p>}
        </div>
        <div className="field">
          <label htmlFor="signup-password">비밀번호 (8자 이상)</label>
          <div className="field-row">
            <input id="signup-password" type={showPassword ? "text" : "password"} autoComplete="new-password" value={password} onChange={(e) => { setPassword(e.target.value); setErrors((v) => ({ ...v, password: undefined })); }} aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "signup-password-error" : undefined} />
            <button className="text-action" type="button" onClick={() => setShowPassword((v) => !v)} aria-label={showPassword ? "비밀번호 숨기기" : "비밀번호 보기"}>{showPassword ? "숨기기" : "보기"}</button>
          </div>
          {errors.password && <p className="form-error" id="signup-password-error">{errors.password}</p>}
        </div>
        <div className="field">
          <label htmlFor="signup-confirm">비밀번호 확인</label>
          <input id="signup-confirm" type="password" autoComplete="new-password" value={confirm} onChange={(e) => { setConfirm(e.target.value); setErrors((v) => ({ ...v, confirm: undefined })); }} aria-invalid={Boolean(errors.confirm)} aria-describedby={errors.confirm ? "signup-confirm-error" : undefined} />
          {errors.confirm && <p className="form-error" id="signup-confirm-error">{errors.confirm}</p>}
        </div>
        <div className="field">
          <label className="check"><input type="checkbox" checked={terms} aria-invalid={Boolean(errors.terms)} aria-describedby={errors.terms ? "signup-terms-error" : undefined} onChange={(e) => { setTerms(e.target.checked); setErrors((v) => ({ ...v, terms: undefined })); }} />(필수) 이용약관과 개인정보 안내에 동의해요.</label>
          {errors.terms && <p className="form-error" id="signup-terms-error">{errors.terms}</p>}
        </div>
        {notice && <p className="form-error" role="status">{notice}</p>}
        <button className="main-action" type="submit" disabled={busy || cooldown > 0}>{cooldown > 0 ? `${Math.ceil(cooldown / 60)}분 뒤에 다시 시도` : busy ? "만드는 중…" : "계정 만들기"}</button>
      </form>
      <p className="plain-note">이미 계정이 있나요? <Link className="text-action" href={search ? `/login?${search}` : "/login"}>로그인</Link></p>
    </PlainPage>
  );
}
