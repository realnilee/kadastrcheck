"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Map as LeafletMap, Circle, CircleMarker } from "leaflet";
import type { MapPointDto, PointCategory } from "@/lib/types";

// Дефолтный центр — Москва, район из референсного скриншота (Отрадное)
const DEFAULT_CENTER: [number, number] = [55.876, 37.596];
const DEFAULT_ZOOM = 15;

const CATEGORY_COLOR: Record<PointCategory, string> = {
  competitor: "#e11d48",
  infra: "#2563eb",
  transport: "#16a34a",
  office: "#9333ea",
  cadastre: "#ea580c",
};

interface Props {
  point: { lat: number; lng: number } | null;
  radiusM: number;
  points: MapPointDto[];
  onMapClick: (lat: number, lng: number) => void;
  /** Меняется при выборе адреса из поиска — чтобы (в отличие от обычного клика) ещё и приблизить карту. */
  flyToToken?: number;
}

const ADDRESS_SEARCH_ZOOM = 16;
const ALL_CATEGORIES: PointCategory[] = ["competitor", "infra", "transport", "office", "cadastre"];

export function MapView({ point, radiusM, points, onMapClick, flyToToken }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<LeafletMap | null>(null);
  const leafletRef = useRef<typeof import("leaflet") | null>(null);
  const markersRef = useRef<CircleMarker[]>([]);
  const circleRef = useRef<Circle | null>(null);
  const centerMarkerRef = useRef<CircleMarker | null>(null);
  const onMapClickRef = useRef(onMapClick);
  onMapClickRef.current = onMapClick;
  const lastFlyToTokenRef = useRef(flyToToken);
  const [visibleCategories, setVisibleCategories] = useState<Set<PointCategory>>(new Set(ALL_CATEGORIES));

  function toggleCategory(category: PointCategory) {
    setVisibleCategories((prev) => {
      const next = new Set(prev);
      if (next.has(category)) next.delete(category);
      else next.add(category);
      return next;
    });
  }

  const filteredPoints = useMemo(
    () => points.filter((p) => visibleCategories.has(p.category)),
    [points, visibleCategories]
  );

  useEffect(() => {
    let destroyed = false;

    async function init() {
      const L = await import("leaflet");
      if (destroyed || !containerRef.current) return;

      const map = L.map(containerRef.current).setView(DEFAULT_CENTER, DEFAULT_ZOOM);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        maxZoom: 19,
      }).addTo(map);

      map.on("click", (e) => {
        onMapClickRef.current(e.latlng.lat, e.latlng.lng);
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

  // Точка + круг радиуса
  useEffect(() => {
    const L = leafletRef.current;
    const map = mapRef.current;
    if (!L || !map) return;

    centerMarkerRef.current?.remove();
    circleRef.current?.remove();

    if (point) {
      centerMarkerRef.current = L.circleMarker([point.lat, point.lng], {
        radius: 8,
        color: "#1e3a8a",
        weight: 2,
        fillColor: "#2563eb",
        fillOpacity: 1,
      }).addTo(map);

      circleRef.current = L.circle([point.lat, point.lng], {
        radius: radiusM,
        color: "#2563eb",
        weight: 2,
        fillColor: "#2563eb",
        fillOpacity: 0.12,
      }).addTo(map);

      const isFromAddressSearch = flyToToken !== undefined && flyToToken !== lastFlyToTokenRef.current;
      if (isFromAddressSearch) {
        map.setView([point.lat, point.lng], ADDRESS_SEARCH_ZOOM);
      } else {
        map.setView([point.lat, point.lng]);
      }
      lastFlyToTokenRef.current = flyToToken;
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [point, radiusM, flyToToken]);

  // Точки организаций
  useEffect(() => {
    const L = leafletRef.current;
    const map = mapRef.current;
    if (!L || !map) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = filteredPoints.map((p) => {
      const ratingSuffix = p.rating ? ` — ${p.rating}★ (${p.review_count ?? 0} отзывов)` : "";
      return L.circleMarker([p.lat, p.lng], {
        radius: 6,
        color: "#ffffff",
        weight: 1.5,
        fillColor: CATEGORY_COLOR[p.category],
        fillOpacity: 0.95,
      })
        .bindTooltip(`${p.name}${ratingSuffix}`)
        .addTo(map);
    });
  }, [filteredPoints]);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-xl border border-slate-200">
      <div ref={containerRef} className="h-full w-full" />
      <div className="absolute bottom-3 left-3 z-[1000] rounded-lg bg-white/90 p-2 text-xs shadow-md backdrop-blur-sm">
        {LEGEND_ITEMS.map(([category, label]) => {
          const active = visibleCategories.has(category);
          return (
            <button
              key={category}
              type="button"
              onClick={() => toggleCategory(category)}
              className="flex w-full items-center gap-1.5 rounded px-1 py-0.5 text-left hover:bg-slate-100"
              title={active ? "Скрыть на карте" : "Показать на карте"}
            >
              <span
                className="inline-block h-2.5 w-2.5 rounded-full border border-white"
                style={{ backgroundColor: active ? CATEGORY_COLOR[category] : "#cbd5e1" }}
              />
              <span className={active ? "text-slate-700" : "text-slate-400 line-through"}>{label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

const LEGEND_ITEMS: [PointCategory, string][] = [
  ["competitor", "Конкуренты"],
  ["infra", "Инфраструктура"],
  ["transport", "Транспорт"],
  ["office", "Офисы"],
  ["cadastre", "Кадастр (ЕГРН)"],
];
