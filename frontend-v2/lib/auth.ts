"use client";

/** Заглушка входа: форма проверяет вид данных, а настоящая авторизация будет на стороне бэкенда. */
import { createStore } from "./local-store";
import type { CurrentUser } from "./types";

const store = createStore<{ email: string; name?: string }>("kadastrio_session_v2");

export function startSession(email: string, name?: string): void {
  store.write([{ email, name }]);
}

export function hasSession(): boolean {
  return store.read().length > 0;
}

/** Есть ли вход: для защиты экранов кабинета. */
export function useHasSession(): boolean {
  return store.useList().length > 0;
}

export function endSession(): void {
  store.write([]);
}

/** Профиль для интерфейса: если человек зарегистрировался под своим именем, подставляем его. */
export function useAccount(base: CurrentUser): CurrentUser {
  const s = store.useList()[0];
  if (!s?.name) return base;
  const parts = s.name.trim().split(/\s+/);
  return { ...base, name: s.name, firstName: parts[0], initials: parts.map((p) => p[0]).slice(0, 2).join("").toUpperCase() };
}
