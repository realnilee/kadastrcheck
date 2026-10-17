"use client";

import { useEffect, useState } from "react";
import {
  createScoringProfile,
  deleteScoringProfile,
  fetchScoringProfiles,
  updateScoringProfile,
} from "@/lib/api";
import type { ScoringProfile, ScoringProfileWeights } from "@/lib/types";
import { cardClass, fieldLabelClass, fieldLabelTextClass, inputClass } from "./ControlPanel";

interface Props {
  selectedProfileId: number | null;
  onSelectProfileId: (id: number | null) => void;
}

const NEW_PROFILE_VALUE = "__new__";

// Веса по-прежнему просто относительные числа для бэкенда (см. scoring.py —
// нормализуются делением на сумму), но пользователю показываем их не как "вес 25",
// а как уровень важности 1-5 с понятной подписью — иначе неясно, должны ли они
// сходиться к 100 (не должны, и это как раз путало).
const EMPTY_WEIGHTS: ScoringProfileWeights = {
  footfall: 3,
  competition: 3,
  accessibility: 3,
  affordability: 3,
};

const IMPORTANCE_LEVELS = ["Неважно", "Слегка важно", "Важно", "Очень важно", "Критично важно"];

type ConstraintsForm = {
  max_rent_per_m2: string;
  max_competitors_count: string;
  min_population_estimate: string;
  max_estimated_startup_cost: string;
  max_nearest_transit_distance_m: string;
};

const EMPTY_CONSTRAINTS: ConstraintsForm = {
  max_rent_per_m2: "",
  max_competitors_count: "",
  min_population_estimate: "",
  max_estimated_startup_cost: "",
  max_nearest_transit_distance_m: "",
};

const WEIGHT_FIELDS = [
  ["footfall", "Клиентский поток", "#2563eb"],
  ["competition", "Низкая конкуренция", "#16a34a"],
  ["accessibility", "Транспортная доступность", "#9333ea"],
  ["affordability", "Низкая цена аренды", "#ea580c"],
] as const;

const CONSTRAINT_FIELDS: [keyof ConstraintsForm, string, string][] = [
  ["max_rent_per_m2", "Максимальная аренда", "₽/м²/мес"],
  ["max_competitors_count", "Максимум конкурентов в радиусе", "шт."],
  ["min_population_estimate", "Минимальное население в радиусе", "чел."],
  ["max_estimated_startup_cost", "Максимальные расходы на запуск", "₽"],
  ["max_nearest_transit_distance_m", "Максимальное расстояние до транспорта", "м"],
];

function toNumberOrNull(v: string): number | null {
  return v.trim() ? Number(v) : null;
}

function constraintsToForm(c: ScoringProfile["constraints"]): ConstraintsForm {
  return {
    max_rent_per_m2: c.max_rent_per_m2?.toString() ?? "",
    max_competitors_count: c.max_competitors_count?.toString() ?? "",
    min_population_estimate: c.min_population_estimate?.toString() ?? "",
    max_estimated_startup_cost: c.max_estimated_startup_cost?.toString() ?? "",
    max_nearest_transit_distance_m: c.max_nearest_transit_distance_m?.toString() ?? "",
  };
}

