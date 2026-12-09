"use client";

import { Icon } from "@/components/Icon";
import { useCabinet, useLeadRows, useObjects } from "@/lib/cabinet";
import type { CssVars } from "@/lib/css";
import { useLeads } from "@/lib/leads";
import { T } from "@/lib/texts";
import { missingTips } from "@/lib/wizard-config";

const t = T.objects;

/** Показатели над таблицей: считаются по тем же данным, что и таблица, поэтому обновляются сразу. */
export function ObjectsKpis() {
  const { dashboard: d, objects: demo } = useCabinet();
  const objects = useObjects();
  const rows = useLeadRows();
  const pageLeads = useLeads().length;

  const count = objects.length;
  const avg = count ? Math.round(objects.reduce((a, o) => a + o.readiness, 0) / count) : 0;
  const gaps = objects.reduce((a, o) => a + (o.values ? missingTips(o.type, o.values, 99).length : 0), 0);
  const added = count - demo.length;
  const delta = /^[+-]?\d+$/.test(d.objectsDelta) ? `${Number(d.objectsDelta) + added >= 0 ? "+" : ""}${Number(d.objectsDelta) + added}` : d.objectsDelta;
  const leadsWeek = d.leadsWeek + pageLeads;
  const newLeads = rows.filter((r) => r.status === "new").length;

  return (
    <div className="grid g4">
      <div className="card kpi">
        <div className="l">{t.kpi.objects}</div>
        <b>{count}</b>
        <div className="d">
          <i>{delta}</i> {t.kpi.objectsDelta}
        </div>
      </div>
      <div className="card kpi">
        <div className="l">{t.kpi.leads}</div>
        <span className="dial" style={{ "--p": `${Math.min(100, leadsWeek * 5)}%` } as CssVars}>
          <Icon name="mail" size={18} />
        </span>
        <b>{leadsWeek}</b>
        <div className="d">
          <i>{d.leadsDelta}</i> {t.kpi.leadsDelta} · новых {newLeads}
        </div>
      </div>
      <div className="card kpi">
        <div className="l">{t.kpi.readiness}</div>
        <span className="dial" style={{ "--p": `${avg}%` } as CssVars}>
          <Icon name="target" size={18} />
        </span>
        <b>
          {avg} <small>{t.kpi.readinessOf}</small>
        </b>
        <div className="d">
          <i className="r">{gaps}</i> {t.kpi.gaps}
        </div>
      </div>
      <div className="card kpi">
        <div className="l">{t.kpi.views}</div>
        <b>{d.views}</b>
        <div className="d">
          <i>{d.viewsDelta}</i> {t.kpi.viewsDelta}
        </div>
      </div>
    </div>
  );
}
