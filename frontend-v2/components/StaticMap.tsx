import type { CSSProperties } from "react";

export interface MapPin {
  label: string;
  /** Позиция в процентах */
  left: number;
  top: number;
  /** good — зелёный маркер, иначе красный */
  good: boolean;
}

/** Схематичная карта-заглушка с заданными метками (публичная страница). Позже заменяется на Leaflet. */
export function StaticMap({ pins }: { pins: MapPin[] }) {
  return (
    <div className="mapbox">
      <svg viewBox="0 0 400 230" preserveAspectRatio="none" aria-hidden="true">
        <g fill="none" stroke="#ffc9a8" strokeWidth="1.2" opacity=".7">
          <path d="M60 160Q120 100 200 120T340 60" />
          <path d="M200 120Q230 180 310 180" />
          <path d="M60 160Q110 200 170 190" />
        </g>
      </svg>
      {pins.map((p) => {
        const pos: CSSProperties = { left: `${p.left}%`, top: `${p.top}%` };
        return (
          <div key={p.label} className={p.good ? "pn g" : "pn"} style={pos}>
            <i />
            <span>{p.label}</span>
          </div>
        );
      })}
    </div>
  );
}
