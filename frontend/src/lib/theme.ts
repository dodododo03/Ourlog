import { readStore, writeStore } from "./storage";

/** system이면 휴대폰이나 PC의 설정을 따른다. 이 브라우저에만 저장한다. */
export type Theme = "system" | "light" | "dark";
const KEY = "ourlog.theme"; // index.html의 첫 화면용 스크립트도 이 이름을 쓴다.
const darkDevice = window.matchMedia("(prefers-color-scheme: dark)");
let current: Theme = readTheme();

function readTheme(): Theme {
  const saved = readStore("localStorage", KEY);
  return saved === "light" || saved === "dark" ? saved : "system";
}

function apply() {
  const root = document.documentElement;
  root.dataset.theme = current === "system" ? (darkDevice.matches ? "dark" : "light") : current;
  // 휴대폰 위쪽 상태 표시줄도 배경색에 맞춘다.
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", getComputedStyle(root).getPropertyValue("--color-background").trim());
}

export const getTheme = () => current;

export function setTheme(theme: Theme) {
  current = theme;
  writeStore("localStorage", KEY, theme === "system" ? null : theme);
  apply();
}

export function startTheme() {
  apply();
  darkDevice.addEventListener("change", apply);
}
