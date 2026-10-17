"use client";

import { useState } from "react";
import { fetchCandidatePoints } from "@/lib/api";
import { generateGridPoints, searchAreaBoundary } from "@/lib/geo";
import type { AreaBoundary, LatLng } from "@/lib/types";
import { cardClass, fieldLabelClass, fieldLabelTextClass, inputClass } from "./ControlPanel";

// "Умный" подбор = проверить заметно больше кандидатов, чем показать в итоге, и
// оставить только лучшие по баллу — честной альтернативы (угадать без анализа) нет,
// данные о населении/конкурентах/аренде есть только после реального анализа точки.
// x4 — агрессивный скрининг по явному выбору пользователя (дольше ждать, точнее отбор).
const SCREENING_MULTIPLIER = 4;

interface Props {
  areaShape: AreaBoundary | null;
  onAreaShapeChange: (area: AreaBoundary | null) => void;
  drawMode: boolean;
  onDrawModeChange: (v: boolean) => void;
  drawingVertices: LatLng[];
  onResetDrawing: () => void;
  /** Жёсткий потолок на число РЕАЛЬНО АНАЛИЗИРУЕМЫХ точек (совпадает с лимитом
   * бэкенда ComparisonCreateRequest.points) — не на итоговое число лучших точек. */
  maxScreeningCandidates: number;
  onGenerate: (screeningPoints: LatLng[], topN: number) => void;
}

/** Виджет автоподбора точек: задать зону поиска (текстом или рисованием на карте),
 * указать сколько ЛУЧШИХ точек нужно — система анализирует в SCREENING_MULTIPLIER раз
 * больше кандидатов внутри зоны и оставляет топ по баллу (см. DiscoverPage/ComparisonResults,
 * где это ранжирование показывается). */
