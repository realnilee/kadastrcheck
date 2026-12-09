import Link from "next/link";
import { ObjectActions } from "@/components/ObjectActions";
import { TopTools } from "@/components/TopTools";
import { Fragment } from "react";
import { IsoScene } from "@/components/IsoScene";
import { Meter } from "@/components/Meter";
import { ReportLiveStatus } from "@/components/ReportLiveStatus";
import { ReportTexts } from "@/components/ReportTexts";
import type { CssVars } from "@/lib/css";
import { statusChip, statusLabels, T, typeChip, typeLabels } from "@/lib/texts";
import type { PropertyObject, Report, ReportPitfall } from "@/lib/types";

const r = T.report;
const STEPS = [
  { key: "data", icon: "✓", state: "done" },
  { key: "report", icon: "◬", state: "on" },
  { key: "publish", icon: "⌂", state: "" },
  { key: "leads", icon: "✉", state: "" },
] as const;

/** Цвет шкалы в разбивке балла: чем меньше доля, тем «краснее». */
function fillFor(percent: number): "f" | "w" | "b" {
  if (percent >= 75) return "f";
  if (percent >= 55) return "w";
  return "b";
}

function pitfallSource(p: ReportPitfall): string | null {
  const parts: string[] = [];
  if (p.how) parts.push(`${r.howToFix}: ${p.how}`);
  if (p.source) parts.push(`${r.source}: ${p.source}`);
  if (p.legalChecked !== undefined) parts.push(`${r.legalChecked}: ${p.legalChecked ? r.yes : r.no}`);
  return parts.length ? parts.join(" · ") : null;
}

export function ReportView({ object, report }: { object: PropertyObject; report: Report }) {
  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">
            <Link href="/objects">{r.crumbList}</Link> / {object.title}
          </div>
        </div>
        <TopTools />
      </div>

      <div className="path">
        {STEPS.map((s, i) => (
          <Fragment key={s.key}>
            {i > 0 ? <s>{"///"}</s> : null}
            <div className={`st ${s.state}`}>
              <div className="ic">{s.icon}</div>
              {r.steps[s.key]}
            </div>
          </Fragment>
        ))}
      </div>

      <ReportLiveStatus report={report} />

      <div className="card">
        <div className="head">
          <div className="ring" style={{ "--p": `${object.readiness}%` } as CssVars}>
            <span>
              <div>
                {object.readiness}
                <small>{r.scoreOf}</small>
              </div>
            </span>
          </div>
          <div>
            <div className="row" style={{ gap: 8, marginBottom: 6 }}>
              <span className={typeChip[object.type]}>{typeLabels[object.type]}</span>
              <span className={statusChip[object.status]}>{statusLabels[object.status]}</span>
            </div>
            <h1>{object.title}</h1>
            <p className="mut">{report.summary}</p>
          </div>
          <ObjectActions id={object.id} />
        </div>
      </div>

      <div className="lay">
        <div className="grid">
          <div className="card">
            <h2>{r.advantages}</h2>
            {report.advantages.length === 0 ? <p className="mut small">{T.live.noAdvantages}</p> : null}
            {report.advantages.map((a) => (
              <div className="issue" key={a.title}>
                <div className="dot ok">✓</div>
                <div>
                  <b>{a.title}</b>
                  <p className="mut small">{a.text}</p>
                  {a.source ? (
                    <div className="src">
                      {r.source}: {a.source}
                    </div>
                  ) : null}
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <h2>{r.pitfalls}</h2>
            {report.pitfalls.map((p) => {
              const src = pitfallSource(p);
              return (
                <div className="issue" key={p.title}>
                  <div className={`dot ${p.severity}`}>!</div>
                  <div>
                    <div className="row" style={{ gap: 8 }}>
                      <b>{p.title}</b>
                      <span className={`chip ${p.severity}`}>{p.badge}</span>
                    </div>
                    <p className="mut small">{p.text}</p>
                    {src ? <div className="src">{src}</div> : null}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="card">
            <h2>{r.improve}</h2>
            {report.improvements.map((i) => (
              <div className="issue" key={i.title}>
                <div className="dot acc">+{i.points}</div>
                <div>
                  <b>{i.title}</b>
                  <p className="mut small">{i.text}</p>
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <h2>{r.texts}</h2>
            <ReportTexts texts={report.texts} objectId={object.id} aiStatus={report.aiStatus} />
          </div>
        </div>

        <aside className="grid stick">
          <div className="card">
            <h3>{r.breakdown}</h3>
            {report.scoreBreakdown.map((c) => {
              const percent = Math.round((100 * c.got) / c.max);
              return (
                <div className="crit" key={c.label}>
                  <div className="row spread">
                    <span>{c.label}</span>
                    <b>
                      {c.got}/{c.max}
                    </b>
                  </div>
                  <Meter value={percent} size="sm" fill={fillFor(percent)} />
                </div>
              );
            })}
          </div>
          <div className="card deep">
            <div className="hd">
              {r.location}
              <span className="v">{report.location.walkability}</span>
            </div>
            <div className="isow">
              <IsoScene unit={13} ox={150} oy={62} n={5} viewBox="0 0 300 230" />
              <div className="fl" style={{ width: 150 }}>
                <b>{report.location.floatTitle}</b>
                <small>{report.location.floatSub}</small>
              </div>
            </div>
            <div style={{ marginTop: 12 }}>
              {report.location.pills.map((p) => (
                <span className="pill" key={p}>
                  {p}
                </span>
              ))}
            </div>
          </div>
          <div className="card" style={{ background: "var(--warn-soft)", borderColor: "transparent" }}>
            <p className="small" style={{ margin: 0 }}>
              {report.disclaimer ? (
                <>
                  <b>{report.disclaimer.split(". ")[0]}.</b> {report.disclaimer.split(". ").slice(1).join(". ")}
                </>
              ) : (
                <>
                  <b>{r.disclaimerBold}</b> {r.disclaimer}
                </>
              )}
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
