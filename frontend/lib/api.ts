import type { AnalyzeRequest, AnalyzeResponse, BusinessType } from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export async function fetchBusinessTypes(): Promise<BusinessType[]> {
  const res = await fetch(`${API_BASE_URL}/api/business-types`);
  if (!res.ok) {
    throw new Error(`Не удалось загрузить типы бизнеса: ${res.status}`);
  }
  return res.json();
}

export async function analyzeLocation(req: AnalyzeRequest): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE_URL}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Ошибка анализа (${res.status}): ${detail}`);
  }
  return res.json();
}
