import type { AreaBoundary, LatLng } from "./types";

const METERS_PER_DEGREE_LAT = 111320;
// Если у найденного места нет полигона границ (точный адрес, мелкий POI) —
// честный fallback: круг вокруг точки такого радиуса, а не тихая ошибка.
const FALLBACK_AREA_RADIUS_M = 1500;
// Предохранитель на число проверяемых узлов сетки, чтобы клик по огромной области
// (например, весь город) с маленьким лимитом точек не подвесил вкладку.
const MAX_GRID_CANDIDATES = 5000;

function metersPerDegreeLng(lat: number): number {
  return METERS_PER_DEGREE_LAT * Math.cos((lat * Math.PI) / 180);
}

function haversineDistanceM(a: LatLng, b: LatLng): number {
  const R = 6371000;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLng = toRad(b.lng - a.lng);
  const lat1 = toRad(a.lat);
  const lat2 = toRad(b.lat);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

function pointInRing(point: LatLng, ring: LatLng[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const yi = ring[i].lat;
    const xi = ring[i].lng;
    const yj = ring[j].lat;
    const xj = ring[j].lng;
    const intersect =
      yi > point.lat !== yj > point.lat &&
      point.lng < ((xj - xi) * (point.lat - yi)) / (yj - yi) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

/** rings — все кольца всех полигонов подряд (внешние контуры и дыры, в т.ч. из
 * MultiPolygon). XOR по кольцам корректно обрабатывает и дыры, и несколько
 * несвязанных контуров одновременно. */
export function pointInPolygon(point: LatLng, rings: LatLng[][]): boolean {
  let inside = false;
  for (const ring of rings) {
    if (pointInRing(point, ring)) inside = !inside;
  }
  return inside;
}

function isInsideArea(point: LatLng, area: AreaBoundary): boolean {
  if (area.type === "circle") {
    return haversineDistanceM(point, area.center) <= area.radiusM;
  }
  return pointInPolygon(point, area.rings);
}

function boundingBox(area: AreaBoundary): { minLat: number; maxLat: number; minLng: number; maxLng: number } {
  if (area.type === "circle") {
    const dLat = area.radiusM / METERS_PER_DEGREE_LAT;
    const dLng = area.radiusM / metersPerDegreeLng(area.center.lat);
    return {
      minLat: area.center.lat - dLat,
      maxLat: area.center.lat + dLat,
      minLng: area.center.lng - dLng,
      maxLng: area.center.lng + dLng,
    };
  }
  const points = area.rings.flat();
  return {
    minLat: Math.min(...points.map((p) => p.lat)),
    maxLat: Math.max(...points.map((p) => p.lat)),
    minLng: Math.min(...points.map((p) => p.lng)),
    maxLng: Math.max(...points.map((p) => p.lng)),
  };
}

function bboxAreaM2(bbox: ReturnType<typeof boundingBox>): number {
  const latSpanM = (bbox.maxLat - bbox.minLat) * METERS_PER_DEGREE_LAT;
  const midLat = (bbox.minLat + bbox.maxLat) / 2;
  const lngSpanM = (bbox.maxLng - bbox.minLng) * metersPerDegreeLng(midLat);
  return latSpanM * lngSpanM;
}

/** Равномерная сетка точек внутри зоны, число — не больше maxPoints. Шаг сетки
 * считается от площади зоны и maxPoints, не настраивается отдельно — это
 * эвристика для первой версии, не оптимизация по реальным данным локации. */
export function generateGridPoints(area: AreaBoundary, maxPoints: number): LatLng[] {
  if (maxPoints <= 0) return [];
  const bbox = boundingBox(area);
  // Площадь многоугольника в среднем заметно меньше площади его bbox (контуры
  // районов редко прямоугольные) — грубая поправка 0.6, чтобы шаг сетки не
  // оказался завышен для вытянутых/неправильных форм.
  const estimatedAreaM2 = area.type === "circle" ? Math.PI * area.radiusM ** 2 : bboxAreaM2(bbox) * 0.6;
  const spacingM = Math.max(Math.sqrt(estimatedAreaM2 / maxPoints), 150);

  const dLat = spacingM / METERS_PER_DEGREE_LAT;
  const midLat = (bbox.minLat + bbox.maxLat) / 2;
  const dLng = spacingM / metersPerDegreeLng(midLat);
  if (dLat <= 0 || dLng <= 0) return [];

  const candidates: LatLng[] = [];
  let evaluated = 0;
  outer: for (let lat = bbox.minLat; lat <= bbox.maxLat; lat += dLat) {
    for (let lng = bbox.minLng; lng <= bbox.maxLng; lng += dLng) {
      evaluated += 1;
      if (evaluated > MAX_GRID_CANDIDATES) break outer;
      const point = { lat, lng };
      if (isInsideArea(point, area)) candidates.push(point);
    }
  }

  if (candidates.length <= maxPoints) return candidates;

  // Равномерное прореживание, а не "первые N" — иначе при построчном сканировании
  // сетки отобранные точки могли бы сбиться в один угол области.
  const step = candidates.length / maxPoints;
  const thinned: LatLng[] = [];
  for (let i = 0; i < maxPoints; i++) {
    thinned.push(candidates[Math.floor(i * step)]);
  }
  return thinned;
}

export interface AreaSearchResult {
  area: AreaBoundary;
  label: string;
  isFallbackCircle: boolean;
}

/** Границы района/города через Nominatim (тот же бесплатный сервис, что уже
 * используется в AddressSearch.tsx для обычного геокодинга). Если у найденного
 * места нет полигона — честный fallback на круг, см. FALLBACK_AREA_RADIUS_M. */
export async function searchAreaBoundary(query: string): Promise<AreaSearchResult> {
  const url = new URL("https://nominatim.openstreetmap.org/search");
  url.searchParams.set("q", query);
  url.searchParams.set("format", "jsonv2");
  url.searchParams.set("polygon_geojson", "1");
  url.searchParams.set("limit", "1");
  url.searchParams.set("accept-language", "ru");

  const res = await fetch(url.toString());
  if (!res.ok) {
    throw new Error(`Не удалось найти район: ${res.status}`);
  }
  const data = await res.json();
  if (!Array.isArray(data) || data.length === 0) {
    throw new Error("Ничего не найдено по этому запросу");
  }
  const result = data[0];
  const geojson = result.geojson;

  if (geojson && (geojson.type === "Polygon" || geojson.type === "MultiPolygon")) {
    const polygons: number[][][][] = geojson.type === "Polygon" ? [geojson.coordinates] : geojson.coordinates;
    const rings: LatLng[][] = [];
    for (const polygon of polygons) {
      for (const ring of polygon) {
        rings.push(ring.map(([lng, lat]) => ({ lat, lng })));
      }
    }
    return { area: { type: "polygon", rings }, label: result.display_name, isFallbackCircle: false };
  }

  return {
    area: {
      type: "circle",
      center: { lat: parseFloat(result.lat), lng: parseFloat(result.lon) },
      radiusM: FALLBACK_AREA_RADIUS_M,
    },
    label: result.display_name,
    isFallbackCircle: true,
  };
}

/** Обратный геокодинг — адрес по координатам, тот же Nominatim, что и везде в проекте. */
export async function reverseGeocode(point: LatLng): Promise<string> {
  const url = new URL("https://nominatim.openstreetmap.org/reverse");
  url.searchParams.set("lat", String(point.lat));
  url.searchParams.set("lon", String(point.lng));
  url.searchParams.set("format", "jsonv2");
  url.searchParams.set("accept-language", "ru");

  const res = await fetch(url.toString());
  if (!res.ok) {
    throw new Error(`Не удалось определить адрес: ${res.status}`);
  }
  const data = await res.json();
  return data.display_name ?? "";
}

// Политика использования Nominatim ограничивает частоту запросов (~1/сек) — при
// геокодинге сразу нескольких сгенерированных точек это нужно соблюдать, иначе
// сервис начнёт отвечать ошибками/банить по IP.
const REVERSE_GEOCODE_DELAY_MS = 1100;

/** Обратный геокодинг нескольких точек ПОСЛЕДОВАТЕЛЬНО с паузой между запросами —
 * onResolved вызывается по мере готовности каждой точки, а не всех разом в конце,
 * чтобы UI мог показывать адреса постепенно. */
export async function reverseGeocodeSequential(
  points: { id: string; lat: number; lng: number }[],
  onResolved: (id: string, address: string | null) => void
): Promise<void> {
  for (let i = 0; i < points.length; i++) {
    const p = points[i];
    try {
      const address = await reverseGeocode({ lat: p.lat, lng: p.lng });
      onResolved(p.id, address);
    } catch {
      onResolved(p.id, null);
    }
    if (i < points.length - 1) {
      await new Promise((resolve) => setTimeout(resolve, REVERSE_GEOCODE_DELAY_MS));
    }
  }
}
