"use client";

import dynamic from "next/dynamic";
import { useMemo } from "react";
import type { GeoPin } from "@/components/RealMap";

// Leaflet работает только в браузере
const RealMap = dynamic(() => import("@/components/RealMap"), { ssr: false, loading: () => <div className="realmap pubmap" /> });

/** Настоящая карта на публичной странице, когда бэкенд знает координаты объекта. */
export function PublicMap({ lat, lng, label }: { lat: number; lng: number; label: string }) {
  const pins = useMemo<GeoPin[]>(
    () => [
      {
        id: "object",
        label,
        lat,
        lng,
        good: true,
        // Ссылка из подсказки на метке: открыть это место на большой карте
        href: `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lng}#map=17/${lat}/${lng}`,
      },
    ],
    [lat, lng, label],
  );
  return (
    <div className="pubmap">
      <RealMap pins={pins} maxZoom={16} label={`Объект на карте: ${label}`} />
    </div>
  );
}
