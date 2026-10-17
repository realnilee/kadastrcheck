"use client";

import { X } from "lucide-react";
import type { CandidatePoint } from "./ComparisonMapView";
import { cardClass, fieldLabelTextClass, inputClass } from "./ControlPanel";

interface Props {
  points: CandidatePoint[];
  onLabelChange: (index: number, label: string) => void;
  onRemovePoint: (index: number) => void;
  emptyHint: string;
}

/** Редактируемый список точек — общий для ручного добавления (клик по карте в
 * "Сравнении") и для точек, сгенерированных автоподбором по району. Под каждым
 * лейблом — подтянутый адрес (обратный геокодинг), см. lib/geo.ts. */
export function PointsList({ points, onLabelChange, onRemovePoint, emptyHint }: Props) {
  return (
    <div className={cardClass}>
      <span className={fieldLabelTextClass}>Точки ({points.length})</span>
      {points.length === 0 ? (
        <p className="mt-1.5 text-[12px] leading-snug text-text-secondary">{emptyHint}</p>
      ) : (
        <ul className="mt-2 flex flex-col gap-2">
          {points.map((p, i) => (
            <li key={p.id} className="flex flex-col gap-1">
              <div className="flex items-center gap-2">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-[11px] font-semibold text-white">
                  {i + 1}
                </span>
                <input
                  type="text"
                  className={`${inputClass} py-1`}
                  value={p.label}
                  onChange={(e) => onLabelChange(i, e.target.value)}
                />
                <button
                  type="button"
                  onClick={() => onRemovePoint(i)}
                  className="flex h-7 w-7 shrink-0 cursor-pointer items-center justify-center rounded-lg text-text-secondary hover:bg-danger-bg hover:text-danger"
                  title="Убрать точку"
                >
                  <X size={14} />
                </button>
              </div>
              <p className="truncate pl-8 text-[11px] leading-snug text-text-secondary">
                {p.address === undefined ? "Определяем адрес…" : p.address === null ? "Адрес не найден" : p.address}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
