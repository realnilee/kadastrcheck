"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { apiLive } from "@/lib/api-client";
import { T } from "@/lib/texts";
import type { Report } from "@/lib/types";

const POLL_MS = 4000;
const MAX_POLLS = 60; // ~4 минуты: дальше фоновая задача точно не «в процессе», а зависла или упала

/**
 * С бэкендом отчёт приходит сразу, а медленные части (окружение по карте, тексты ИИ) дописываются
 * в фоне. Пока они в работе, показываем пометку и перезапрашиваем данные страницы.
 */
export function ReportLiveStatus({ report }: { report: Report }) {
  const router = useRouter();
  const pending = report.aiStatus === "pending" || report.locationStatus === "pending";

  useEffect(() => {
    if (!apiLive || !pending) return;
    let n = 0;
    const timer = window.setInterval(() => {
      n += 1;
      if (n > MAX_POLLS) window.clearInterval(timer);
      else router.refresh();
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [pending, router]);

  if (!apiLive) return null;
  const notes = [
    report.locationStatus === "pending" ? T.live.locationPending : null,
    report.aiStatus === "pending" ? T.live.aiPending : null,
    report.aiStatus === "failed" ? T.live.aiFailed : null,
  ].filter(Boolean);
  if (!notes.length) return null;
  return (
    <div className="card" role="status" style={{ marginBottom: 12, background: "var(--warn-soft)", borderColor: "transparent" }}>
      {notes.map((n) => (
        <p key={n} className="small" style={{ margin: 0 }}>
          {n}
        </p>
      ))}
    </div>
  );
}
