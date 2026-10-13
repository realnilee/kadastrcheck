"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { fetchComparisonStatus } from "@/lib/api";
import type { CandidatePoint, ComparisonPointStatus, ComparisonStatus, MapPointDto } from "@/lib/types";
import { ComparisonMapView } from "./ComparisonMapView";
import { markdownComponents, ResultsPanel } from "./ResultsPanel";

const fmt = new Intl.NumberFormat("ru-RU");

const POINT_STATUS_LABEL: Record<ComparisonPointStatus["status"], string> = {
  queued: "в очереди",
  running: "анализируем…",
  done: "готово",
  error: "ошибка",
};

const POINT_STATUS_COLOR: Record<ComparisonPointStatus["status"], string> = {
  queued: "bg-slate-300",
  running: "bg-blue-500",
  done: "bg-emerald-600",
  error: "bg-rose-600",
};

function escapeCsvCell(value: string): string {
  return /[";\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;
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

interface Props {
  comparisonId: number;
}

export function ComparisonResults({ comparisonId }: Props) {
  const [status, setStatus] = useState<ComparisonStatus | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;

    async function poll() {
      try {
        const s = await fetchComparisonStatus(comparisonId);
        if (cancelled) return;
        setStatus(s);
        if (s.status !== "done") {
          timer = setTimeout(poll, 3000);
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    }
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [comparisonId]);

  if (error) {
    return <div className="border border-rose-200 bg-rose-50 px-3 py-2.5 text-[13px] text-rose-700">{error}</div>;
  }
  if (!status) {
    return <div className="text-[13px] text-slate-500">Загрузка…</div>;
  }

  // Точки с готовым баллом — наверх, по убыванию; остальные — в исходном порядке следом.
  const sorted = [...status.points].sort((a, b) => {
    if (a.overall_score !== null && b.overall_score !== null) return b.overall_score - a.overall_score;
    if (a.overall_score !== null) return -1;
    if (b.overall_score !== null) return 1;
    return 0;
  });

  const expanded = status.points.find((p) => p.id === expandedId);
  const doneCount = status.points.filter((p) => p.status === "done" || p.status === "error").length;

  const mapPoints: CandidatePoint[] = status.points.map((p) => ({
    id: String(p.id),
    lat: p.lat,
    lng: p.lng,
    label: p.label,
  }));
  const resultPoints: MapPointDto[] = status.points.flatMap((p) => p.result?.points ?? []);

  return (
    <div className="flex flex-col gap-4">
      <div className="h-[420px]">
        <ComparisonMapView points={mapPoints} radiusM={status.radius_m} resultPoints={resultPoints} readOnly />
      </div>

      {status.status !== "done" && (
        <div className="border border-slate-200 px-3 py-2 text-[13px] text-slate-600">
          Обрабатываем точки последовательно: {doneCount} из {status.points.length} готово…
        </div>
      )}

      {status.summary && (
        <div className="border border-slate-200 p-4">
          <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Сводная рекомендация по всем точкам
          </h3>
          <ReactMarkdown components={markdownComponents}>{status.summary}</ReactMarkdown>
        </div>
      )}

      <div className="flex items-center justify-between gap-3">
        <p className="text-[12px] text-slate-500">
          Нажмите на строку, чтобы увидеть подробный разбор точки — те же метрики и AI-резюме,
          что и для одиночного анализа.
        </p>
        <button
          type="button"
          onClick={() => downloadComparisonCsv(status)}
          className="shrink-0 cursor-pointer border border-slate-300 px-3 py-1.5 text-[12px] font-medium text-slate-700 hover:border-slate-900 hover:text-slate-900"
        >
          Скачать в Excel (CSV)
        </button>
      </div>

      <div className="overflow-x-auto border border-slate-200">
        <table className="w-full text-[13px]">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 text-left text-[11px] font-medium uppercase tracking-wide text-slate-500">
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
            {sorted.map((p) => {
              const m = p.result?.metrics;
              const hasViolations = p.violations.length > 0;
              const isExpanded = expandedId === p.id;
              return (
                <tr
                  key={p.id}
                  onClick={() => p.result && setExpandedId(isExpanded ? null : p.id)}
                  className={`border-b border-slate-100 last:border-b-0 ${
                    p.result ? "cursor-pointer hover:bg-slate-50" : ""
                  } ${isExpanded ? "bg-slate-50" : ""}`}
                >
                  <td className="px-3 py-2 font-medium text-slate-900">{p.label}</td>
                  <td className="px-3 py-2">
                    <span className="inline-flex items-center gap-1.5 text-slate-600">
                      <span className={`h-1.5 w-1.5 rounded-full ${POINT_STATUS_COLOR[p.status]}`} />
                      {POINT_STATUS_LABEL[p.status]}
                    </span>
                  </td>
                  <td className="px-3 py-2 tabular-nums text-slate-700">
                    {m ? fmt.format(m.population_estimate) : "—"}
                  </td>
                  <td className="px-3 py-2 tabular-nums text-slate-700">{m ? m.competitors_count : "—"}</td>
                  <td className="px-3 py-2 tabular-nums text-slate-700">
                    {m ? `${fmt.format(m.rent_per_m2_month)} ₽/м²` : "—"}
                  </td>
                  <td className="px-3 py-2 tabular-nums font-semibold text-slate-900">
                    {p.overall_score !== null ? p.overall_score.toFixed(1) : "—"}
                  </td>
                  <td className="px-3 py-2">
                    {p.status === "error" ? (
                      <span className="text-rose-600">{p.error_message}</span>
                    ) : hasViolations ? (
                      <span className="text-amber-700">{p.violations.join("; ")}</span>
                    ) : p.result ? (
                      <span className="text-emerald-700">в пределах</span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-2 py-2 text-slate-400">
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
        <div className="border border-slate-200 p-4">
          <h3 className="mb-3 text-[11px] font-medium uppercase tracking-wide text-slate-500">
            Подробности: {expanded.label}
          </h3>
          <ResultsPanel data={expanded.result} />
        </div>
      )}
    </div>
  );
}
