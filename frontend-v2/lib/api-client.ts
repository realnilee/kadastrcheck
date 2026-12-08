"use client";

/**
 * Запросы из браузера (вход, заявки, статусы). Работают, только если задан NEXT_PUBLIC_API_BASE_URL,
 * иначе экраны используют локальные данные (localStorage). Cookie сессии ставит и читает бэкенд.
 */
import type { LeadRole, LeadStatus } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");
export const apiLive = Boolean(BASE);

/** Ошибка с текстом, который можно показать человеку. */
export class ClientApiError extends Error {}

async function call(method: string, path: string, body?: unknown): Promise<unknown> {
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
  const data: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    const d = (data as { detail?: unknown } | null)?.detail;
    const text = typeof d === "string" ? d : Array.isArray(d) ? d.map((e) => (e && typeof e === "object" && "msg" in e ? String(e.msg) : "")).join("; ") : "";
    throw new ClientApiError(text || `Ошибка сервера (${res.status})`);
  }
  return data;
}

export const apiLogin = (email: string, password: string) => call("POST", "/api/auth/login", { email, password });
export const apiRegister = (name: string, email: string, password: string) => call("POST", "/api/auth/register", { display_name: name, email, password });
export const apiLogout = () => call("POST", "/api/auth/logout");

export const apiCreateLead = (objectId: string, lead: { name: string; contact: string; role: LeadRole }) =>
  call("POST", `/api/public/objects/${encodeURIComponent(objectId)}/leads`, { ...lead, consent: true });

export const apiSetLeadStatus = (id: string, status: LeadStatus) => call("PATCH", `/api/leads/${encodeURIComponent(id)}`, { status });
