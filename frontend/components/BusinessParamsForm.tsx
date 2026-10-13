"use client";

import { Field, Section, fieldLabelTextClass, inputClass } from "./ControlPanel";
import { ScoringProfileEditor } from "./ScoringProfileEditor";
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
  profileId: number | null;
  onProfileIdChange: (id: number | null) => void;
}

/** Параметры анализа, общие для "Сравнения точек" и "Автоподбора по району" —
 * тип бизнеса, радиус, площадь/отделка/аренда, профиль скоринга. */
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
  profileId,
  onProfileIdChange,
}: Props) {
  return (
    <>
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
            <span className="text-[13px] font-semibold text-slate-900">{radiusM} м</span>
          </div>
          <input
            type="range"
            min={100}
            max={3000}
            step={50}
            value={radiusM}
            onChange={(e) => onRadiusChange(Number(e.target.value))}
            className="w-full accent-blue-600"
          />
        </div>
        <Field label="Площадь помещения, м² (необязательно)">
          <input
            type="number"
            className={inputClass}
            value={rentableArea}
            onChange={(e) => onRentableAreaChange(e.target.value)}
          />
        </Field>
        <label className="flex cursor-pointer items-center gap-2 text-[13px] text-slate-700">
          <input
            type="checkbox"
            checked={hasRenovation}
            onChange={(e) => onHasRenovationChange(e.target.checked)}
            className="h-4 w-4 cursor-pointer accent-blue-600"
          />
          Помещение уже с отделкой
        </label>
        <Field label="Своя ставка аренды, ₽/м²/мес (необязательно)">
          <input
            type="number"
            className={inputClass}
            value={rentOverride}
            onChange={(e) => onRentOverrideChange(e.target.value)}
          />
        </Field>
      </Section>

      <Section>
        <ScoringProfileEditor selectedProfileId={profileId} onSelectProfileId={onProfileIdChange} />
      </Section>
    </>
  );
}
