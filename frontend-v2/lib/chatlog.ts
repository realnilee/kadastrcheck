"use client";

import { createStore } from "./local-store";

/** Вопросы покупателей из чата на публичной странице: показываются в блоке «Вопросы из чата». */
const store = createStore<{ text: string; at: number }>("kadastrio_chatlog");

export const useChatLog = store.useList;

export function logQuestion(text: string): void {
  const t = text.trim().slice(0, 200);
  if (t) store.write([{ text: t, at: Date.now() }, ...store.read()].slice(0, 500));
}
