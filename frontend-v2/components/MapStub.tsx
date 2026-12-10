"use client";

import dynamic from "next/dynamic";
import type { CSSProperties } from "react";
import type { GeoPin } from "@/components/RealMap";
import { useObjects } from "@/lib/cabinet";
import { T } from "@/lib/texts";
import Link from "next/link";
import { draftPath, editPath, objectPath } from "@/lib/paths";

const RealMap = dynamic(() => import("@/components/RealMap"), { ssr: false, loading: () => <div className="realmap" /> });

// Позиции схематичные: настоящие координаты придут вместе с картой
const SPOTS = [
  { left: 15, top: 68 },
  { left: 50, top: 50 },
  { left: 78, top: 26 },
  { left: 78, top: 76 },
  { left: 32, top: 30 },
  { left: 62, top: 82 },
];

/** Карта объектов: Leaflet, если есть координаты, иначе схема. */
export function MapStub() {
  const objects = useObjects();
  const shown = objects.slice(0, SPOTS.length);
  // Настоящая карта, когда у объектов есть координаты; иначе схема-заглушка
  // Мемоизирует React Compiler (метки не пересоздаются без изменения объектов)
  const geo: GeoPin[] = objects.flatMap((o) =>
        o.lat != null && o.lng != null
          ? [{ id: o.id, label: `${o.shortTitle} · ${o.readiness}`, lat: o.lat, lng: o.lng, good: o.readiness >= 60, href: o.status === "draft" ? draftPath(o.id) : objectPath(o.id) }]
          : [],
      );
  // Объекты, которые нельзя поставить на карту: адрес не найден геокодером или не заполнен
  const missing = objects.filter((o) => o.lat == null || o.lng == null);

  return (
    <>
      {geo.length ? (
        <>
          <RealMap pins={geo} attribution={false} />
          {missing.length ? (
            <div className="nogeo" role="note">
              <b>{T.ux.map.missingTitle}</b>
              <ul>
                {missing.map((o) => (
                  <li key={o.id}>
                    <span>{o.values?.address?.toString().trim() || o.place || o.shortTitle}</span>
                    <Link href={o.status === "draft" ? draftPath(o.id) : editPath(o.id)}>{T.ux.map.fixAddress}</Link>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </>
      ) : (
      <div className="mapbox">
        <svg viewBox="0 0 400 230" preserveAspectRatio="none" aria-hidden="true">
          <g fill="none" stroke="#ffc9a8" strokeWidth="1.2" opacity=".7">
            <path d="M60 160Q120 100 200 120T340 60" />
            <path d="M200 120Q230 180 310 180" />
            <path d="M60 160Q110 200 170 190" />
          </g>
        </svg>
        {shown.map((o, i) => {
          const pos: CSSProperties = { left: `${SPOTS[i].left}%`, top: `${SPOTS[i].top}%` };
          return (
            <div key={o.id} className={o.readiness >= 60 ? "pn g" : "pn"} style={pos}>
              <i />
              <span>
                {o.shortTitle.length > 18 ? `${o.shortTitle.slice(0, 17)}…` : o.shortTitle} · {o.readiness}
              </span>
            </div>
          );
        })}
        {shown.length === 0 ? <p className="mut small" style={{ position: "absolute", inset: "40% 0 0", textAlign: "center" }}>{T.objects.map.none}</p> : null}
      </div>
      )}
    </>
  );
}