export function AreaPointGenerator({
  areaShape,
  onAreaShapeChange,
  drawMode,
  onDrawModeChange,
  drawingVertices,
  onResetDrawing,
  maxScreeningCandidates,
  onGenerate,
}: Props) {
  const maxTopN = Math.max(1, Math.floor(maxScreeningCandidates / SCREENING_MULTIPLIER));
  const [inputMode, setInputMode] = useState<"search" | "draw">("search");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [areaLabel, setAreaLabel] = useState<string | null>(null);
  const [isFallbackCircle, setIsFallbackCircle] = useState(false);
  const [topN, setTopN] = useState(Math.min(5, maxTopN));
  const [notice, setNotice] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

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

  async function handleGenerate() {
    if (!areaShape) return;
    const clampedTopN = Math.min(Math.max(Math.round(topN) || 1, 1), maxTopN);
    const screeningCount = Math.min(clampedTopN * SCREENING_MULTIPLIER, maxScreeningCandidates);

    setError(null);
    setGenerating(true);
    let generated: LatLng[] = [];
    let noticePrefix = "";
    try {
      // Снимаем точки с реальных зданий OSM в зоне (не со слепой сетки) — чтобы не
      // предлагать точки в парках/дворах/воде. Если зданий не нашли или зона слишком
      // большая для безопасного запроса к Overpass — честно откатываемся на сетку,
      // с явным объяснением почему (а не тихой подменой данных).
      const result = await fetchCandidatePoints(areaShape, screeningCount);
      if (result.source === "osm_buildings" && result.points.length > 0) {
        generated = result.points;
        noticePrefix = `Нашли ${result.building_count} реальных зданий в этой зоне и выбрали ${generated.length} из них для проверки. `;
      } else {
        generated = generateGridPoints(areaShape, screeningCount);
        noticePrefix = result.note ? `${result.note} ` : "";
      }
    } catch (e) {
      generated = generateGridPoints(areaShape, screeningCount);
      noticePrefix = `Не удалось получить реальные здания (${e instanceof Error ? e.message : String(e)}) — использована равномерная сетка. `;
    } finally {
      setGenerating(false);
    }

    if (generated.length === 0) {
      setError("Не удалось расставить точки в этой области — попробуйте увеличить область или уменьшить число точек");
      setNotice(null);
      return;
    }
    setNotice(
      `${noticePrefix}Проверим ${generated.length} точек в этой области и оставим ${Math.min(clampedTopN, generated.length)} лучших по баллу — это может занять заметно больше времени, чем одна точка.`
    );
    onGenerate(generated, clampedTopN);
  }

  return (
    <div className={`${cardClass} flex flex-col gap-3`}>
      <div>
        <h2 className="mb-1 text-[13px] font-semibold text-text-primary">Автоподбор точек по зоне</h2>
        <p className="text-[12px] leading-snug text-text-secondary">
          Задайте зону поиска — названием района/города или контуром на карте. Мы проверим
          внутри неё заметно больше точек, чем вы попросите показать, и оставим лучшие по баллу.
        </p>
      </div>

      <div className="flex gap-1.5 text-[12px]">
        <button
          type="button"
          onClick={() => switchMode("search")}
          className={`cursor-pointer rounded-lg border px-2.5 py-1 font-medium transition-colors ${
            inputMode === "search"
              ? "border-accent bg-accent text-white"
              : "border-border text-text-secondary hover:border-accent hover:text-accent"
          }`}
        >
          Поиск по названию
        </button>
        <button
          type="button"
          onClick={() => switchMode("draw")}
          className={`cursor-pointer rounded-lg border px-2.5 py-1 font-medium transition-colors ${
            inputMode === "draw"
              ? "border-accent bg-accent text-white"
              : "border-border text-text-secondary hover:border-accent hover:text-accent"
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
              className="shrink-0 cursor-pointer rounded-lg border border-border px-3 py-2 text-[13px] font-medium text-text-primary hover:border-accent hover:text-accent disabled:cursor-not-allowed disabled:text-text-secondary"
            >
              {loading ? "…" : "Найти"}
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="text-[12px] leading-snug text-text-secondary">
            Кликайте по карте, чтобы отметить вершины контура ({drawingVertices.length}
            {drawingVertices.length > 0 ? ` — последняя: ${drawingVertices.length}-я вершина` : ""}).
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleFinishDrawing}
              disabled={drawingVertices.length < 3}
              className="cursor-pointer rounded-lg border border-border px-3 py-1.5 text-[13px] font-medium text-text-primary hover:border-accent hover:text-accent disabled:cursor-not-allowed disabled:text-text-secondary"
            >
              Завершить контур
            </button>
            <button
              type="button"
              onClick={handleResetDrawing}
              className="cursor-pointer rounded-lg px-3 py-1.5 text-[13px] font-medium text-text-secondary hover:bg-surface-muted hover:text-text-primary"
            >
              Сбросить
            </button>
          </div>
        </div>
      )}

      {areaLabel && (
        <div className="rounded-lg border border-border bg-surface-muted px-3 py-2 text-[12px] text-text-secondary">
          Зона: {areaLabel}
          {isFallbackCircle && (
            <span className="mt-1 block text-warning">
              Точный контур не найден — используется круг ~1.5 км вокруг найденной точки.
            </span>
          )}
        </div>
      )}

      {error && <div className="text-[12px] text-danger">{error}</div>}
      {notice && <div className="text-[12px] text-warning">{notice}</div>}

      {areaShape && (
        <div className="flex items-end gap-2">
          <label className="text-[12px] text-text-secondary">
            Сколько лучших точек найти (макс. {maxTopN})
            <input
              type="number"
              min={1}
              max={maxTopN}
              className={`${inputClass} mt-1`}
              value={topN}
              onChange={(e) => setTopN(Number(e.target.value))}
            />
          </label>
          <button
            type="button"
            onClick={handleGenerate}
            disabled={generating}
            className="cursor-pointer rounded-lg bg-accent px-3 py-2 text-[13px] font-medium text-white hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-60"
          >
            {generating ? "Подбираем точки…" : "Найти точки"}
          </button>
        </div>
      )}
    </div>
  );
}
