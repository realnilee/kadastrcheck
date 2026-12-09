/**
 * Типы данных фронтенда. Должны совпадать с API_CONTRACT.md (в корне проекта).
 * Пока бэкенда нет, данные приходят из lib/mocks.ts через lib/api.ts.
 */

export type FieldValue = string | boolean;
/** Значения полей мастера по ключам из lib/wizard-config.ts */
export type Values = Record<string, FieldValue>;

export type PropertyType = "private" | "commercial" | "investment";
export type ObjectStatus = "published" | "review" | "draft";
export type ReadinessLevel = "good" | "gaps" | "bad";

export interface PropertyObject {
  id: string;
  title: string;
  /** Короткое название для списков, например «Офис, Тверская 18» */
  shortTitle: string;
  /** Город или регион */
  place: string;
  /** Цена или пометка, например «черновик» (готовая строка для показа) */
  priceLabel: string;
  type: PropertyType;
  /** Готовность к продаже, 0–100 */
  readiness: number;
  status: ObjectStatus;
  /** Число заявок; null, если объект не опубликован */
  leads: number | null;
  /** Значения полей мастера: нужны, чтобы править объект и строить отчёт и страницу */
  values?: Values;
  /** Координаты для карты; бэкенд отдаёт их после геокодинга адреса (в демо ориентировочные) */
  lat?: number | null;
  lng?: number | null;
  /** Миниатюры загруженных фото (пока лежат в браузере) */
  photos?: string[];
}

export interface LeadSource {
  label: string;
  /** Доля в процентах */
  share: number;
  color: string;
}

export interface Dashboard {
  objectsInWork: number;
  objectsDelta: string;
  leadsWeek: number;
  leadsDelta: string;
  avgReadiness: number;
  gapsCount: number;
  views: number;
  viewsDelta: string;
  leadsByDay: { labels: string[]; values: number[]; hotIndex: number };
  sources: LeadSource[];
  sourcesTotal: number;
  newLeads: number;
}

export interface CurrentUser {
  name: string;
  firstName: string;
  initials: string;
  role: string;
  plan: string;
}

/** Уровень готовности по баллу. Временное правило, настоящий балл считает бэкенд. */
export function readinessLevel(score: number): ReadinessLevel {
  if (score >= 80) return "good";
  if (score >= 40) return "gaps";
  return "bad";
}

/* Отчёт по объекту (см. API_CONTRACT.md) */

export interface ReportPoint {
  title: string;
  text: string;
  /** Откуда взят факт, например «OpenStreetMap, на 02.12.2026» */
  source?: string;
}

export interface ReportPitfall extends ReportPoint {
  severity: "bad" | "warn";
  /** Плашка: «Блокирует сделку», «Влияет на цену» */
  badge: string;
  /** Как исправить */
  how?: string;
  /** Проверено ли юристом; не задано, если проверка не применима */
  legalChecked?: boolean;
}

export interface ReportImprovement {
  points: number;
  title: string;
  text: string;
}

export interface ReportText {
  key: string;
  label: string;
  body: string;
}

export interface ReportScoreItem {
  label: string;
  got: number;
  max: number;
}

export interface Report {
  objectId: string;
  summary: string;
  advantages: ReportPoint[];
  pitfalls: ReportPitfall[];
  improvements: ReportImprovement[];
  texts: ReportText[];
  scoreBreakdown: ReportScoreItem[];
  location: { walkability: string; floatTitle: string; floatSub: string; pills: string[] };
  /** [v0.2] Состояние фоновых частей отчёта: пока pending, экран сам обновляется */
  aiStatus?: "none" | "pending" | "ready" | "failed";
  locationStatus?: "none" | "pending" | "ok" | "not_found" | "failed";
  readiness?: number;
  disclaimer?: string;
}

/* Публичная страница объекта и заявки (см. API_CONTRACT.md) */

export interface MapPoint {
  label: string;
  /** Позиция на схеме в процентах */
  left: number;
  top: number;
  good: boolean;
}

export interface ChatQuick {
  question: string;
  answer: string;
}

export interface PublicListing {
  objectId: string;
  chips: { label: string; tone: "info" | "ok" | "acc" | "warn" }[];
  headline: string;
  address: string;
  facts: { value: string; label: string }[];
  about: string;
  advantages: string[];
  mustKnow: string[];
  /** Сколько стоит объект: число для расчёта и готовая строка для показа */
  price: number;
  priceLabel: string;
  pricePerUnit: string;
  pins: MapPoint[];
  chat: { greeting: string; quick: ChatQuick[] };
  /** [v0.2] Ссылки на фото с бэкенда и координаты для карты */
  photos?: string[];
  lat?: number | null;
  lng?: number | null;
}

export type LeadRole = "Покупатель" | "Инвестор" | "Агент";

export interface Lead {
  id: string;
  objectId: string;
  name: string;
  contact: string;
  role: LeadRole;
  /** Откуда пришла заявка: страница, Telegram, соцсети, ссылка */
  source: "page";
  consent: true;
  createdAt: number;
}

/* Заявки (экран «Заявки») */

export type LeadStatus = "new" | "work" | "closed";

export interface LeadRow {
  id: string;
  name: string;
  contact: string;
  role: LeadRole;
  objectId: string;
  /** Готовая подпись времени: «сегодня 14:20», «вчера» */
  whenLabel: string;
  status: LeadStatus;
}

export interface ChatQuestion {
  text: string;
  count: number;
}

/* [v0.2] Telegram и чат (см. API_CONTRACT.md) */

export interface TelegramStatus {
  botConfigured: boolean;
  connected: boolean;
  botUsername: string | null;
  tgUsername: string | null;
  linkedAt: string | null;
}

export interface ChatAnswer {
  answer: string;
  answeredBy: "quick" | "llm" | "fallback";
}
