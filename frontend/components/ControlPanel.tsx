"use client";

import type { BusinessType } from "@/lib/types";
import { AddressSearch } from "./AddressSearch";

interface Props {
  businessTypes: BusinessType[];
  businessType: string;
  onBusinessTypeChange: (v: string) => void;
  customBusinessLabel: string;
  onCustomBusinessLabelChange: (v: string) => void;
  radiusM: number;
  onRadiusChange: (v: number) => void;
  rentOverride: string;
  onRentOverrideChange: (v: string) => void;
  rentableArea: string;
  onRentableAreaChange: (v: string) => void;
  hasRenovation: boolean;
  onHasRenovationChange: (v: boolean) => void;
  hasPoint: boolean;
  loading: boolean;
  onAnalyze: () => void;
  onAddressSelect: (lat: number, lng: number, label: string) => void;
}

const inputClass =
  "w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400";

export function ControlPanel({
  businessTypes,
  businessType,
  onBusinessTypeChange,
  customBusinessLabel,
  onCustomBusinessLabelChange,
  radiusM,
  onRadiusChange,
  rentOverride,
  onRentOverrideChange,
  rentableArea,
  onRentableAreaChange,
  hasRenovation,
  onHasRenovationChange,
  hasPoint,
  loading,
  onAnalyze,
  onAddressSelect,
}: Props) {
  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <AddressSearch onSelect={onAddressSelect} />

      <div>
        <label className="mb-1 block text-sm font-medium text-slate-700">Тип бизнеса</label>
        <select className={inputClass} value={businessType} onChange={(e) => onBusinessTypeChange(e.target.value)}>
          {businessTypes.map((bt) => (
            <option key={bt.key} value={bt.key}>
              {bt.label}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label className="mb-1 block text-sm font-medium text-slate-700">
          Свой вариант типа бизнеса (необязательно)
        </label>
        <input
          type="text"
          placeholder="напр. зоомагазин, веганская кофейня"
          className={inputClass}
          value={customBusinessLabel}
          onChange={(e) => onCustomBusinessLabelChange(e.target.value)}
        />
        <p className="mt-1 text-xs text-slate-400">
          Если заполнено — переопределяет выбор выше. Теги для поиска конкурентов подбирает Ollama,
          точность ниже, чем у готовых типов.
        </p>
      </div>

      <div>
        <label className="mb-1 flex justify-between text-sm font-medium text-slate-700">
          <span>Радиус анализа</span>
          <span className="text-slate-500">{radiusM} м</span>
        </label>
        <input
          type="range"
          min={100}
          max={3000}
          step={50}
          value={radiusM}
          onChange={(e) => onRadiusChange(Number(e.target.value))}
          className="w-full"
        />
      </div>

      <div>
        <label className="mb-1 block text-sm font-medium text-slate-700">
          Площадь помещения, м² (необязательно)
        </label>
        <input
          type="number"
          placeholder="по умолчанию — типичная для типа бизнеса"
          className={inputClass}
          value={rentableArea}
          onChange={(e) => onRentableAreaChange(e.target.value)}
        />
      </div>

      <label className="flex items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          checked={hasRenovation}
          onChange={(e) => onHasRenovationChange(e.target.checked)}
          className="h-4 w-4 rounded border-slate-300"
        />
        Помещение уже с отделкой (не нужен капитальный ремонт)
      </label>

      <div>
        <label className="mb-1 block text-sm font-medium text-slate-700">
          Своя ставка аренды, ₽/м²/мес (необязательно)
        </label>
        <input
          type="number"
          placeholder="напр. 2500"
          className={inputClass}
          value={rentOverride}
          onChange={(e) => onRentOverrideChange(e.target.value)}
        />
      </div>

      <button
        onClick={onAnalyze}
        disabled={!hasPoint || loading}
        className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
      >
        {loading ? "Анализируем..." : hasPoint ? "Анализировать локацию" : "Кликните на карту или найдите адрес"}
      </button>
    </div>
  );
}
