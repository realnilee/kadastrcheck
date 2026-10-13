import type { PointCategory } from "./types";

export const CATEGORY_COLOR: Record<PointCategory, string> = {
  competitor: "#e11d48",
  infra: "#2563eb",
  transport: "#16a34a",
  office: "#9333ea",
  cadastre: "#ea580c",
};

export const ALL_CATEGORIES: PointCategory[] = ["competitor", "infra", "transport", "office", "cadastre"];

export const LEGEND_ITEMS: [PointCategory, string][] = [
  ["competitor", "Конкуренты"],
  ["infra", "Инфраструктура"],
  ["transport", "Транспорт"],
  ["office", "Офисы"],
  ["cadastre", "Кадастр (ЕГРН)"],
];
