import { MOODS } from "@/lib/diary";
import type { Mood } from "@/lib/types";
import { MoodSticker } from "./moods/MoodSticker";

type Props = { title: string; value: Mood | null; onChange: (mood: Mood) => void; id?: string; disabled?: boolean; errorId?: string };

export function MoodPicker({ title, value, onChange, id, disabled, errorId }: Props) {
  return (
    <section aria-label={title}>
      <h2 className="mood-picker-title">{title}</h2>
      <div className="mood-picker-options" id={id} role="group" tabIndex={id ? -1 : undefined} aria-label="기분 선택" aria-describedby={errorId}>
        {MOODS.map((mood) => (
          <button key={mood.value} type="button" disabled={disabled} className={`mood-picker-option ${value === mood.value ? "is-selected" : ""}`} aria-pressed={value === mood.value} onClick={() => onChange(mood.value)}>
            <MoodSticker mood={mood.value} className="mood-sticker" />
            <span>{mood.label}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
