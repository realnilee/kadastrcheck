"use client";

import { useState } from "react";
import { generateGridPoints, searchAreaBoundary } from "@/lib/geo";
import type { AreaBoundary, LatLng } from "@/lib/types";
import { fieldLabelClass, fieldLabelTextClass, inputClass } from "./ControlPanel";

interface Props {
  areaShape: AreaBoundary | null;
  onAreaShapeChange: (area: AreaBoundary | null) => void;
  drawMode: boolean;
  onDrawModeChange: (v: boolean) => void;
  drawingVertices: LatLng[];
  onResetDrawing: () => void;
  maxPoints: number;
  onGenerate: (points: LatLng[]) => void;
}

/** Виджет автоподбора точек: задать зону поиска (текстом или рисованием на карте)
 * и сгенерировать внутри неё равномерную сетку кандидатных точек, которая затем
 * попадает в обычный список точек сравнения — дальше с ними работают как с
 * вручную поставленными (редактируют, убирают, добавляют ещё). */
export function AreaPointGenerator({
  areaShape,
  onAreaShapeChange,
  drawMode,
  onDrawModeChange,
  drawingVertices,
  onResetDrawing,
  maxPoints,
  onGenerate,
}: Props) {
  const [inputMode, setInputMode] = useState<"search" | "draw">("search");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [areaLabel, setAreaLabel] = useState<string | null>(null);
  const [isFallbackCircle, setIsFallbackCircle] = useState(false);
  const [pointCount, setPointCount] = useState(Math.min(10, maxPoints));
  const [notice, setNotice] = useState<string | null>(null);

  function switchMode(mode: "search" | "draw") {
    setInputMode(mode);
    setError(null);
    onDrawModeChange(mode === "draw");
    if (mode === "draw") {
      onAreaShapeChange(null);
      setAreaLabel(null);
      onResetDrawing();
    }
  }

  async function handleSearch() {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const result = await searchAreaBoundary(query.trim());
      onAreaShapeChange(result.area);
      setAreaLabel(result.label);
      setIsFallbackCircle(result.isFallbackCircle);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setLoading(false);
    }
  }

  function handleFinishDrawing() {
    if (drawingVertices.length < 3) {
      setError("Нужно минимум 3 точки, чтобы замкнуть контур — продолжайте кликать на карту");
      return;
    }
    onAreaShapeChange({ type: "polygon", rings: [drawingVertices] });
    setAreaLabel("нарисованная область");
    setIsFallbackCircle(false);
    setError(null);
    onDrawModeChange(false);
  }

  function handleResetDrawing() {
    onResetDrawing();
    onAreaShapeChange(null);
    setAreaLabel(null);
    setError(null);
  }

  function handleGenerate() {
    if (!areaShape) return;
    const clamped = Math.min(Math.max(Math.round(pointCount) || 1, 1), maxPoints);
    const generated = generateGridPoints(areaShape, clamped);
    if (generated.length === 0) {
      setError("Не удалось расставить точки в этой области — попробуйте увеличить область или уменьшить число точек");
      setNotice(null);
      return;
    }
    setError(null);
    setNotice(
      generated.length < clamped
        ? `Получилось ${generated.length} точек вместо ${clamped} — при таком шаге сетки в область больше не поместилось. Увеличьте запрошенное число или область.`
        : null
    );
    onGenerate(generated);
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <span className={fieldLabelTextClass}>Автоподбор точек по зоне</span>
        <p className="mt-1 text-[12px] leading-snug text-slate-500">
          Задайте зону поиска — названием района/города или контуром на карте — и
          система расставит в ней точки-кандидаты вместо ручных кликов.
        </p>
      </div>

      <div className="flex gap-1.5 text-[12px]">
        <button
          type="button"
          onClick={() => switchMode("search")}
          className={`cursor-pointer border px-2.5 py-1 font-medium transition-colors ${
            inputMode === "search"
              ? "border-slate-900 bg-slate-900 text-white"
              : "border-slate-300 text-slate-600 hover:border-slate-900"
          }`}
        >
          Поиск по названию
        </button>
        <button
          type="button"
          onClick={() => switchMode("draw")}
          className={`cursor-pointer border px-2.5 py-1 font-medium transition-colors ${
            inputMode === "draw"
              ? "border-slate-900 bg-slate-900 text-white"
              : "border-slate-300 text-slate-600 hover:border-slate-900"
          }`}
        >
          Нарисовать контур
        </button>
      </div>

      {inputMode === "search" ? (
        <div>
          <label className={fieldLabelClass}>Район или город</label>
          <div className="flex gap-2">
            <input
              type="text"
              placeholder="напр. Хамовники, Москва"
              className={inputClass}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            />
            <button
              type="button"
              onClick={handleSearch}
              disabled={loading || !query.trim()}
              className="shrink-0 cursor-pointer border border-slate-300 px-3 py-2 text-[13px] font-medium text-slate-700 hover:border-slate-900 hover:text-slate-900 disabled:cursor-not-allowed disabled:text-slate-300"
            >
              {loading ? "…" : "Найти"}
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="text-[12px] leading-snug text-slate-500">
            Кликайте по карте, чтобы отметить вершины контура ({drawingVertices.length}
            {drawingVertices.length > 0 ? ` — последняя: ${drawingVertices.length}-я вершина` : ""}).
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleFinishDrawing}
              disabled={drawingVertices.length < 3}
              className="cursor-pointer border border-slate-300 px-3 py-1.5 text-[13px] font-medium text-slate-700 hover:border-slate-900 hover:text-slate-900 disabled:cursor-not-allowed disabled:text-slate-300"
            >
              Завершить контур
            </button>
            <button
              type="button"
              onClick={handleResetDrawing}
              className="cursor-pointer px-3 py-1.5 text-[13px] font-medium text-slate-500 hover:text-slate-900"
            >
              Сбросить
            </button>
          </div>
        </div>
      )}

      {areaLabel && (
        <div className="border border-slate-200 bg-slate-50 px-3 py-2 text-[12px] text-slate-600">
          Зона: {areaLabel}
          {isFallbackCircle && (
            <span className="mt-1 block text-amber-700">
              Точный контур не найден — используется круг ~1.5 км вокруг найденной точки.
            </span>
          )}
        </div>
      )}

      {error && <div className="text-[12px] text-rose-700">{error}</div>}
      {notice && <div className="text-[12px] text-amber-700">{notice}</div>}

      {areaShape && (
        <div className="flex items-end gap-2">
          <label className="text-[12px] text-slate-600">
            Количество точек (макс. {maxPoints})
            <input
              type="number"
              min={1}
              max={maxPoints}
              className={`${inputClass} mt-1`}
              value={pointCount}
              onChange={(e) => setPointCount(Number(e.target.value))}
            />
          </label>
          <button
            type="button"
            onClick={handleGenerate}
            className="cursor-pointer bg-slate-900 px-3 py-2 text-[13px] font-medium text-white hover:bg-slate-700"
          >
            Сгенерировать точки
          </button>
        </div>
      )}
    </div>
  );
}
