import type { Entry } from "./types";

type FieldError = { field: string; type: string; message: string };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: FieldError[] = [],
    readonly current: Entry | null = null,
    readonly retryAfter: number | null = null,
  ) {
    super(message);
  }
}

export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return "알 수 없는 오류가 생겼어요.";
  if (error.retryAfter) return `요청이 너무 많아요. ${error.retryAfter}초 뒤에 다시 시도해 주세요.`;
  return error.message;
}
export const hasCode = (error: unknown, code: string) => error instanceof ApiError && error.code === code;
