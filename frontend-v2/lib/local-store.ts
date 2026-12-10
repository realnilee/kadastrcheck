"use client";

/**
 * Список записей в localStorage с подпиской для React (useSyncExternalStore).
 * Нужен, пока нет бэкенда: объекты из мастера и заявки хранятся в браузере.
 */
import { useSyncExternalStore } from "react";

export function createStore<T>(key: string) {
  const event = `${key}-changed`;
  const EMPTY: T[] = [];
  let rawCache: string | null = null;
  let listCache: T[] = EMPTY;

  function read(): T[] {
    const raw = window.localStorage.getItem(key);
    if (raw === rawCache) return listCache;
    rawCache = raw;
    try {
      const parsed: unknown = raw ? JSON.parse(raw) : EMPTY;
      // Повреждённые или чужие данные (не список) игнорируем, чтобы экраны не падали
      listCache = Array.isArray(parsed) ? (parsed as T[]) : EMPTY;
    } catch {
      listCache = EMPTY;
    }
    return listCache;
  }

  function subscribe(cb: () => void): () => void {
    window.addEventListener("storage", cb);
    window.addEventListener(event, cb);
    return () => {
      window.removeEventListener("storage", cb);
      window.removeEventListener(event, cb);
    };
  }

  return {
    read,
    /** Записывает весь список и сообщает подписчикам. false, если браузер отказал (например, закончилось место). */
    write(list: T[]): boolean {
      try {
        window.localStorage.setItem(key, JSON.stringify(list));
      } catch {
        return false;
      }
      window.dispatchEvent(new Event(event));
      return true;
    },
    useList(): T[] {
      return useSyncExternalStore(subscribe, read, () => EMPTY);
    },
  };
}

/** true только в браузере, на сервере и при гидрации false. */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    () => () => {},
    () => true,
    () => false,
  );
}
