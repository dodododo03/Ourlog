import { useEffect, useMemo, useState, type ChangeEvent, type FormEvent } from "react";
import { toast } from "sonner";
import { Link, useLocation, useSearch } from "wouter";
import { AppFrame } from "@/components/AppFrame";
import { MoodPicker } from "@/components/MoodPicker";
import { DemoNote, EmptyCard, LoadError, Loading } from "@/components/Shared";
import { api, createEntry, getEntry, updateEntry, uploadPhoto } from "@/lib/api";
import { cleanContent, cleanTitle, clearDraft, countChars, dateKey, entryTitle, formatLongDate, isDateKey, keepDraft, MAX_CONTENT, MAX_TITLE, MOODS, readDraft } from "@/lib/diary";
import { ApiError, errorMessage, hasCode } from "@/lib/errors";
import { useLoad } from "@/lib/hooks";
import { PHOTO_ACCEPT, PhotoError, preparePhoto } from "@/lib/photo";
import { useSession } from "@/lib/session";
import type { Entry, EntryFields, Mood } from "@/lib/types";
import { isMissing, MissingEntry } from "./EntryDetail";

export default function WriteEntry() {
  const params = new URLSearchParams(useSearch());
  const editId = params.get("edit");
  const date = params.get("date");
  const mood = MOODS.find((m) => m.value === params.get("mood"))?.value ?? null;
  const { data, error, reload } = useLoad(async () => (editId ? await getEntry(editId) : null), [editId]);
  if (data !== undefined && !error && (!data || data.author.is_me)) return <WriteForm key={editId ?? `new-${date}-${mood}`} initial={data} date={date} askedMood={mood} />;
  return (
    <AppFrame active="/write">
      {isMissing(error) ? <MissingEntry /> : error ? <LoadError error={error} onRetry={reload} /> : !data ? <Loading />
        : <EmptyCard title="내가 쓴 기록만 수정할 수 있어요." action={<Link href={`/entry/${data.id}`} className="button button-primary">기록 보기</Link>}>상대의 기록은 보고 하트를 남길 수 있어요.</EmptyCard>}
    </AppFrame>
  );
}

