import type {
  AnalyzeRequest,
  AnalyzeResponse,
  AreaBoundary,
  BusinessType,
  CandidatePointsResponse,
  ComparisonCreateRequest,
  ComparisonStatus,
  ComparisonSummary,
  GeocodeAreaResult,
  GeocodeResult,
  ScoringProfile,
  ScoringProfileIn,
  User,
} from "./types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_BASE_URL}${path}`, { ...init, credentials: "include" });
}

/** FastAPI отдаёт ошибки как {"detail": "текст"} или, для 422 валидации, как
 * {"detail": [{"msg": "...", "loc": [...], ...}, ...]} — без разбора пользователь видел
 * сырой JSON прямо в блоке ошибки. Разбираем в читаемую строку, с запасным вариантом
 * на случай нестандартного тела ответа. */
async function extractErrorDetail(res: Response): Promise<string> {
  let body: unknown;
  try {
    body = await res.json();
  } catch {
    return `${res.status}`;
  }
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((e) => (e && typeof e === "object" && "msg" in e ? String((e as { msg: unknown }).msg) : JSON.stringify(e)))
      .join("; ");
  }
  return `${res.status}`;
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
    throw new Error(`Ошибка анализа: ${await extractErrorDetail(res)}`);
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
    throw new Error(`Не удалось запустить сравнение: ${await extractErrorDetail(res)}`);
  }
  return res.json();
}

export async function fetchComparisonStatus(id: number): Promise<ComparisonStatus> {
  const res = await apiFetch(`/api/comparisons/${id}`);
  if (!res.ok) {
    throw new Error(`Не удалось получить статус сравнения: ${await extractErrorDetail(res)}`);
  }
  return res.json();
}

export async function cancelComparison(id: number): Promise<ComparisonStatus> {
  const res = await apiFetch(`/api/comparisons/${id}/cancel`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Не удалось отменить сравнение: ${await extractErrorDetail(res)}`);
  }
  return res.json();
}

// Геокодинг (Nominatim) проксируется через бэкенд, а не вызывается прямо из браузера —
// там легко держать одну общую на всех пользователей очередь запросов и соблюдать
// лимит сервиса в 1 запрос/сек (см. backend/app/services/nominatim_client.py), что
// клиентский debounce в одной вкладке физически не гарантирует при нескольких
// одновременных пользователях продукта.
export async function geocodeSearch(query: string): Promise<GeocodeResult[]> {
  const res = await apiFetch(`/api/geocode/search?q=${encodeURIComponent(query)}`);
  if (!res.ok) {
    throw new Error(`Не удалось найти адрес: ${await extractErrorDetail(res)}`);
  }
  return res.json();
}

export async function geocodeReverse(lat: number, lng: number): Promise<{ display_name?: string }> {
  const res = await apiFetch(`/api/geocode/reverse?lat=${lat}&lng=${lng}`);
  if (!res.ok) {
    throw new Error(`Не удалось определить адрес: ${await extractErrorDetail(res)}`);
  }
  return res.json();
}

export async function geocodeArea(query: string): Promise<GeocodeAreaResult> {
  const res = await apiFetch(`/api/geocode/area?q=${encodeURIComponent(query)}`);
  if (!res.ok) {
    throw new Error(`Не удалось найти район: ${await extractErrorDetail(res)}`);
  }
  return res.json();
}

export async function fetchCandidatePoints(area: AreaBoundary, maxPoints: number): Promise<CandidatePointsResponse> {
  const areaPayload =
    area.type === "circle"
      ? { type: "circle" as const, center: area.center, radius_m: area.radiusM }
      : { type: "polygon" as const, rings: area.rings };
  const res = await apiFetch("/api/candidate-points", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ area: areaPayload, max_points: maxPoints }),
  });
  if (!res.ok) {
    throw new Error(`Не удалось подобрать точки по реальным зданиям: ${await extractErrorDetail(res)}`);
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
