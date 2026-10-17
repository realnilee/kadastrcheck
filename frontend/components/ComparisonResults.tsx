"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Download, Trophy } from "lucide-react";
import { cancelComparison, fetchComparisonStatus } from "@/lib/api";
import type { CandidatePoint, ComparisonPointStatus, ComparisonStatus, MapPointDto } from "@/lib/types";
import { cardClass } from "./ControlPanel";
import { ComparisonMapView } from "./ComparisonMapView";
import { markdownComponents, ResultsPanel } from "./ResultsPanel";

const TERMINAL_STATUSES = new Set<ComparisonStatus["status"]>(["done", "error", "cancelled"]);

const fmt = new Intl.NumberFormat("ru-RU");

const POINT_STATUS_LABEL: Record<ComparisonPointStatus["status"], string> = {
  queued: "в очереди",
  running: "анализируем…",
  done: "готово",
  error: "ошибка",
};

const POINT_STATUS_COLOR: Record<ComparisonPointStatus["status"], string> = {
  queued: "bg-text-secondary",
  running: "bg-accent",
  done: "bg-success",
  error: "bg-danger",
};

function escapeCsvCell(value: string): string {
  // Ведущий =, +, -, @ Excel/Google Sheets трактуют как начало формулы (CSV/DDE-
  // инъекция) — метки точек свободно редактируются пользователем и идут прямо в этот
  // экспорт, так что нейтрализуем ведущим апострофом ДО обычного экранирования кавычек.
  const neutralized = /^[=+\-@]/.test(value) ? `'${value}` : value;
  return /[";\n]/.test(neutralized) ? `"${neutralized.replace(/"/g, '""')}"` : neutralized;
}

function downloadComparisonCsv(status: ComparisonStatus) {
  const headers = [
    "Точка",
    "Статус",
    "Население",
    "Офисная аудитория",
    "Конкуренты",
    "Остановки транспорта",
    "Аренда, ₽/м²/мес",
    "Площадь, м²",
    "Расходы на запуск, ₽",
    "Балл",
    "Нарушения/ошибка",
  ];
  const rows = status.points.map((p) => {
    const m = p.result?.metrics;
    return [
      p.label,
      POINT_STATUS_LABEL[p.status],
      m ? String(m.population_estimate) : "",
      m ? String(m.office_audience_estimate) : "",
      m ? String(m.competitors_count) : "",
      m ? String(m.transit_stops_count) : "",
      m ? String(m.rent_per_m2_month) : "",
      m ? String(m.typical_area_m2) : "",
      m ? String(m.estimated_startup_cost) : "",
      p.overall_score !== null ? p.overall_score.toFixed(1) : "",
      p.violations.join("; ") || p.error_message || "",
    ];
  });
  // Разделитель ";" и BOM в начале — иначе Excel с русской локалью (где "," это
  // десятичный разделитель) открывает CSV одной колонкой и/или ломает кириллицу.
  const csvContent = "﻿" + [headers, ...rows].map((row) => row.map(escapeCsvCell).join(";")).join("\r\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `сравнение-${status.id}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

function ProgressBar({ percent, active }: { percent: number; active: boolean }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
      <div
        className={`h-full rounded-full bg-accent transition-all duration-700 ease-out ${active ? "animate-pulse" : ""}`}
        style={{ width: `${Math.max(percent, 3)}%` }}
      />
    </div>
  );
}

function RowStatusBadge({ status, isFinalist }: { status: ComparisonPointStatus["status"]; isFinalist: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-text-secondary">
      {status === "running" ? (
        <span className="h-2.5 w-2.5 shrink-0 animate-spin rounded-full border-[1.5px] border-border border-t-accent" />
      ) : (
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${POINT_STATUS_COLOR[status]}`} />
      )}
      {POINT_STATUS_LABEL[status]}
      {isFinalist && status === "running" && <span className="text-[10px] text-warning">(дорабатываем)</span>}
    </span>
  );
}

interface Props {
  comparisonId: number;
}

export function ComparisonResults({ comparisonId }: Props) {
  const [status, setStatus] = useState<ComparisonStatus | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    let stale = false;
    let timer: ReturnType<typeof setTimeout>;

    async function poll() {
      try {
        const s = await fetchComparisonStatus(comparisonId);
        if (stale) return;
        setStatus(s);
        if (!TERMINAL_STATUSES.has(s.status)) {
          timer = setTimeout(poll, 3000);
        }
      } catch (e) {
        if (!stale) setError(e instanceof Error ? e.message : String(e));
      }
    }
    poll();
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [comparisonId]);

  async function handleCancel() {
    setCancelling(true);
    try {
      const s = await cancelComparison(comparisonId);
      setStatus(s);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCancelling(false);
    }
  }

  if (error) {
    return <div className="rounded-xl border border-danger/30 bg-danger-bg p-3 text-[13px] text-danger">{error}</div>;
  }
  if (!status) {
    return (
      <div className="flex items-center gap-2 text-[13px] text-text-secondary">
        <span className="h-3.5 w-3.5 animate-spin rounded-full border-[1.5px] border-border border-t-text-secondary" />
        Загрузка…
      </div>
    );
  }

  // Финалисты двухэтапного отбора — всегда наверх; внутри каждой группы — по баллу,
  // где он есть. Для обычного сравнения (без screening_top_n) is_finalist всегда
  // false у всех точек, так что деление на группы не влияет на порядок.
  const sorted = [...status.points].sort((a, b) => {
    if (a.is_finalist !== b.is_finalist) return a.is_finalist ? -1 : 1;
    if (a.overall_score !== null && b.overall_score !== null) return b.overall_score - a.overall_score;
    if (a.overall_score !== null) return -1;
    if (b.overall_score !== null) return 1;
    return 0;
  });

  const expanded = status.points.find((p) => p.id === expandedId);
  const finalistCount = status.points.filter((p) => p.is_finalist).length;

  const total = status.points.length;
  const screeningDone = status.points.filter((p) => p.status === "done" || p.status === "error").length;
  const screeningPercent = total > 0 ? Math.round((screeningDone / total) * 100) : 0;
  const finalists = status.points.filter((p) => p.is_finalist);
  const finalistsDone = finalists.filter((p) => p.status === "done" || p.status === "error").length;
  const detailPercent = finalists.length > 0 ? Math.round((finalistsDone / finalists.length) * 100) : 0;

  // Пока идёт анализ — показываем на карте всех кандидатов, чтобы был виден прогресс.
  // Как только всё готово И это был автоподбор (screening_top_n задан, то есть
  // "финалист" вообще имеет смысл — в обычном ручном сравнении is_finalist всегда
  // false у всех, там сужать нечего) — оставляем на карте только точки с 🏆, иначе
  // после автоподбора по 20-40 точкам карта превращается в кашу из меток и конкурентов.
  const showOnlyFinalistsOnMap = status.status === "done" && status.screening_top_n !== null;
  const mapSourcePoints = showOnlyFinalistsOnMap ? status.points.filter((p) => p.is_finalist) : status.points;

  const mapPoints: CandidatePoint[] = mapSourcePoints.map((p) => ({
    id: String(p.id),
    lat: p.lat,
    lng: p.lng,
    label: p.label,
  }));
  const resultPoints: MapPointDto[] = mapSourcePoints.flatMap((p) => p.result?.points ?? []);

  return (
    <div className="flex flex-col gap-4">
      <div className="h-[420px]">
        <ComparisonMapView points={mapPoints} radiusM={status.radius_m} resultPoints={resultPoints} readOnly />
      </div>

      {(status.status === "error" || status.status === "cancelled") && (
        <div className="rounded-xl border border-danger/30 bg-danger-bg p-3 text-[13px] text-danger">
          {status.status === "cancelled"
            ? "Сравнение отменено."
            : `Сравнение прервалось из-за ошибки${status.error_message ? `: ${status.error_message}` : ""}.`}
          {" "}Уже готовые точки ниже остаются доступны.
        </div>
      )}

      {!TERMINAL_STATUSES.has(status.status) &&
        (status.status === "detailing" ? (
          <div className={cardClass}>
            <div className="mb-1.5 flex items-baseline justify-between text-[13px]">
              <span className="text-text-primary">Этап 2 из 2 — подробный анализ лучших точек</span>
              <span className="shrink-0 tabular-nums text-text-secondary">
                {finalistsDone}/{finalists.length}
              </span>
            </div>
            <ProgressBar percent={detailPercent} active />
            <div className="mt-2 flex items-center justify-between gap-3">
              <p className="text-[11px] leading-snug text-text-secondary">
                Быстрая проверка завершена, теперь считаем кадастр и AI-резюме только для лучших
                точек — это медленнее, но только для них.
              </p>
              <button
                type="button"
                onClick={handleCancel}
                disabled={cancelling}
                className="shrink-0 cursor-pointer text-[11px] font-medium text-text-secondary hover:text-danger disabled:cursor-not-allowed"
              >
                {cancelling ? "Отменяем…" : "Отменить"}
              </button>
            </div>
          </div>
        ) : (
          <div className={cardClass}>
            <div className="mb-1.5 flex items-baseline justify-between text-[13px]">
              <span className="text-text-primary">
                {status.screening_top_n ? "Этап 1 из 2 — быстрая проверка точек" : "Анализируем точки"}
              </span>
              <span className="shrink-0 tabular-nums text-text-secondary">
                {screeningDone}/{total}
              </span>
            </div>
            <ProgressBar percent={screeningPercent} active />
            <div className="mt-2 flex items-center justify-between gap-3">
              <p className="text-[11px] leading-snug text-text-secondary">
                Точки обрабатываются по очереди — не закрывайте страницу, прогресс обновится сам.
              </p>
              <button
                type="button"
                onClick={handleCancel}
                disabled={cancelling}
                className="shrink-0 cursor-pointer text-[11px] font-medium text-text-secondary hover:text-danger disabled:cursor-not-allowed"
              >
                {cancelling ? "Отменяем…" : "Отменить"}
              </button>
            </div>
          </div>
        ))}

      {status.summary && (
        <div className="rounded-xl border border-accent/30 bg-accent-soft p-4 shadow-sm">
          <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-accent">
            Сводная рекомендация по всем точкам
          </h3>
          <ReactMarkdown components={markdownComponents}>{status.summary}</ReactMarkdown>
        </div>
      )}

      <div className="flex items-center justify-between gap-3">
        <p className="text-[12px] text-text-secondary">
          Нажмите на строку, чтобы увидеть подробный разбор точки — те же метрики и AI-резюме,
          что и для одиночного анализа.
          {finalistCount > 0 && (
            <>
              {" "}
              Точки с 🏆 — топ-{finalistCount} по баллу среди всех проверенных, остальные показаны
              для прозрачности.
            </>
          )}
        </p>
        <button
          type="button"
          onClick={() => downloadComparisonCsv(status)}
          className="flex shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-border px-3 py-1.5 text-[12px] font-medium text-text-primary hover:border-accent hover:text-accent"
        >
          <Download size={14} />
          Скачать в Excel (CSV)
        </button>
      </div>

      <div className="overflow-x-auto rounded-xl border border-border bg-surface shadow-sm">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="border-b border-border bg-surface-muted text-left text-[11px] font-medium uppercase tracking-wide text-text-secondary">
              <th className="px-3 py-2">Точка</th>
              <th className="px-3 py-2">Статус</th>
              <th className="px-3 py-2">Население</th>
              <th className="px-3 py-2">Конкуренты</th>
              <th className="px-3 py-2">Аренда</th>
              <th className="px-3 py-2">Балл</th>
              <th className="px-3 py-2">Ограничения</th>
              <th className="w-6 px-2 py-2" />
            </tr>
          </thead>
          <tbody>
            {sorted.map((p, i) => {
              const m = p.result?.metrics;
              const hasViolations = p.violations.length > 0;
              const isExpanded = expandedId === p.id;
              const showDivider = finalistCount > 0 && i === finalistCount && finalistCount < sorted.length;
              return (
                <tr
                  key={p.id}
                  onClick={() => p.result && setExpandedId(isExpanded ? null : p.id)}
                  className={`border-b border-border last:border-b-0 ${
                    showDivider ? "border-t-2 border-t-text-secondary/30" : ""
                  } ${p.result ? "cursor-pointer hover:bg-surface-muted" : ""} ${isExpanded ? "bg-surface-muted" : ""}`}
                >
                  <td className="px-3 py-2 font-medium text-text-primary">
                    <span className="inline-flex items-center gap-1.5">
                      {p.is_finalist && <Trophy size={13} className="shrink-0 text-warning" />}
                      {p.label}
                    </span>
                  </td>
                  <td className="px-3 py-2">
                    <RowStatusBadge status={p.status} isFinalist={p.is_finalist} />
                  </td>
                  <td className="px-3 py-2 tabular-nums text-text-secondary">
                    {m ? fmt.format(m.population_estimate) : "—"}
                  </td>
                  <td className="px-3 py-2 tabular-nums text-text-secondary">{m ? m.competitors_count : "—"}</td>
                  <td className="px-3 py-2 tabular-nums text-text-secondary">
                    {m ? `${fmt.format(m.rent_per_m2_month)} ₽/м²` : "—"}
                  </td>
                  <td className="px-3 py-2 tabular-nums font-semibold text-text-primary">
                    {p.overall_score !== null ? p.overall_score.toFixed(1) : "—"}
                  </td>
                  <td className="px-3 py-2">
                    {p.status === "error" ? (
                      <span className="text-danger">{p.error_message}</span>
                    ) : hasViolations ? (
                      <span className="text-warning">{p.violations.join("; ")}</span>
                    ) : p.result ? (
                      <span className="text-success">в пределах</span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-2 py-2 text-text-secondary">
                    {p.result && (
                      <span className={`inline-block transition-transform ${isExpanded ? "rotate-90" : ""}`}>
                        ›
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {expanded?.result && (
        <div className={cardClass}>
          <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-text-secondary">
            Подробности: {expanded.label}
          </h3>
          <ResultsPanel data={expanded.result} />
        </div>
      )}
    </div>
  );
}
