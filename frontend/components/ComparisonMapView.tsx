"use client";

import { useEffect, useRef } from "react";
import type { Circle, CircleMarker, Map as LeafletMap, Marker, Polygon, Polyline } from "leaflet";
import { escapeHtml } from "@/lib/escapeHtml";
import { TILE_LAYER_ATTRIBUTION, TILE_LAYER_MAX_ZOOM, TILE_LAYER_URL } from "@/lib/mapTiles";
import { CATEGORY_COLOR } from "@/lib/pointCategories";
import type { AreaBoundary, CandidatePoint, LatLng, MapPointDto } from "@/lib/types";

export type { CandidatePoint } from "@/lib/types";

const DEFAULT_CENTER: [number, number] = [55.876, 37.596];
const DEFAULT_ZOOM = 15;

interface Props {
  points: CandidatePoint[];
  radiusM: number;
  onMapClick?: (lat: number, lng: number) => void;
  onRemovePoint?: (index: number) => void;
  /** Пока включено, клики по карте идут в onDrawClick (добавление вершины контура),
   * а не в onMapClick (добавление обычной точки сравнения). */
  drawMode?: boolean;
  onDrawClick?: (lat: number, lng: number) => void;
  /** Вершины контура, который сейчас рисуется — превью пунктиром, обновляется по ходу клика. */
  drawingVertices?: LatLng[];
  /** Зафиксированная зона поиска (из текстового поиска района или после завершения
   * рисования) — рисуется отдельно от точек-кандидатов, пунктирным контуром. */
  areaShape?: AreaBoundary | null;
  /** Реальные точки анализа (конкуренты/инфраструктура/транспорт/офисы/кадастр) по уже
   * готовым точкам сравнения — показываются поверх, теми же цветами, что и в MapView. */
  resultPoints?: MapPointDto[];
  /** Карта только для просмотра результатов — клики по ней ничего не делают. */
  readOnly?: boolean;
}

/** Карта для режима сравнения: клик ДОБАВЛЯЕТ точку в список (не заменяет текущую,
 * как в одноточечном MapView), клик по уже поставленной метке — убирает её. В режиме
 * рисования контура (drawMode) клики вместо этого добавляют вершину области поиска. */