function WriteForm({ initial, date: asked, askedMood }: { initial: Entry | null; date: string | null; askedMood: Mood | null }) {
  const user = useSession().user!;
  const { demo } = useSession();
  const [, navigate] = useLocation();
  const today = dateKey(new Date());
  const [draft] = useState(() => readDraft(user.id, initial?.id ?? null));
  // 새 글을 저장한 뒤 사진만 실패하면 saved가 채워지고 수정 상태로 이어진다.
  const [saved, setSaved] = useState(initial);
  const [requestId, setRequestId] = useState(() => draft?.requestId ?? crypto.randomUUID());
  const [date, setDate] = useState(draft?.date ?? initial?.entry_date ?? (isDateKey(asked) && asked <= today ? asked : today));
  const [title, setTitle] = useState(draft?.title ?? initial?.title ?? "");
  const [content, setContent] = useState(draft?.content ?? initial?.content ?? "");
  const [mood, setMood] = useState<Mood | null>(draft?.mood ?? initial?.mood ?? askedMood);
  const [file, setFile] = useState<File | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState(false);
  const [errors, setErrors] = useState<{ mood?: string; title?: string; content?: string; date?: string }>({});
  const [conflict, setConflict] = useState<Entry | null>(null);
  const [setAside, setSetAside] = useState("");

  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  useEffect(() => () => void (preview && URL.revokeObjectURL(preview)), [preview]);
  const picture = preview ?? (removePhoto ? null : saved?.photo?.url ?? null);

  const dirty = !done && (mood !== (saved?.mood ?? null) || cleanTitle(title) !== (saved?.title ?? null) || cleanContent(content) !== (saved?.content ?? null) || (saved !== null && date !== saved.entry_date) || file !== null || removePhoto);
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  useEffect(() => {
    if (draft) toast.message("로그인이 끊기기 전에 쓰던 글을 불러왔어요.", { description: "사진은 다시 골라 주세요." });
  }, [draft]);

  async function selectImage(event: ChangeEvent<HTMLInputElement>) {
    const picked = event.target.files?.[0];
    event.target.value = ""; // 같은 파일을 다시 골라도 change가 일어나게 한다.
    if (!picked) return;
    setPreparing(true);
    try {
      setFile(await preparePhoto(picked));
      setRemovePhoto(false);
    } catch (error) {
      toast.error(error instanceof PhotoError ? error.message : "사진을 준비하지 못했어요. 다른 사진을 골라 주세요.", { duration: 10_000 });
    } finally {
      setPreparing(false);
    }
  }

  function clearImage() {
    setFile(null);
    if (saved?.photo) setRemovePhoto(true);
  }

  /** base: 수정할 기록. null이면 새로 만든다. */
  async function save(base: Entry | null, request = requestId) {
    const next: typeof errors = {};
    if (!mood) next.mood = "오늘의 기분을 하나 골라 주세요.";
    if (!isDateKey(date) || date > dateKey(new Date())) next.date = "오늘까지의 날짜를 골라 주세요.";
    if (countChars(title.trim()) > MAX_TITLE) next.title = `제목은 ${MAX_TITLE}자까지 쓸 수 있어요.`;
    if (countChars(content) > MAX_CONTENT) next.content = `글은 ${MAX_CONTENT.toLocaleString()}자까지 쓸 수 있어요.`;
    setErrors(next);
    const firstError = Object.keys(next)[0];
    if (firstError) {
      document.getElementById({ mood: "mood-options", date: "entry-date", title: "entry-title", content: "entry-body" }[firstError]!)?.focus();
      return;
    }
    const fields: EntryFields = { entry_date: date, mood: mood!, title: cleanTitle(title), content: cleanContent(content) };
    setSaving(true);
    let entry: Entry;
    try {
      entry = base ? await updateEntry(base, fields) : await createEntry(request, fields);
      setSaved(entry);
      setConflict(null);
      clearDraft();
    } catch (error) {
      setSaving(false);
      if (hasCode(error, "VERSION_CONFLICT") && (error as ApiError).current) {
        setConflict((error as ApiError).current);
        window.scrollTo({ top: 0 });
      } else if (base && hasCode(error, "ENTRY_NOT_FOUND")) {
        // 다른 기기에서 지웠다. 쓰던 글은 그대로 있다.
        if (window.confirm("다른 곳에서 삭제된 기록이에요. 지금 내용으로 새로 저장할까요?")) {
          const fresh = crypto.randomUUID();
          setRequestId(fresh);
          setSaved(null);
          await save(null, fresh);
        }
      } else if (hasCode(error, "UNAUTHENTICATED")) {
        keepDraft({ userId: user.id, entryId: base?.id ?? null, requestId: request, date, mood, title, content });
        toast.error("로그인이 끊겼어요. 쓰던 글은 보관했으니 다시 로그인해 주세요.");
      } else {
        toast.error(errorMessage(error)); // 쓰던 글은 화면에 그대로 있다.
      }
      return;
    }
    try {
      if (file) await uploadPhoto(entry.id, file);
      else if (removePhoto && entry.photo) await api("DELETE", `/api/entries/${entry.id}/photo`);
    } catch (error) {
      setSaving(false);
      toast.error("글은 저장했지만 사진은 바꾸지 못했어요.", { description: `${errorMessage(error)} 저장을 다시 누르면 사진만 다시 보내요.` });
      return;
    }
    setDone(true);
    toast.success(demo ? "이 브라우저에 기록을 저장했어요." : "기록을 저장했어요.");
    navigate(`/entry/${entry.id}`);
  }

  function loadLatest(current: Entry) {
    if (cleanContent(content) && cleanContent(content) !== current.content) setSetAside(content);
    setSaved(current);
    setDate(current.entry_date);
    setMood(current.mood);
    setTitle(current.title ?? "");
    setContent(current.content ?? "");
    setConflict(null);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!conflict && !saving && !preparing) void save(saved);
  }

  const back = saved ? `/entry/${saved.id}` : "/";
  const guard = (event: { preventDefault: () => void }) => {
    if (dirty && !window.confirm("저장하지 않은 내용이 사라져요. 이동할까요?")) event.preventDefault();
  };
  const titleLength = countChars(title);
  const contentLength = countChars(content);
  const invalid = (key: keyof typeof errors) => ({ "aria-invalid": Boolean(errors[key]), "aria-describedby": errors[key] ? `${key}-error` : undefined });
  const problem = (key: keyof typeof errors) => errors[key] && <p className="compose-error" id={`${key}-error`} role="alert">{errors[key]}</p>;

  return (
    <form className="compose" onSubmit={submit} noValidate>
      <header className="compose-top">
        <Link href={back} onClick={guard} className="compose-back" aria-label="뒤로 가기">‹</Link>
        <h1>{saved ? "일기 수정" : "일기 쓰기"}</h1>
        <button type="submit" className="compose-save" disabled={saving || preparing || conflict !== null}>{saving ? "저장 중" : "저장"}</button>
      </header>
      <main className="compose-main">
        <div className="compose-head">
          <DemoNote />
          {conflict && (
            <section className="compose-conflict" role="alert">
              <h2>다른 기기에서 먼저 고친 기록이에요.</h2>
              <p>어느 쪽을 남길지 골라 주세요. 내가 쓴 글은 아래에 그대로 있어요.</p>
              <blockquote><strong>{entryTitle(conflict)}</strong>{conflict.content ?? "글 없음"}</blockquote>
              <button type="button" disabled={saving} onClick={() => loadLatest(conflict)}>최신 내용 불러오기</button>
              <button type="button" disabled={saving} onClick={() => void save(conflict)}>내 내용으로 저장</button>
            </section>
          )}
          {/* 날짜 글자를 누르면 달력이 열린다. */}
          <label className="compose-date">
            <span className="sr-only">기록 날짜</span>
            <span aria-hidden="true">{isDateKey(date) ? formatLongDate(date) : "날짜를 골라 주세요"}</span>
            <input id="entry-date" type="date" min="1900-01-01" max={today} value={date} readOnly={saving} onClick={(event) => !saving && event.currentTarget.showPicker?.()} onChange={(event) => setDate(event.target.value)} {...invalid("date")} />
          </label>
          {problem("date")}
        </div>
        <div className="compose-mood">
          <MoodPicker title="오늘 기분" id="mood-options" value={mood} disabled={saving} errorId={errors.mood ? "mood-error" : undefined} onChange={(picked) => { setMood(mood === picked ? null : picked); setErrors((now) => ({ ...now, mood: undefined })); }} />
          {problem("mood")}
        </div>
        <div className="compose-fields">
          <input id="entry-title" className="compose-title" aria-label="일기 제목 (선택)" placeholder="제목" value={title} readOnly={saving} onChange={(event) => setTitle(event.target.value)} {...invalid("title")} />
          {titleLength > MAX_TITLE && <p className="compose-error">{titleLength}/{MAX_TITLE}자</p>}
          {problem("title")}
          <textarea id="entry-body" className="compose-body" aria-label="일기 내용 (선택)" placeholder="오늘의 장면을 적어 주세요." value={content} readOnly={saving} onChange={(event) => setContent(event.target.value)} {...invalid("content")} />
          {contentLength > MAX_CONTENT && <p className="compose-error">{contentLength.toLocaleString()}/{MAX_CONTENT.toLocaleString()}자</p>}
          {problem("content")}
          {setAside && <label className="compose-set-aside">저장하지 않은 내 글<textarea rows={4} readOnly value={setAside} /></label>}
        </div>
        <div className="compose-photo">
          {picture && <><img src={picture} alt="첨부한 사진 미리보기" /><button type="button" disabled={saving} onClick={clearImage}>사진 빼기</button></>}
          <label>
            <input type="file" className="sr-only" accept={PHOTO_ACCEPT} disabled={saving || preparing} onChange={(event) => void selectImage(event)} />
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="3.5" y="6" width="17" height="14" rx="2" /><path d="m8 6 1.1-2h5.8L16 6" /><circle cx="12" cy="13" r="3.2" /></svg>
            <span className={preparing ? "" : "sr-only"}>{preparing ? "사진을 준비하는 중…" : picture ? "사진 바꾸기" : "사진 추가"}</span>
          </label>
        </div>
      </main>
    </form>
  );
}
