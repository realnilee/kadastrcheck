"use client";

import Link from "next/link";
import { ReportPending } from "@/components/ReportPending";
import { toPropertyObject, useHydrated, useStoredObjects } from "@/lib/storage";
import { T } from "@/lib/texts";

const r = T.report;

/** Страница объекта, добавленного в мастере: он лежит в браузере, поэтому ищем его на клиенте. */
export function StoredReport({ id }: { id: string }) {
  const hydrated = useHydrated();
  const stored = useStoredObjects();
  if (!hydrated) return <div className="card mut">{T.wizard.loading}</div>;

  const obj = stored.find((o) => o.id === id);
  if (!obj) {
    return (
      <div className="card" style={{ maxWidth: 640 }}>
        <p className="mut">{r.notFound}</p>
        <Link className="btn" href="/objects">
          {r.toList}
        </Link>
      </div>
    );
  }
  return <ReportPending title={toPropertyObject(obj).title} text={r.pendingText} />;
}