export function ComparisonMapView({
  points,
  radiusM,
  onMapClick,
  onRemovePoint,
  drawMode,
  onDrawClick,
  drawingVertices,
  areaShape,
  resultPoints,
  readOnly,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<LeafletMap | null>(null);
  const leafletRef = useRef<typeof import("leaflet") | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const circlesRef = useRef<Circle[]>([]);
  const resultMarkersRef = useRef<CircleMarker[]>([]);
  const drawingLineRef = useRef<Polyline | null>(null);
  const areaShapeRef = useRef<Polygon | Circle | null>(null);
  const onMapClickRef = useRef(onMapClick);
  onMapClickRef.current = onMapClick;
  const onRemovePointRef = useRef(onRemovePoint);
  onRemovePointRef.current = onRemovePoint;
  const drawModeRef = useRef(drawMode);
  drawModeRef.current = drawMode;
  const onDrawClickRef = useRef(onDrawClick);
  onDrawClickRef.current = onDrawClick;
  const readOnlyRef = useRef(readOnly);
  readOnlyRef.current = readOnly;

  useEffect(() => {
    let destroyed = false;

    async function init() {
      const L = await import("leaflet");
      if (destroyed || !containerRef.current) return;

      const map = L.map(containerRef.current).setView(DEFAULT_CENTER, DEFAULT_ZOOM);
      // Leaflet с версии 1.9 добавляет флаг Украины в атрибуцию по умолчанию (собственное
      // заявление авторов библиотеки) — у нас прикладной продукт без политического
      // позиционирования, поэтому возвращаем префикс к обычному тексту без флага.
      map.attributionControl.setPrefix("Leaflet");
      L.tileLayer(TILE_LAYER_URL, {
        attribution: TILE_LAYER_ATTRIBUTION,
        maxZoom: TILE_LAYER_MAX_ZOOM,
      }).addTo(map);

      map.on("click", (e) => {
        if (readOnlyRef.current) return;
        if (drawModeRef.current) {
          onDrawClickRef.current?.(e.latlng.lat, e.latlng.lng);
        } else {
          onMapClickRef.current?.(e.latlng.lat, e.latlng.lng);
        }
      });

      leafletRef.current = L;
      mapRef.current = map;
    }

    init();

    return () => {
      destroyed = true;
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const L = leafletRef.current;
    const map = mapRef.current;
    if (!L || !map) return;

    markersRef.current.forEach((m) => m.remove());
    circlesRef.current.forEach((c) => c.remove());

    markersRef.current = points.map((p, i) => {
      const icon = L.divIcon({
        className: "",
        html: `<div style="display:flex;align-items:center;justify-content:center;width:24px;height:24px;background:#2563eb;color:#fff;font-size:11px;font-weight:600;border:2px solid #fff;border-radius:9999px;box-shadow:0 2px 6px rgba(15,23,42,0.25);">${
          i + 1
        }</div>`,
        iconSize: [24, 24],
        iconAnchor: [12, 12],
      });
      const addressSuffix = p.address ? ` (${p.address})` : "";
      const marker = L.marker([p.lat, p.lng], { icon })
        // p.label — текст пользователя (низкий риск), p.address — из обратного геокодинга
        // Nominatim (редактируемые OSM-данные) — оба экранируем, Leaflet рендерит tooltip
        // как сырой HTML (см. lib/escapeHtml.ts).
        .bindTooltip(
          `${i + 1}. ${escapeHtml(p.label)}${escapeHtml(addressSuffix)}${readOnly ? "" : " — нажмите, чтобы убрать"}`
        )
        .addTo(map);
      if (!readOnly) {
        marker.on("click", () => onRemovePointRef.current?.(i));
      }
      return marker;
    });

    circlesRef.current = points.map((p) =>
      L.circle([p.lat, p.lng], {
        radius: radiusM,
        color: "#2563eb",
        weight: 1.5,
        fillColor: "#2563eb",
        fillOpacity: 0.07,
      }).addTo(map)
    );
  }, [points, radiusM, readOnly]);

  // Реальные точки анализа (конкуренты/инфраструктура/...) вокруг каждой готовой точки.
  useEffect(() => {
    const L = leafletRef.current;
    const map = mapRef.current;
    if (!L || !map) return;

    resultMarkersRef.current.forEach((m) => m.remove());
    resultMarkersRef.current = (resultPoints ?? []).map((p) => {
      const ratingSuffix = p.rating ? ` — ${p.rating}★ (${p.review_count ?? 0} отзывов)` : "";
      return L.circleMarker([p.lat, p.lng], {
        radius: 5,
        color: "#ffffff",
        weight: 1.5,
        fillColor: CATEGORY_COLOR[p.category],
        fillOpacity: 0.9,
      })
        .bindTooltip(`${escapeHtml(p.name)}${escapeHtml(ratingSuffix)}`)
        .addTo(map);
    });
  }, [resultPoints]);

  // Превью рисуемого от руки контура области поиска.
  useEffect(() => {
    const L = leafletRef.current;
    const map = mapRef.current;
    if (!L || !map) return;

    drawingLineRef.current?.remove();
    drawingLineRef.current = null;

    if (drawingVertices && drawingVertices.length > 0) {
      drawingLineRef.current = L.polyline(
        drawingVertices.map((v) => [v.lat, v.lng]),
        { color: "#ea580c", weight: 2, dashArray: "6 4" }
      ).addTo(map);
    }
  }, [drawingVertices]);

  // Зафиксированная зона поиска (из текстового поиска или после завершения рисования).
  useEffect(() => {
    const L = leafletRef.current;
    const map = mapRef.current;
    if (!L || !map) return;

    areaShapeRef.current?.remove();
    areaShapeRef.current = null;

    if (!areaShape) return;

    const style = { color: "#ea580c", weight: 2, dashArray: "6 4", fillColor: "#ea580c", fillOpacity: 0.05 };
    if (areaShape.type === "circle") {
      areaShapeRef.current = L.circle([areaShape.center.lat, areaShape.center.lng], {
        radius: areaShape.radiusM,
        ...style,
      }).addTo(map);
    } else {
      areaShapeRef.current = L.polygon(
        areaShape.rings.map((ring) => ring.map((v) => [v.lat, v.lng] as [number, number])),
        style
      ).addTo(map);
    }
  }, [areaShape]);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-xl border border-border shadow-sm">
      <div ref={containerRef} className="h-full w-full" />
    </div>
  );
}
