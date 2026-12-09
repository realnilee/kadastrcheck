"use client";

import { useSyncExternalStore } from "react";

export interface Toast {
  id: number;
  text: string;
  /** Необязательное действие, например «Отменить» */
  action?: { label: string; run: () => void };
  tone?: "ok" | "info";
}

let list: Toast[] = [];
let seq = 0;
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());

export function dismissToast(id: number): void {
  list = list.filter((t) => t.id !== id);
  emit();
}

/** Показывает сообщение на 6 секунд (с действием дольше, чтобы успеть нажать). */
export function toast(text: string, opts: { action?: Toast["action"]; tone?: Toast["tone"] } = {}): void {
  const id = ++seq;
  list = [...list.slice(-2), { id, text, ...opts }];
  emit();
  window.setTimeout(() => dismissToast(id), opts.action ? 9000 : 5000);
}

const EMPTY: Toast[] = [];
export function useToasts(): Toast[] {
  return useSyncExternalStore(
    (cb) => {
      subs.add(cb);
      return () => subs.delete(cb);
    },
    () => list,
    () => EMPTY,
  );
}
