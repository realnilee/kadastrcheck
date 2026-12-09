"use client";

import { useEffect } from "react";
import { apiLive, apiTrackView } from "@/lib/api-client";

/**
 * Считает просмотр публичной страницы (показатель «Просмотры» в кабинете). Запрос из браузера,
 * а не из серверного рендера: тот может запрашивать данные страницы несколько раз. Повторные
 * просмотры одного посетителя бэкенд отсекает сам.
 */
export function ViewTracker({ objectId }: { objectId: string }) {
  useEffect(() => {
    if (apiLive) apiTrackView(objectId).catch(() => null);
  }, [objectId]);
  return null;
}
