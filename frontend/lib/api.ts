import type {
  AnalyzeRequest,
  AnalyzeResponse,
  BusinessType,
  ComparisonCreateRequest,
  ComparisonStatus,
  ComparisonSummary,
  ScoringProfile,
  ScoringProfileIn,
  User,
} from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_BASE_URL}${path}`, { ...init, credentials: "include" });
}

export async function fetchBusinessTypes(): Promise<BusinessType[]> {
  const res = await apiFetch("/api/business-types");
  if (!res.ok) {
    throw new Error(`Не удалось загрузить типы бизнеса: ${res.status}`);
  }
  return res.json();
}

export async function analyzeLocation(req: AnalyzeRequest): Promise<AnalyzeResponse> {
  const res = await apiFetch("/api/analyze", {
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

export async function login(email: string, password: string): Promise<User> {
  const res = await apiFetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    throw new Error(res.status === 401 ? "Неверный email или пароль" : `Ошибка входа (${res.status})`);
  }
  return res.json();
}

export async function logout(): Promise<void> {
  await apiFetch("/api/auth/logout", { method: "POST" });
}

export async function fetchMe(): Promise<User> {
  const res = await apiFetch("/api/auth/me");
  if (!res.ok) {
    throw new Error("Не авторизован");
  }
  return res.json();
}

export async function fetchScoringProfiles(): Promise<ScoringProfile[]> {
  const res = await apiFetch("/api/scoring-profiles");
  if (!res.ok) {
    throw new Error(`Не удалось загрузить профили скоринга: ${res.status}`);
  }
  return res.json();
}

export async function createScoringProfile(req: ScoringProfileIn): Promise<ScoringProfile> {
  const res = await apiFetch("/api/scoring-profiles", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    throw new Error(`Не удалось сохранить профиль: ${res.status}`);
  }
  return res.json();
}

export async function updateScoringProfile(id: number, req: ScoringProfileIn): Promise<ScoringProfile> {
  const res = await apiFetch(`/api/scoring-profiles/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    throw new Error(`Не удалось обновить профиль: ${res.status}`);
  }
  return res.json();
}

export async function deleteScoringProfile(id: number): Promise<void> {
  const res = await apiFetch(`/api/scoring-profiles/${id}`, { method: "DELETE" });
  if (!res.ok) {
    throw new Error(`Не удалось удалить профиль: ${res.status}`);
  }
}

export async function createComparison(req: ComparisonCreateRequest): Promise<ComparisonStatus> {
  const res = await apiFetch("/api/comparisons", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`Не удалось запустить сравнение (${res.status}): ${detail}`);
  }
  return res.json();
}

export async function fetchComparisonStatus(id: number): Promise<ComparisonStatus> {
  const res = await apiFetch(`/api/comparisons/${id}`);
  if (!res.ok) {
    throw new Error(`Не удалось получить статус сравнения: ${res.status}`);
  }
  return res.json();
}

export async function fetchComparisons(): Promise<ComparisonSummary[]> {
  const res = await apiFetch("/api/comparisons");
  if (!res.ok) {
    throw new Error(`Не удалось загрузить историю сравнений: ${res.status}`);
  }
  return res.json();
}
