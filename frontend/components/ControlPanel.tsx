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

export const fieldLabelTextClass = "text-[11px] font-medium uppercase tracking-wide text-text-secondary";
export const fieldLabelClass = `mb-1.5 block ${fieldLabelTextClass}`;
export const inputClass =
  "w-full rounded-lg border border-border bg-background px-3 py-2 text-[13px] text-text-primary outline-none transition-colors placeholder:text-text-secondary focus:border-accent";
export const cardClass = "rounded-xl border border-border bg-surface p-5 shadow-sm";

export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div>
      <label className={fieldLabelClass}>{label}</label>
      {children}
      {hint && <p className="mt-1.5 text-[12px] leading-snug text-text-secondary">{hint}</p>}
    </div>
  );
}

export function Section({ children }: { children: React.ReactNode }) {
  return <div className="flex flex-col gap-4">{children}</div>;
}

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
    <div className={`${cardClass} flex flex-col gap-5`}>
      <h2 className="text-[13px] font-semibold text-text-primary">Параметры анализа</h2>

      <AddressSearch onSelect={onAddressSelect} />

      <Section>
        <Field label="Тип бизнеса">
          <select
            className={`${inputClass} cursor-pointer`}
            value={businessType}
            onChange={(e) => onBusinessTypeChange(e.target.value)}
          >
            {businessTypes.map((bt) => (
              <option key={bt.key} value={bt.key}>
                {bt.label}
              </option>
            ))}
          </select>
        </Field>

        <Field
          label="Свой вариант (необязательно)"
          hint="Если заполнено — переопределяет выбор выше. Теги для поиска конкурентов подбирает Ollama, точность ниже, чем у готовых типов."
        >
          <input
            type="text"
            placeholder="напр. зоомагазин, веганская кофейня"
            className={inputClass}
            value={customBusinessLabel}
            onChange={(e) => onCustomBusinessLabelChange(e.target.value)}
          />
        </Field>
      </Section>

      <Section>
        <div>
          <div className="mb-1.5 flex items-baseline justify-between">
            <span className={fieldLabelTextClass}>Радиус анализа</span>
            <span className="text-[13px] font-semibold text-text-primary">{radiusM} м</span>
          </div>
          <input
            type="range"
            min={100}
            max={3000}
            step={50}
            value={radiusM}
            onChange={(e) => onRadiusChange(Number(e.target.value))}
            className="w-full accent-accent"
          />
        </div>

        <Field label="Площадь помещения, м² (необязательно)">
          <input
            type="number"
            min={0}
            step="any"
            placeholder="по умолчанию — типичная для типа бизнеса"
            className={inputClass}
            value={rentableArea}
            onChange={(e) => onRentableAreaChange(e.target.value)}
          />
        </Field>

        <label className="flex cursor-pointer items-center gap-2 text-[13px] text-text-primary">
          <input
            type="checkbox"
            checked={hasRenovation}
            onChange={(e) => onHasRenovationChange(e.target.checked)}
            className="h-4 w-4 cursor-pointer accent-accent"
          />
          Помещение уже с отделкой
        </label>

        <Field label="Своя ставка аренды, ₽/м²/мес (необязательно)">
          <input
            type="number"
            min={0}
            step="any"
            placeholder="напр. 2500"
            className={inputClass}
            value={rentOverride}
            onChange={(e) => onRentOverrideChange(e.target.value)}
          />
        </Field>
      </Section>

      <button
        onClick={onAnalyze}
        disabled={!hasPoint || loading}
        className="cursor-pointer rounded-lg bg-accent px-4 py-2.5 text-[13px] font-medium text-white transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:bg-surface-muted disabled:text-text-secondary"
      >
        {loading ? "Анализируем…" : hasPoint ? "Анализировать локацию" : "Кликните на карту или найдите адрес"}
      </button>
    </div>
  );
}
