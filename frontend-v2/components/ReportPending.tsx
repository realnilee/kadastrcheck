"use client";

import Link from "next/link";
import { Meter } from "@/components/Meter";
import { ObjectActions } from "@/components/ObjectActions";
import { TopTools } from "@/components/TopTools";
import { readinessLabels, statusChip, statusLabels, T, typeChip, typeLabels } from "@/lib/texts";
import { readinessLevel, type PropertyObject } from "@/lib/types";
import { fieldsFor, missingTips, STEPS } from "@/lib/wizard-config";
import { editPath } from "@/lib/paths";

const r = T.report;
const p = T.ux.preview;

/**
 * Предварительная сводка вместо отчёта: показывает только то, что известно по введённым данным
 * (балл готовности, что заполнить, сами данные). Выводов и рисков здесь не выдумываем.
 */
export function ReportPending({ object }: { object: PropertyObject }) {
  const values = object.values ?? {};
  const tips = missingTips(object.type, values, 20);
  const rows = (["basic", "legal", "docs"] as const).flatMap((step) =>
    fieldsFor(object.type, step).map((f) => {
      const v = values[f.key];
      const text = typeof v === "boolean" ? (v ? p.yes : p.no) : typeof v === "string" && v.trim() ? v : null;
      return { key: f.key, label: f.label, text };
    }),
  );
  const level = readinessLevel(object.readiness);
  void STEPS;

  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">
            <Link href="/objects">{r.crumbList}</Link> / {object.shortTitle}
          </div>
          <div className="row" style={{ gap: 8, marginBottom: 6 }}>
            <span className={typeChip[object.type]}>{typeLabels[object.type]}</span>
            <span className={statusChip[object.status]}>{statusLabels[object.status]}</span>
          </div>
          <h1>{object.title}</h1>
          <p className="mut">{p.text}</p>
        </div>
        <div style={{ display: "grid", gap: 12, justifyItems: "end" }}>
          <TopTools />
          <div style={{ minWidth: 220 }}>
            <ObjectActions id={object.id} />
          </div>
        </div>
      </div>

      <div className="lay">
        <div className="grid">
          <div className="card">
            <h2>{p.todo}</h2>
            {tips.length === 0 ? <p className="mut">{p.todoNone}</p> : null}
            {tips.map((t) => (
              <div className="issue" key={t.label}>
                <div className="dot warn">+{t.points}</div>
                <div>
                  <b>{t.text}</b>
                  <p className="mut small">{t.label}</p>
                </div>
              </div>
            ))}
            {tips.length ? (
              <Link className="btn pri" href={editPath(object.id)} style={{ marginTop: 8 }}>
                {p.edit}
              </Link>
            ) : null}
          </div>
          <div className="card">
            <h2>{p.filled}</h2>
            <dl className="sum">
              {rows.map((x) => (
                <div key={x.key}>
                  <dt>{x.label}</dt>
                  <dd>{x.text ?? "—"}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
        <aside className="card stick">
          <b>{p.readiness}</b>
          <div style={{ margin: "10px 0" }}>
            <Meter value={object.readiness} />
          </div>
          <p className="mut small">
            {object.readiness} {r.scoreOf} · {readinessLabels[level]}
          </p>
          <div className="row" style={{ marginTop: 12 }}>
            <Link className="btn sm" href="/objects/office-tverskaya">
              {p.sample}
            </Link>
            <Link className="btn sm" href="/objects">
              {p.list}
            </Link>
          </div>
        </aside>
      </div>
    </>
  );
}
