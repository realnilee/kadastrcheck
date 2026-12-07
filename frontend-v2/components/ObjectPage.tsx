"use client";

import Link from "next/link";
import { ReportPending } from "@/components/ReportPending";
import { ReportView } from "@/components/ReportView";
import { useObjects } from "@/lib/cabinet";
import { useHydrated } from "@/lib/local-store";
import { T } from "@/lib/texts";
import type { Report } from "@/lib/types";

/** Страница объекта: полный отчёт, если он готов, иначе предварительная сводка; удалённого объекта нет. */
export function ObjectPage({ id, report }: { id: string; report: Report | null }) {
  const hydrated = useHydrated();
  const object = useObjects().find((o) => o.id === id);
  if (!hydrated) return <div className="card mut">{T.wizard.loading}</div>;
  if (!object) {
    return (
      <div className="card" style={{ maxWidth: 640 }}>
        <p className="mut">{T.report.notFound}</p>
        <Link className="btn" href="/objects">
          {T.report.toList}
        </Link>
      </div>
    );
  }
  if (report) return <ReportView object={object} report={report} />;
  return <ReportPending object={object} />;
}
