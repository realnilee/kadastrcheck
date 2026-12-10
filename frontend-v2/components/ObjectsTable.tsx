"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icon } from "@/components/Icon";
import { Meter } from "@/components/Meter";
import { useObjects } from "@/lib/cabinet";
import { apiDeleteObject, apiLive, apiRestoreObject } from "@/lib/api-client";
import { removeObject, restoreObject } from "@/lib/storage";
import { readinessLabels, statusChip, statusLabels, T, typeChip, typeLabels } from "@/lib/texts";
import { toast } from "@/lib/toast";
import { readinessLevel } from "@/lib/types";
import { draftPath, editPath, objectPath } from "@/lib/paths";

const t = T.objects.table;
const u = T.ux.objects;

/** Удаление без подтверждающего окна: сообщение с кнопкой «Отменить» безопаснее и быстрее. */
export function deleteWithUndo(id: string, refresh?: () => void): void {
  if (!apiLive) {
    removeObject(id);
    toast(T.ux.toast.deleted, { action: { label: T.ux.toast.undo, run: () => restoreObject(id) } });
    return;
  }
  // С бэкендом удаление мягкое: «Отменить» возвращает объект через /restore
  const fail = (x: unknown) => toast(x instanceof Error ? x.message : T.ux.register.failed, { tone: "info" });
  apiDeleteObject(id)
    .then(() => {
      refresh?.();
      toast(T.ux.toast.deleted, {
        action: { label: T.ux.toast.undo, run: () => void apiRestoreObject(id).then(() => refresh?.(), fail) },
      });
    })
    .catch(fail);
}

/** Таблица объектов: добавленные в мастере, затем демо; с учётом правок и удалений. */
export function ObjectsTable() {
  const rows = useObjects();
  const router = useRouter();

  if (rows.length === 0) {
    return (
      <div style={{ padding: 24 }}>
        <p className="mut">{u.empty}</p>
        <Link className="btn pri" href="/new">
          {u.addFirst}
        </Link>
      </div>
    );
  }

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
              <div className="row" style={{ flexWrap: "nowrap", gap: 6 }}>
                {o.status === "draft" ? (
                  <Link className="btn sm" href={draftPath(o.id)}>
                    {t.resume}
                  </Link>
                ) : (
                  <Link className="btn sm" href={objectPath(o.id)}>
                    {t.report}
                  </Link>
                )}
                {o.status !== "draft" ? (
                  <Link className="ib sm" href={editPath(o.id)} aria-label={`${u.editAria}: ${o.shortTitle}`} title={u.edit}>
                    <Icon name="edit" />
                  </Link>
                ) : null}
                <button type="button" className="ib sm" aria-label={`${u.removeAria}: ${o.shortTitle}`} title={u.remove} onClick={() => deleteWithUndo(o.id, router.refresh)}>
                  <Icon name="trash" />
                </button>
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