export function ScoringProfileEditor({ selectedProfileId, onSelectProfileId }: Props) {
  const [profiles, setProfiles] = useState<ScoringProfile[]>([]);
  // "" = без профиля, "__new__" = создаём новый, иначе строковый id существующего профиля.
  const [selectValue, setSelectValue] = useState<string>("");
  const [name, setName] = useState("");
  const [weights, setWeights] = useState<ScoringProfileWeights>(EMPTY_WEIGHTS);
  const [constraints, setConstraints] = useState<ConstraintsForm>(EMPTY_CONSTRAINTS);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    fetchScoringProfiles()
      .then(setProfiles)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  function handleWeightChange(key: keyof ScoringProfileWeights, value: number) {
    setWeights((w) => ({ ...w, [key]: value }));
    setSaved(false);
  }

  function handleSelect(value: string) {
    setSelectValue(value);
    setSaved(false);
    setError(null);
    if (value === "") {
      onSelectProfileId(null);
      return;
    }
    if (value === NEW_PROFILE_VALUE) {
      setName("");
      setWeights(EMPTY_WEIGHTS);
      setConstraints(EMPTY_CONSTRAINTS);
      onSelectProfileId(null);
      return;
    }
    const profile = profiles.find((p) => p.id === Number(value));
    if (profile) {
      setName(profile.name);
      setWeights(profile.weights);
      setConstraints(constraintsToForm(profile.constraints));
      onSelectProfileId(profile.id);
    }
  }

  function buildPayload() {
    return {
      name: name.trim(),
      weights,
      constraints: {
        max_rent_per_m2: toNumberOrNull(constraints.max_rent_per_m2),
        max_competitors_count: toNumberOrNull(constraints.max_competitors_count),
        min_population_estimate: toNumberOrNull(constraints.min_population_estimate),
        max_estimated_startup_cost: toNumberOrNull(constraints.max_estimated_startup_cost),
        max_nearest_transit_distance_m: toNumberOrNull(constraints.max_nearest_transit_distance_m),
      },
    };
  }

  async function handleSaveChanges() {
    if (!name.trim()) {
      setError("Введите название профиля");
      return;
    }
    const editingId = selectValue !== "" && selectValue !== NEW_PROFILE_VALUE ? Number(selectValue) : null;
    try {
      const result = editingId
        ? await updateScoringProfile(editingId, buildPayload())
        : await createScoringProfile(buildPayload());
      setProfiles((prev) =>
        editingId ? prev.map((p) => (p.id === result.id ? result : p)) : [result, ...prev]
      );
      setSelectValue(String(result.id));
      onSelectProfileId(result.id);
      setError(null);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleSaveAsNew() {
    if (!name.trim()) {
      setError("Введите название профиля");
      return;
    }
    try {
      const result = await createScoringProfile(buildPayload());
      setProfiles((prev) => [result, ...prev]);
      setSelectValue(String(result.id));
      onSelectProfileId(result.id);
      setError(null);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function handleDelete() {
    const editingId = selectValue !== "" && selectValue !== NEW_PROFILE_VALUE ? Number(selectValue) : null;
    if (!editingId) return;
    try {
      await deleteScoringProfile(editingId);
      setProfiles((prev) => prev.filter((p) => p.id !== editingId));
      setSelectValue("");
      onSelectProfileId(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  const isEditingExisting = selectValue !== "" && selectValue !== NEW_PROFILE_VALUE;
  const showForm = selectValue !== "";

  return (
    <div className={`${cardClass} flex flex-col gap-3`}>
      <div>
        <h2 className="mb-1 text-[13px] font-semibold text-text-primary">Профиль скоринга</h2>
        <p className="text-[12px] leading-snug text-text-secondary">
          Укажите, что для вас важнее — по этому считается итоговый балл точки. Ограничения —
          жёсткие условия: точка, которая им не соответствует (например, аренда дороже лимита),
          всё равно попадёт в сравнение, но будет явно помечена.
        </p>
      </div>

      <select
        className={`${inputClass} cursor-pointer`}
        value={selectValue}
        onChange={(e) => handleSelect(e.target.value)}
      >
        <option value="">Без профиля (равные веса, без ограничений)</option>
        {profiles.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
        <option value={NEW_PROFILE_VALUE}>+ Новый профиль…</option>
      </select>

      {showForm && (
        <div className="flex flex-col gap-3 rounded-lg border border-border bg-surface-muted p-3">
          {error && <div className="text-[12px] text-danger">{error}</div>}
          {saved && !error && <div className="text-[12px] text-success">Профиль сохранён</div>}

          <div>
            <label className={fieldLabelClass}>Название</label>
            <input
              type="text"
              className={inputClass}
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                setSaved(false);
              }}
              placeholder="напр. Для кофейни у метро"
            />
          </div>

          <div>
            <span className={fieldLabelTextClass}>Что важнее при оценке точки</span>
            <p className="mt-1 text-[12px] leading-snug text-slate-400">
              Отметьте важность каждого фактора — мы сами переведём это в итоговый балл.
            </p>
            <div className="mt-2 flex flex-col gap-3">
              {WEIGHT_FIELDS.map(([key, label]) => (
                <div key={key}>
                  <div className="mb-1 flex items-baseline justify-between">
                    <span className="text-[12px] text-text-secondary">{label}</span>
                    <span className="text-[12px] font-medium text-text-primary">
                      {IMPORTANCE_LEVELS[weights[key] - 1]}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={1}
                    max={5}
                    step={1}
                    value={weights[key]}
                    onChange={(e) => handleWeightChange(key, Number(e.target.value))}
                    className="w-full accent-accent"
                  />
                </div>
              ))}
            </div>

            <div className="mt-3">
              <p className="mb-1.5 text-[11px] text-text-secondary">Как это распределится в итоговом балле:</p>
              <div className="flex h-2 w-full overflow-hidden rounded-full bg-surface-muted">
                {WEIGHT_FIELDS.map(([key, , color]) => {
                  const total = WEIGHT_FIELDS.reduce((sum, [k]) => sum + weights[k], 0) || 1;
                  return (
                    <div
                      key={key}
                      style={{ width: `${(weights[key] / total) * 100}%`, backgroundColor: color }}
                    />
                  );
                })}
              </div>
              <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[11px] text-text-secondary">
                {WEIGHT_FIELDS.map(([key, label, color]) => {
                  const total = WEIGHT_FIELDS.reduce((sum, [k]) => sum + weights[k], 0) || 1;
                  return (
                    <span key={key} className="inline-flex items-center gap-1">
                      <span className="inline-block h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: color }} />
                      {label}: {Math.round((weights[key] / total) * 100)}%
                    </span>
                  );
                })}
              </div>
            </div>
          </div>

          <div>
            <span className={fieldLabelTextClass}>Жёсткие ограничения</span>
            <p className="mt-1 text-[12px] leading-snug text-text-secondary">
              Необязательно — оставьте поле пустым, если ограничение не нужно.
            </p>
            <div className="mt-1.5 flex flex-col gap-2">
              {CONSTRAINT_FIELDS.map(([key, label, unit]) => (
                <label key={key} className="text-[12px] text-text-secondary">
                  {label}, {unit}
                  <input
                    type="number"
                    min={0}
                    step="any"
                    className={`${inputClass} mt-1`}
                    value={constraints[key]}
                    onChange={(e) => {
                      setConstraints((c) => ({ ...c, [key]: e.target.value }));
                      setSaved(false);
                    }}
                  />
                </label>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={handleSaveChanges}
              className="cursor-pointer rounded-lg bg-accent px-3 py-1.5 text-[13px] font-medium text-white hover:bg-accent-hover"
            >
              {isEditingExisting ? "Сохранить изменения" : "Создать профиль"}
            </button>
            {isEditingExisting && (
              <>
                <button
                  type="button"
                  onClick={handleSaveAsNew}
                  className="cursor-pointer rounded-lg border border-border px-3 py-1.5 text-[13px] font-medium text-text-primary hover:border-accent hover:text-accent"
                >
                  Сохранить как новый
                </button>
                <button
                  type="button"
                  onClick={handleDelete}
                  className="cursor-pointer rounded-lg px-3 py-1.5 text-[13px] font-medium text-danger hover:bg-danger-bg"
                >
                  Удалить
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
