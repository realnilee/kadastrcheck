"use client";

import { useEffect, useState } from "react";

// Реальный прогресс с бэкенда недоступен (один HTTP-ответ в конце) — это имитация
// по типичному тайм-ингу этапов, просто чтобы пользователь видел, что происходит,
// а не смотрел на зависшую кнопку 30-90 секунд.
const STAGES: { atPercent: number; label: string; afterMs: number }[] = [
  { atPercent: 12, label: "Собираем данные о застройке и дорогах (OSM)", afterMs: 0 },
  { atPercent: 30, label: "Считаем население и офисную аудиторию", afterMs: 2500 },
  { atPercent: 48, label: "Ищем конкурентов и инфраструктуру", afterMs: 5000 },
  { atPercent: 65, label: "Проверяем кадастровые данные (ЕГРН)", afterMs: 9000 },
  { atPercent: 80, label: "Оцениваем аренду и расходы на запуск", afterMs: 16000 },
  { atPercent: 92, label: "Генерируем AI-резюме локации", afterMs: 20000 },
];
const MAX_WAIT_PERCENT = 95;

export function AnalysisProgress() {
  const [percent, setPercent] = useState(0);
  const [label, setLabel] = useState(STAGES[0].label);

  useEffect(() => {
    const timers = STAGES.map((stage) =>
      setTimeout(() => {
        setPercent(stage.atPercent);
        setLabel(stage.label);
      }, stage.afterMs)
    );
    // после всех стадий медленно ползём до потолка, чтобы не выглядело зависшим
    const creep = setInterval(() => {
      setPercent((p) => Math.min(MAX_WAIT_PERCENT, p + 1));
    }, 1500);
    return () => {
      timers.forEach(clearTimeout);
      clearInterval(creep);
    };
  }, []);

  return (
    <div className="border border-slate-200 p-3">
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <span className="text-[13px] text-slate-700">{label}</span>
        <span className="shrink-0 tabular-nums text-[12px] text-slate-400">{percent}%</span>
      </div>
      <div className="h-[3px] w-full overflow-hidden bg-slate-100">
        <div className="h-full bg-blue-600 transition-all duration-500 ease-out" style={{ width: `${percent}%` }} />
      </div>
      <p className="mt-2 text-[11px] leading-snug text-slate-400">
        Публичные источники (OSM/НСПД) иногда отвечают медленно — это нормально, подождите.
      </p>
    </div>
  );
}
