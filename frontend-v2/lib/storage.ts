"use client";

/**
 * Объекты, добавленные в мастере, хранятся в localStorage браузера (до подключения бэкенда).
 * Общая логика хранилища в local-store.ts.
 */
import { createStore, useHydrated } from "./local-store";
import { readinessScore, type Values } from "./wizard-config";
import { typeLabels } from "./texts";
import type { PropertyObject, PropertyType } from "./types";

export interface StoredObject {
  id: string;
  type: PropertyType;
  values: Values;
  /** Шаг мастера, на котором остановились (для «Продолжить») */
  step: number;
  status: "draft" | "review";
  updatedAt: number;
}

const store = createStore<StoredObject>("kadastrio_objects");

export const useStoredObjects = store.useList;
export { useHydrated };

export function saveObject(obj: StoredObject): void {
  store.write([obj, ...store.read().filter((o) => o.id !== obj.id)]);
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
  };
}
