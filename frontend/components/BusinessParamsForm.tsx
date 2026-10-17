"use client";

import { Field, Section, cardClass, fieldLabelTextClass, inputClass } from "./ControlPanel";
import type { BusinessType } from "@/lib/types";

interface Props {
  businessTypes: BusinessType[];
  businessType: string;
  onBusinessTypeChange: (v: string) => void;
  customBusinessLabel: string;
  onCustomBusinessLabelChange: (v: string) => void;
  radiusM: number;
  onRadiusChange: (v: number) => void;
  radiusLabel?: string;
  rentableArea: string;
  onRentableAreaChange: (v: string) => void;
  hasRenovation: boolean;
  onHasRenovationChange: (v: boolean) => void;
  rentOverride: string;
  onRentOverrideChange: (v: string) => void;
}

/** Параметры анализа, общие для "Сравнения точек" и "Автоподбора по району" —
 * тип бизнеса, радиус, площадь/отделка/аренда. Профиль скоринга — отдельная карта
 * (components/ScoringProfileEditor.tsx), рендерится соседом, не внутри этой формы. */
export function BusinessParamsForm({
  businessTypes,
  businessType,
  onBusinessTypeChange,
  customBusinessLabel,
  onCustomBusinessLabelChange,
  radiusM,
  onRadiusChange,
  radiusLabel = "Радиус анализа",
  rentableArea,
  onRentableAreaChange,
  hasRenovation,
  onHasRenovationChange,
  rentOverride,
  onRentOverrideChange,
}: Props) {
  return (
    <div className={`${cardClass} flex flex-col gap-5`}>
      <h2 className="text-[13px] font-semibold text-text-primary">Параметры анализа</h2>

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
        <Field label="Свой вариант (необязательно)">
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
            <span className={fieldLabelTextClass}>{radiusLabel}</span>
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
            className={inputClass}
            value={rentOverride}
            onChange={(e) => onRentOverrideChange(e.target.value)}
          />
        </Field>
      </Section>
    </div>
  );
}
