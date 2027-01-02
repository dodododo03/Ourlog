import { useState, type ReactNode } from "react";
import { errorMessage } from "@/lib/errors";
import { useSession } from "@/lib/session";

/** 데모임을 모든 화면에서 알린다. 모바일에서도 숨기지 않는다. */
export function DemoNote() {
  const { demo, endDemo } = useSession();
  if (!demo) return null;
  return (
    <div className="demo-bar" role="note">
      <span>데모예요. 기록은 이 브라우저에만 저장돼요.</span>
      <button type="button" className="text-action" onClick={() => void endDemo()}>데모 끝내기</button>
    </div>
  );
}

export function Loading() {
  return <p className="state" role="status">불러오는 중이에요…</p>;
}

export function LoadError({ error, message, onRetry }: { error: unknown; message?: string; onRetry: () => void }) {
  return (
    <div className="state" role="alert">
      <p>{message ?? errorMessage(error)}</p>
      <button type="button" className="text-action" onClick={onRetry}>다시 시도</button>
    </div>
  );
}

export function EmptyCard({ title, children, action }: { title: string; children: ReactNode; action: ReactNode }) {
  return <div className="state"><h1>{title}</h1><p>{children}</p>{action}</div>;
}

/** 사진을 불러오지 못하면 깨진 그림 대신 fallback을 보여준다. */
export function Picture({ src, alt, fallback, ...size }: { src: string | null | undefined; alt: string; fallback: ReactNode; width?: number; height?: number }) {
  const [failed, setFailed] = useState<string | null>(null);
  if (!src || failed === src) return fallback;
  return <img src={src} alt={alt} {...size} onError={() => setFailed(src)} />;
}
