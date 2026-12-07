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
      listCache = raw ? (JSON.parse(raw) as T[]) : EMPTY;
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
    /** Записывает весь список и сообщает подписчикам. */
    write(list: T[]): void {
      window.localStorage.setItem(key, JSON.stringify(list));
      window.dispatchEvent(new Event(event));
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
