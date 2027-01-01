import { useEffect, useMemo, useState, type ChangeEvent, type FormEvent } from "react";
import { ArrowLeft, CalendarDays, Check, ImagePlus, X } from "lucide-react";
import { toast } from "sonner";
import { Link, useLocation, useSearch } from "wouter";
import { AppShell, EmptyCard, LoadError, Loading } from "@/components/Shared";
import { api, createEntry, getEntry, updateEntry, uploadPhoto } from "@/lib/api";
import { cleanContent, cleanTitle, clearDraft, countChars, dateKey, entryTitle, isDateKey, keepDraft, MAX_CONTENT, MAX_TITLE, moodInfo, MOODS, readDraft } from "@/lib/diary";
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
  const { data, error, reload } = useLoad(async () => (editId ? await getEntry(editId) : null), [editId]);
  return (
    <AppShell title={editId ? "기록 수정" : "새 기록"}>
      {isMissing(error) ? <MissingEntry /> : error ? <LoadError error={error} onRetry={reload} /> : data === undefined ? <Loading />
        : data && !data.author.is_me ? <EmptyCard title="내가 쓴 기록만 수정할 수 있어요." action={<Link href={`/entry/${data.id}`} className="button button-primary">기록 보기</Link>}>상대의 기록은 보고 하트를 남길 수 있어요.</EmptyCard>
        : <WriteForm key={editId ?? `new-${date}`} initial={data} date={date} />}
    </AppShell>
  );
}

function WriteForm({ initial, date: asked }: { initial: Entry | null; date: string | null }) {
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
  const [mood, setMood] = useState<Mood | null>(draft?.mood ?? initial?.mood ?? null);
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
  const picker = <input type="file" accept={PHOTO_ACCEPT} disabled={saving || preparing} onChange={(event) => void selectImage(event)} />;

  return (
    <>
      <div className="write-page-head"><Link href={back} onClick={guard} className="back-link"><ArrowLeft size={17} /> 돌아가기</Link><span className="eyebrow">A MOMENT TO KEEP</span><h1>{saved ? "기록을 다듬어볼까요?" : "오늘의 순간을 담아봐요."}</h1><p>기분만 골라도 저장돼요. 제목, 글, 사진은 쓰고 싶을 때만 남겨요.</p></div>
      {conflict && (
        <section className="conflict-card" role="alert">
          <h2>다른 기기에서 먼저 고친 기록이에요.</h2>
          <p>어느 쪽을 남길지 골라 주세요. 내가 쓴 글은 아래에 그대로 있어요.</p>
          <blockquote><strong>{moodInfo(conflict.mood).icon} {entryTitle(conflict)}</strong>{conflict.content ?? "글 없음"}</blockquote>
          <div className="conflict-actions"><button type="button" className="button button-secondary" disabled={saving} onClick={() => loadLatest(conflict)}>최신 내용 불러오기</button><button type="button" className="button button-primary" disabled={saving} onClick={() => void save(conflict)}>내 내용으로 저장</button></div>
        </section>
      )}
      <form className="write-layout" onSubmit={submit} noValidate>
        <section className="write-main-card">
          <div className="write-date-row"><span className="write-field-icon"><CalendarDays size={17} /></span><label htmlFor="entry-date">기록 날짜</label><input id="entry-date" type="date" min="1900-01-01" max={today} value={date} readOnly={saving} onChange={(event) => setDate(event.target.value)} aria-invalid={Boolean(errors.date)} aria-describedby={errors.date ? "entry-date-error" : undefined} /></div>
          {errors.date && <p className="field-error" id="entry-date-error">{errors.date}</p>}
          <div className="write-section"><div className="write-label-line"><span className="write-section-title" id="mood-label">오늘의 기분</span><span>하나만 골라주세요</span></div><div className="mood-options" id="mood-options" role="group" tabIndex={-1} aria-labelledby="mood-label" aria-describedby={errors.mood ? "mood-error" : undefined}>{MOODS.map((option) => <button type="button" key={option.value} disabled={saving} onClick={() => { setMood(option.value); setErrors((now) => ({ ...now, mood: undefined })); }} className={`mood-option mood-option--${option.value} ${mood === option.value ? "is-selected" : ""}`} aria-pressed={mood === option.value}><span aria-hidden="true">{option.icon}</span>{option.label}</button>)}</div>{errors.mood && <p className="field-error" id="mood-error" role="alert">{errors.mood}</p>}</div>
          <div className="write-section"><div className="write-label-line"><label htmlFor="entry-title">오늘의 제목 <small>(선택)</small></label><span className={titleLength > MAX_TITLE ? "is-over" : ""}>{titleLength}/{MAX_TITLE}</span></div><input id="entry-title" className="title-input" placeholder="오늘의 순간을 한 줄로" value={title} readOnly={saving} onChange={(event) => setTitle(event.target.value)} aria-invalid={Boolean(errors.title)} aria-describedby={errors.title ? "entry-title-error" : undefined} />{errors.title && <p className="field-error" id="entry-title-error">{errors.title}</p>}</div>
          <div className="write-section"><div className="write-label-line"><label htmlFor="entry-body">우리의 이야기 <small>(선택)</small></label><span className={contentLength > MAX_CONTENT ? "is-over" : ""}>{contentLength.toLocaleString()}/{MAX_CONTENT.toLocaleString()}</span></div><textarea id="entry-body" rows={7} placeholder="무슨 일이 있었나요? 같이 웃었던 순간, 마음에 남은 말 한마디도 좋아요." value={content} readOnly={saving} onChange={(event) => setContent(event.target.value)} aria-invalid={Boolean(errors.content)} aria-describedby={errors.content ? "entry-body-error" : undefined} />{errors.content && <p className="field-error" id="entry-body-error">{errors.content}</p>}</div>
          {setAside && <div className="write-section"><div className="write-label-line"><label htmlFor="set-aside">저장하지 않은 내 글</label><span>필요하면 복사해 쓰세요</span></div><textarea id="set-aside" rows={4} readOnly value={setAside} /></div>}
        </section>
        <aside className="write-side-card">
          <div className="write-section-title">오늘의 사진 <small>선택</small></div><p>사진 한 장으로 그날의 분위기를 남겨보세요.</p>
          {picture ? <><div className="upload-preview"><img src={picture} alt="선택한 기록 사진 미리보기" /><button type="button" disabled={saving} onClick={clearImage} aria-label="사진 제거"><X size={16} /></button></div><label className="upload-again">{picker}{preparing ? "사진을 준비하는 중…" : "다른 사진 고르기"}</label></>
            : <label className="upload-zone">{picker}<span className="upload-zone-icon"><ImagePlus size={22} /></span><strong>{preparing ? "사진을 준비하는 중…" : "사진을 선택해 주세요"}</strong><small>JPG, PNG, WebP, HEIC · 자동으로 줄이고 위치정보를 지워요</small></label>}
          <div className="privacy-hint"><span className="privacy-lock" aria-hidden="true">♡</span><span><strong>우리 둘만의 기록</strong><small>{demo ? "지금은 데모라 이 브라우저에만 저장돼요." : "공간에 함께 있는 두 사람만 볼 수 있어요."}</small></span></div>
          <div className="write-actions"><button type="submit" className="button button-primary" disabled={saving || preparing || conflict !== null}><Check size={17} /> {saving ? "저장하는 중…" : saved ? "수정 내용 저장" : "우리 기록에 저장"}</button><Link href={back} onClick={guard} className="button button-quiet">취소</Link></div>
        </aside>
      </form>
    </>
  );
}
