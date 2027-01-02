import type { ComponentType, SVGProps } from "react";
import type { Mood } from "@/lib/types";

export type MoodStickerProps = SVGProps<SVGSVGElement>;

export function HappyMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12.1 2.15c5.68 0 9.8 4.36 9.72 9.96-.08 5.53-4.18 9.72-9.82 9.72-5.54 0-9.8-4.17-9.8-9.7 0-5.78 4.18-9.98 9.9-9.98Z" />
    <path d="M7.7 9.25c.44-.5.92-.5 1.38 0m5.8 0c.44-.5.94-.5 1.4 0M7.7 13.35c1.02 1.55 2.45 2.34 4.27 2.34 1.9 0 3.37-.81 4.43-2.42" />
    <path d="M5.2 12.7h.55m12.5 0h.55" />
  </svg>;
}

export function CalmMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12 2.2c5.56 0 9.74 4.24 9.74 9.82 0 5.67-4.2 9.82-9.74 9.82-5.61 0-9.77-4.13-9.77-9.82C2.23 6.5 6.42 2.2 12 2.2Z" />
    <path d="M6.7 9.65c.62.86 1.32.86 2.06 0m6.48 0c.61.86 1.32.86 2.05 0M8 14.05c1.18 1.08 2.5 1.63 3.98 1.63 1.51 0 2.84-.55 4.02-1.63" />
    <path d="M5.2 12.2c.6.5.86 1.1.78 1.8m12.02-1.8c-.6.5-.86 1.1-.78 1.8" />
  </svg>;
}

export function ExcitedMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12.1 2.1c5.57 0 9.72 4.35 9.67 9.95-.05 5.62-4.1 9.78-9.7 9.78-5.6 0-9.86-4.14-9.86-9.76 0-5.72 4.22-9.97 9.9-9.97Z" />
    <ellipse cx="8.3" cy="9.5" rx="1.28" ry="1.75" />
    <ellipse cx="15.85" cy="9.5" rx="1.28" ry="1.75" />
    <ellipse cx="12.05" cy="15.25" rx="2.12" ry="2.6" />
    <path d="m4.05 6.2-.92-.62m17.1.62.92-.62" />
  </svg>;
}

export function LongingMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12 2.15c5.58 0 9.78 4.23 9.78 9.87 0 5.62-4.17 9.82-9.78 9.82-5.6 0-9.75-4.18-9.75-9.82 0-5.64 4.17-9.87 9.75-9.87Z" />
    <path d="M6.9 9.25c.58-.43 1.15-.43 1.73 0m6.23 0c.58-.43 1.14-.43 1.72 0" />
    <circle cx="8.2" cy="9.65" r=".42" fill="currentColor" stroke="none" />
    <circle cx="15.7" cy="9.65" r=".42" fill="currentColor" stroke="none" />
    <path d="M8.55 14.5c1.04-.56 2.17-.84 3.4-.84 1.28 0 2.44.28 3.5.84" />
    <circle cx="19.1" cy="4.65" r=".55" /><circle cx="21.15" cy="2.75" r=".34" />
  </svg>;
}

export function ProudMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12 2.2c5.52 0 9.74 4.2 9.74 9.77 0 5.7-4.2 9.84-9.74 9.84-5.6 0-9.76-4.17-9.76-9.84 0-5.58 4.2-9.77 9.76-9.77Z" />
    <path d="m6.7 9.45 2.25-.35m6.1-.05 2.2.56M7.5 13.7c1.2 1.2 2.7 1.8 4.5 1.8 1.78 0 3.28-.6 4.5-1.8" />
    <path d="m17.8 3.7.38 1.13 1.12.39-1.12.38-.38 1.12-.39-1.12-1.12-.38 1.12-.39.39-1.13Z" />
    <path d="M5.1 11.8c.7.5 1.04 1.12 1.04 1.86m11.72-1.86c-.7.5-1.04 1.12-1.04 1.86" />
  </svg>;
}

export function TiredMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12.05 2.14c5.56 0 9.68 4.28 9.68 9.86 0 5.61-4.1 9.8-9.73 9.8-5.6 0-9.78-4.16-9.78-9.8 0-5.68 4.23-9.86 9.83-9.86Z" />
    <path d="M6.6 9.55c.72-.77 1.68-.77 2.78 0m5.25 0c.72-.77 1.67-.77 2.78 0" />
    <path d="M8.15 10.5c.4.45.78.45 1.14 0m6.4 0c.4.45.78.45 1.14 0" />
    <ellipse cx="12.15" cy="15.1" rx="1.62" ry="2.35" />
    <path d="m19.2 8.1 1.4-1.25m-.9 3.3 1.25-.2" />
  </svg>;
}

export function UpsetMoodSticker(props: MoodStickerProps) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>
    <path d="M12 2.17c5.55 0 9.78 4.2 9.78 9.82 0 5.66-4.18 9.84-9.78 9.84-5.57 0-9.76-4.16-9.76-9.84 0-5.62 4.18-9.82 9.76-9.82Z" />
    <path d="m6.45 9.5 2.62.55m6.05-.55 2.45-.75M8.15 15.35c1.07-1.02 2.35-1.52 3.85-1.52 1.5 0 2.8.5 3.88 1.52" />
    <path d="M7.25 11.65c-.04 1.3-.45 2.28-1.25 2.95-.62-.53-.96-1.26-.98-2.17 0-.76.37-1.5 1.11-2.2.67.34 1.05.82 1.12 1.42Zm12.8-4.16c-.02 1.08-.38 1.9-1.1 2.46-.52-.44-.8-1.05-.82-1.82 0-.63.3-1.25.92-1.84.56.28.89.68 1 1.2Z" />
  </svg>;
}

const STICKERS: Record<Mood, ComponentType<MoodStickerProps>> = {
  happy: HappyMoodSticker,
  calm: CalmMoodSticker,
  excited: ExcitedMoodSticker,
  longing: LongingMoodSticker,
  proud: ProudMoodSticker,
  tired: TiredMoodSticker,
  upset: UpsetMoodSticker,
};

export function MoodSticker({ mood, ...props }: MoodStickerProps & { mood: Mood }) {
  const Sticker = STICKERS[mood];
  return <Sticker {...props} />;
}
