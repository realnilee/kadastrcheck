/**
 * Слой доступа к данным. Сейчас возвращает моки.
 * Когда Коля закончит API (см. API_CONTRACT.md), тела функций заменяются
 * на fetch к бэкенду, а экраны не меняются.
 */
import { mockChatQuestions, mockDashboard, mockLeads, mockListings, mockObjects, mockReports, mockUser } from "./mocks";
import type { ChatQuestion, CurrentUser, Dashboard, LeadRow, PropertyObject, PublicListing, Report } from "./types";

export async function getCurrentUser(): Promise<CurrentUser> {
  return mockUser;
}

export async function getObjects(): Promise<PropertyObject[]> {
  return mockObjects;
}

export async function getDashboard(): Promise<Dashboard> {
  return mockDashboard;
}

/** Демо-объект по id; объекты из мастера лежат в браузере и сюда не попадают. */
export async function getObject(id: string): Promise<PropertyObject | null> {
  return mockObjects.find((o) => o.id === id) ?? null;
}

/** Отчёт по объекту; null, если для объекта его ещё нет. */
export async function getReport(id: string): Promise<Report | null> {
  return mockReports[id] ?? null;
}

/** Данные публичной страницы; null, если для объекта страница не подготовлена. */
export async function getPublicListing(id: string): Promise<PublicListing | null> {
  return mockListings[id] ?? null;
}

/** Заявки с демо-объектов. Заявки с публичной страницы пока лежат в браузере (lib/leads.ts). */
export async function getLeads(): Promise<LeadRow[]> {
  return mockLeads;
}

/** id объектов, для которых подготовлена публичная страница. */
export async function getPublicPageIds(): Promise<string[]> {
  return Object.keys(mockListings);
}

/** Частые вопросы из чата на публичных страницах. */
export async function getChatQuestions(): Promise<ChatQuestion[]> {
  return mockChatQuestions;
}
