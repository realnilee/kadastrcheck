"use client";

import dynamic from "next/dynamic";
import { useMemo, useState, type CSSProperties } from "react";
import type { GeoPin } from "@/components/RealMap";
import { useObjects } from "@/lib/cabinet";
import { T } from "@/lib/texts";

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

/** Схематичная карта-заглушка с переключателем «все / пробелы». Позже заменяется на Leaflet вместе с проектом Коли. */
export function MapStub() {
  const objects = useObjects();
  const [gapsOnly, setGapsOnly] = useState(false);
  const filtered = gapsOnly ? objects.filter((o) => o.readiness < 60) : objects;
  const shown = filtered.slice(0, SPOTS.length);
  // Настоящая карта, когда у объектов есть координаты; иначе схема-заглушка
  const geo = useMemo<GeoPin[]>(
    () =>
      filtered.flatMap((o) =>
        o.lat !== undefined && o.lng !== undefined
          ? [{ id: o.id, label: `${o.shortTitle} · ${o.readiness}`, lat: o.lat, lng: o.lng, good: o.readiness >= 60, href: o.status === "draft" ? `/new?draft=${o.id}` : `/objects/${o.id}` }]
          : [],
      ),
    [filtered],
  );
  const noCoords = filtered.length - geo.length;

  return (
    <>
      <div className="seg" role="group" aria-label={T.objects.map.title} style={{ marginBottom: 8 }}>
        <button type="button" className={gapsOnly ? undefined : "on"} aria-pressed={!gapsOnly} onClick={() => setGapsOnly(false)}>
          {T.objects.map.all}
        </button>
        <button type="button" className={gapsOnly ? "on" : undefined} aria-pressed={gapsOnly} onClick={() => setGapsOnly(true)}>
          {T.objects.map.gaps}
        </button>
      </div>
      {geo.length ? (
        <>
          <RealMap pins={geo} />
          {noCoords > 0 ? <p className="hint">{T.ux.map.noCoords(noCoords)}</p> : null}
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
