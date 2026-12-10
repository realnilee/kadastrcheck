"use client";

/**
 * Запросы из браузера. Работают, только если задан NEXT_PUBLIC_API_BASE_URL (для backend-v2 это
 * http://localhost:8001), иначе экраны используют локальные данные (localStorage). Cookie сессии
 * ставит и читает бэкенд. Ошибки бэкенда: {"error", "message", "detail"} — показываем detail.
 */
import type { ChatAnswer, LeadRole, LeadStatus, PropertyObject, PropertyType, TelegramStatus, Values } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");
export const apiLive = Boolean(BASE);

/** Ошибка с текстом, который можно показать человеку; fields — ошибки по полям мастера (422). */
export class ClientApiError extends Error {
  constructor(
    message: string,
    public status = 0,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

async function call<T = unknown>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      credentials: "include",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ClientApiError("Не удалось связаться с сервером. Проверьте, что бэкенд запущен.");
  }
  const data: unknown = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const e = (data ?? {}) as { detail?: unknown; fields?: Record<string, string> };
    const d = e.detail;
    const text = typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => (x && typeof x === "object" && "msg" in x ? String(x.msg) : "")).join("; ") : "";
    throw new ClientApiError(text || `Ошибка сервера (${res.status})`, res.status, e.fields ?? {});
  }
  return data as T;
}

const enc = encodeURIComponent;

// Вход
export const apiLogin = (email: string, password: string) => call("POST", "/api/auth/login", { email, password });
export const apiRegister = (name: string, email: string, password: string) => call("POST", "/api/auth/register", { name, email, password });
export const apiLogout = () => call("POST", "/api/auth/logout");

// Объекты (мастер, удаление с отменой, публикация)
export interface ObjectInput {
  type: PropertyType;
  values: Values;
  step: number;
  status: "draft" | "review" | "published";
  /** Итоговый список: ссылки на уже загруженные фото и новые миниатюры (data URL) */
  photos?: string[];
}
export const apiCreateObject = (input: ObjectInput) => call<PropertyObject>("POST", "/api/objects", input);
export const apiUpdateObject = (id: string, input: ObjectInput) => call<PropertyObject>("PATCH", `/api/objects/${enc(id)}`, input);
export const apiDeleteObject = (id: string) => call("DELETE", `/api/objects/${enc(id)}`);
export const apiRestoreObject = (id: string) => call<PropertyObject>("POST", `/api/objects/${enc(id)}/restore`);
export const apiPublish = (id: string) => call<PropertyObject>("POST", `/api/objects/${enc(id)}/publish`);
export const apiUnpublish = (id: string) => call<PropertyObject>("POST", `/api/objects/${enc(id)}/unpublish`);
export const apiRegenerateTexts = (id: string) => call("POST", `/api/objects/${enc(id)}/report/regenerate`);

// Публичная страница
export const apiCreateLead = (objectId: string, lead: { name: string; contact: string; role: LeadRole }, source = "page") =>
  call("POST", `/api/public/objects/${enc(objectId)}/leads`, { ...lead, consent: true, source });
export const apiAsk = (objectId: string, message: string) => call<ChatAnswer>("POST", `/api/public/objects/${enc(objectId)}/chat`, { message });
// ИИ-менеджер собственника в кабинете (по всем его объектам)
export const apiAssistant = (message: string) => call<ChatAnswer>("POST", "/api/assistant", { message });
export const apiTrackView = (objectId: string) => call("POST", `/api/public/objects/${enc(objectId)}/view`);

// Заявки
export const apiSetLeadStatus = (id: string, status: LeadStatus) => call("PATCH", `/api/leads/${enc(id)}`, { status });

// Telegram
export const apiTelegramStatus = () => call<TelegramStatus>("GET", "/api/telegram");
export const apiTelegramLink = () => call<{ url: string; expiresInSec: number }>("POST", "/api/telegram/link");
export const apiTelegramUnlink = () => call("DELETE", "/api/telegram");
export const apiTelegramTest = () => call("POST", "/api/telegram/test");

// Помощь при вводе в мастере
export interface AddressSuggestion {
  value: string;
  lat: number | null;
  lng: number | null;
  /** Найден дом, а не только улица или город */
  exact: boolean;
  /** Кадастровый номер дома или квартиры, если источник его знает */
  cadastral: string | null;
  source: string;
}
export interface CadastreLookup {
  found: boolean;
  source: string | null;
  message: string | null;
  data: {
    cadastral: string | null;
    address: string | null;
    areaM2: number | null;
    purpose: string | null;
    objectType: string | null;
    category: string | null;
    landCategory: string | null;
    cadastralCost: number | null;
    lat: number | null;
    lng: number | null;
  } | null;
}
export interface PreviewScore {
  readiness: number;
  tips: { points: number; title: string; text: string }[];
  pitfalls: number;
  blocking: number;
}
export const apiSuggestAddress = (q: string) => call<AddressSuggestion[]>("GET", `/api/address/suggest?q=${enc(q)}`);
export const apiCadastre = (number: string) => call<CadastreLookup>("GET", `/api/cadastre/${enc(number)}`);
export const apiPreview = (type: PropertyType, values: Values, photosCount: number) =>
  call<PreviewScore>("POST", "/api/objects/preview", { type, values, photosCount });
