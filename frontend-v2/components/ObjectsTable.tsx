"use client";

import Link from "next/link";
import { Meter } from "@/components/Meter";
import { toPropertyObject, useStoredObjects } from "@/lib/storage";
import { readinessLabels, statusChip, statusLabels, T, typeChip, typeLabels } from "@/lib/texts";
import { readinessLevel, type PropertyObject } from "@/lib/types";

const t = T.objects.table;

/** Таблица объектов: сначала добавленные в мастере (localStorage), затем демо-объекты. */
export function ObjectsTable({ demo }: { demo: PropertyObject[] }) {
  const mine = useStoredObjects().map((o) => toPropertyObject(o));
  const rows = [...mine, ...demo];

  return (
    <table className="t">
      <thead>
        <tr>
          <th />
          <th>{t.object}</th>
          <th>{t.type}</th>
          <th style={{ width: "22%" }}>{t.readiness}</th>
          <th>{t.status}</th>
          <th>{t.leads}</th>
          <th />
        </tr>
      </thead>
      <tbody>
        {rows.map((o) => (
          <tr key={o.id}>
            <td style={{ width: 76 }}>
              <div className="ph" style={{ width: 64, height: 48 }}>
                {t.photo}
              </div>
            </td>
            <td>
              <b>{o.title}</b>
              <div className="mut small">
                {o.place} · {o.priceLabel}
              </div>
            </td>
            <td>
              <span className={typeChip[o.type]}>{typeLabels[o.type]}</span>
            </td>
            <td>
              <Meter value={o.readiness} size="sm" />
              <span className="small mut">
                {o.readiness} · {readinessLabels[readinessLevel(o.readiness)]}
              </span>
            </td>
            <td>
              <span className={statusChip[o.status]}>{statusLabels[o.status]}</span>
            </td>
            <td>
              <b>{o.leads ?? "—"}</b>
            </td>
            <td>
              {o.status === "draft" ? (
                <Link className="btn sm" href={o.id.startsWith("obj-") ? `/new?draft=${o.id}` : "/new"}>
                  {t.resume}
                </Link>
              ) : (
                <Link className="btn sm" href={`/objects/${o.id}`}>
                  {t.report}
                </Link>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
