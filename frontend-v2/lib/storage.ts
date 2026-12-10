"use client";

/**
 * Объекты, добавленные или изменённые в браузере (до подключения бэкенда).
 * Запись с тем же id, что у демо-объекта, заменяет его. Удаление помечает запись (deleted),
 * для демо-объекта создаёт «надгробие» (tombstone), поэтому удаление можно отменить.
 */
import { createStore, useHydrated } from "./local-store";
import { readinessScore } from "./wizard-config";
import { typeLabels } from "./texts";
import type { PropertyObject, PropertyType, Values } from "./types";

export interface StoredObject {
  id: string;
  type: PropertyType;
  values: Values;
  photos?: string[];
  /** Шаг мастера, на котором остановились (для «Продолжить») */
  step: number;
  status: "draft" | "review" | "published";
  updatedAt: number;
  deleted?: boolean;
  /** Пустая запись, которая только скрывает демо-объект с этим id */
  tombstone?: boolean;
}

const store = createStore<StoredObject>("kadastrio_objects");

export const useStoredObjects = store.useList;
export { useHydrated };

export function saveObject(obj: StoredObject): boolean {
  return store.write([obj, ...store.read().filter((o) => o.id !== obj.id)]);
}

export function removeObject(id: string): void {
  const list = store.read();
  if (list.some((o) => o.id === id)) {
    store.write(list.map((o) => (o.id === id ? { ...o, deleted: true } : o)));
  } else {
    store.write([{ id, type: "private", values: {}, step: 0, status: "draft", updatedAt: Date.now(), deleted: true, tombstone: true }, ...list]);
  }
}

export function restoreObject(id: string): void {
  const list = store.read();
  const cur = list.find((o) => o.id === id);
  if (!cur) return;
  store.write(cur.tombstone ? list.filter((o) => o.id !== id) : list.map((o) => (o.id === id ? { ...o, deleted: false } : o)));
}

export function newObjectId(): string {
  return `obj-${Date.now().toString(36)}`;
}

function formatPrice(raw: string | boolean | undefined): string {
  const digits = typeof raw === "string" ? raw.replace(/\D/g, "") : "";
  return digits ? `${Number(digits).toLocaleString("ru-RU")} ₽` : "цена не указана";
}

/** Приводит сохранённый объект к виду строки таблицы. */
export function toPropertyObject(o: StoredObject): PropertyObject {
  const address = typeof o.values.address === "string" ? o.values.address.trim() : "";
  return {
    id: o.id,
    title: address || `${typeLabels[o.type]} объект без адреса`,
    shortTitle: address || `${typeLabels[o.type]} объект`,
    place: o.status === "draft" ? "Черновик" : "Новый объект",
    priceLabel: formatPrice(o.values.price),
    type: o.type,
    readiness: readinessScore(o.type, o.values),
    status: o.status,
    leads: o.status === "draft" ? null : 0,
    values: o.values,
    photos: o.photos,
  };
}
