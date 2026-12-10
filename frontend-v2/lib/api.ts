/**
 * Слой доступа к данным для серверных страниц.
 *
 * Если задана NEXT_PUBLIC_API_BASE_URL (та же переменная, что у фронтенда Коли), данные идут из API по
 * docs/API_CONTRACT.md. Без неё работают моки (lib/mocks.ts), как раньше. Сессия: httpOnly cookie бэкенда,
 * серверные запросы пересылают её из запроса браузера. Ошибки бэкенда приходят как {"error", "message", "detail"}; читаем detail.
 */
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { mockChatQuestions, mockDashboard, mockLeads, mockListings, mockObjects, mockReports, mockUser } from "./mocks";
import type { ChatQuestion, CurrentUser, Dashboard, LeadRow, PropertyObject, PublicListing, Report } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");
export const isLive = Boolean(BASE);

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function detailOf(res: Response): Promise<string> {
  try {
    const d = ((await res.json()) as { detail?: unknown })?.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) return d.map((e) => (e && typeof e === "object" && "msg" in e ? String(e.msg) : JSON.stringify(e))).join("; ");
  } catch {
    /* тело не JSON */
  }
  return `Ошибка сервера (${res.status})`;
}

/** GET к бэкенду с cookie пользователя; 404 даёт null, остальные ошибки бросают ApiError. */
async function get<T>(path: string): Promise<T | null> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { headers: { cookie: (await cookies()).toString() }, cache: "no-store" });
  } catch {
    throw new ApiError(0, "Не удалось связаться с сервером. Проверьте, что бэкенд запущен.");
  }
  // Сессия закончилась или её нет: возвращаем на экран входа вместо страницы ошибки
  if (res.status === 401) redirect("/");
  if (res.status === 404) return null;
  // Сессия истекла или cookie нет: на экран входа (redirect бросает исключение и прерывает рендер)
  if (res.status === 401) redirect("/?expired=1");
  if (!res.ok) throw new ApiError(res.status, await detailOf(res));
  return (await res.json()) as T;
}

async function need<T>(path: string): Promise<T> {
  const v = await get<T>(path);
  if (v === null) throw new ApiError(404, "Не найдено");
  return v;
}

export async function getCurrentUser(): Promise<CurrentUser> {
  if (!isLive) return mockUser;
  // backend-v2 отдаёт профиль целиком: имя, инициалы, роль, тариф
  return need<CurrentUser>("/api/me");
}

export async function getObjects(): Promise<PropertyObject[]> {
  return isLive ? need<PropertyObject[]>("/api/objects") : mockObjects;
}

export async function getDashboard(): Promise<Dashboard> {
  return isLive ? need<Dashboard>("/api/dashboard?period=30d") : mockDashboard;
}

export async function getObject(id: string): Promise<PropertyObject | null> {
  return isLive ? get<PropertyObject>(`/api/objects/${encodeURIComponent(id)}`) : (mockObjects.find((o) => o.id === id) ?? null);
}

/** Отчёт по объекту; null, если для объекта его ещё нет. */
export async function getReport(id: string): Promise<Report | null> {
  return isLive ? get<Report>(`/api/objects/${encodeURIComponent(id)}/report`) : (mockReports[id] ?? null);
}

/** Данные публичной страницы; null, если страница не подготовлена (тогда фронтенд строит её из фактов объекта). */
export async function getPublicListing(id: string): Promise<PublicListing | null> {
  return isLive ? get<PublicListing>(`/api/public/objects/${encodeURIComponent(id)}`) : (mockListings[id] ?? null);
}

/** id объектов, у которых есть публичная страница: на бэкенде она открыта только у опубликованных. */
export async function getPublicPageIds(): Promise<string[]> {
  if (!isLive) return Object.keys(mockListings);
  return (await getObjects()).filter((o) => o.status === "published").map((o) => o.id);
}

export async function getLeads(): Promise<LeadRow[]> {
  return isLive ? need<LeadRow[]>("/api/leads") : mockLeads;
}

/** Частые вопросы из чата на публичных страницах. */
export async function getChatQuestions(): Promise<ChatQuestion[]> {
  return isLive ? need<ChatQuestion[]>("/api/leads/questions") : mockChatQuestions;
}
