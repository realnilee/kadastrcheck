"use client";

import { useState } from "react";
import { Meter } from "@/components/Meter";
import { Select } from "@/components/Select";
import { TelegramCard } from "@/components/TelegramCard";
import type { CssVars } from "@/lib/css";
import { apiLive, apiSetLeadStatus } from "@/lib/api-client";
import { useLeadRows, useObjects } from "@/lib/cabinet";
import { useChatLog } from "@/lib/chatlog";
import { setLeadStatus } from "@/lib/lead-status";
import { toast } from "@/lib/toast";
import { T } from "@/lib/texts";
import type { ChatQuestion, LeadStatus } from "@/lib/types";

const t = T.leads;
type Filter = "all" | LeadStatus;

const STATUSES: LeadStatus[] = ["new", "work", "closed"];

export function LeadsScreen({
  titles: demoTitles,
  questions,
  weekDelta,
}: {
  /** Короткие названия объектов по id */
  titles: Record<string, string>;
  questions: ChatQuestion[];
  weekDelta: string;
}) {
  const [filter, setFilter] = useState<Filter>("all");

  const rows = useLeadRows();
  // Названия берём и у объектов, добавленных в браузере
  const titles = { ...demoTitles, ...Object.fromEntries(useObjects().map((o) => [o.id, o.shortTitle])) };
  // Вопросы из чата: вопросы покупателей из этого браузера добавляются к демо-списку
  const asked = useChatLog();
  const allQuestions: ChatQuestion[] = [...questions];
  for (const a of asked) {
    const hit = allQuestions.find((q) => q.text.toLowerCase() === a.text.toLowerCase());
    if (hit) allQuestions[allQuestions.indexOf(hit)] = { ...hit, count: hit.count + 1 };
    else allQuestions.push({ text: a.text, count: 1 });
  }
  allQuestions.sort((x, y) => y.count - x.count);

  const count = (s: LeadStatus) => rows.filter((r) => r.status === s).length;
  const total = rows.length;
  const pct = (n: number) => (total ? Math.round((100 * n) / total) : 0);
  const shown = filter === "all" ? rows : rows.filter((r) => r.status === filter);
  const maxQ = Math.max(...allQuestions.map((q) => q.count), 1);

  const first = rows.find((r) => r.status === "new") ?? rows[0];
  const preview = {
    object: first ? (titles[first.objectId] ?? "") : "",
    who: first ? `${first.name}, ${first.role.toLowerCase()}` : "",
    contact: first?.contact ?? "",
    when: first?.whenLabel ?? "",
  };

  return (
    <>
      <div className="grid g4">
        <div className="card kpi">
          <div className="l">{t.kpi.total}</div>
          <b>{total}</b>
          <div className="d">
            <i>{weekDelta}</i> {t.kpi.totalDelta}
          </div>
        </div>
        <div className="card kpi">
          <div className="l">{t.kpi.new}</div>
          <span className="dial" style={{ "--p": `${pct(count("new"))}%`, "--c": "#ff6b7a" } as CssVars}>
            {count("new")}
          </span>
          <b>{count("new")}</b>
          <div className="d">{t.kpi.newHint}</div>
        </div>
        <div className="card kpi">
          <div className="l">{t.kpi.work}</div>
          <span className="dial" style={{ "--p": `${pct(count("work"))}%` } as CssVars}>
            {count("work")}
          </span>
          <b>{count("work")}</b>
          <div className="d">{t.kpi.workHint}</div>
        </div>
        <div className="card kpi">
          <div className="l">{t.kpi.closed}</div>
          <span className="dial" style={{ "--p": `${pct(count("closed"))}%`, "--c": "#4be08a" } as CssVars}>
            {count("closed")}
          </span>
          <b>{count("closed")}</b>
        </div>
      </div>

      <div className="lay">
        <div>
          <div className="row" style={{ marginBottom: 12, gap: 8 }} role="group">
            {(["all", "new", "work", "closed"] as const).map((f) => (
              <button
                key={f}
                type="button"
                className={filter === f ? "chip acc" : "chip"}
                aria-pressed={filter === f}
                onClick={() => setFilter(f)}
              >
                {t.filters[f]} · {f === "all" ? total : count(f)}
              </button>
            ))}
          </div>

          <div className="card" style={{ padding: 8 }}>
            <table className="t">
              <thead>
                <tr>
                  <th>{t.table.who}</th>
                  <th>{t.table.object}</th>
                  <th>{t.table.role}</th>
                  <th>{t.table.when}</th>
                  <th>{t.table.status}</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <b>{r.name}</b>
                      <div className="mut small">{r.contact}</div>
                    </td>
                    <td>{titles[r.objectId] ?? r.objectId}</td>
                    <td>
                      <span className={r.role === "Инвестор" ? "chip info" : "chip"}>{r.role}</span>
                    </td>
                    <td className="mut">{r.whenLabel}</td>
                    <td>
                      <Select
                        id={`st-${r.id}`}
                        compact
                        label={`${T.ux.leads.changeFor} ${r.name}`}
                        value={t.status[r.status]}
                        options={STATUSES.map((x) => t.status[x])}
                        placeholder=""
                        onChange={(label) => {
                          const next = STATUSES.find((x) => t.status[x] === label);
                          if (next && next !== r.status) {
                            setLeadStatus(r.id, next);
                            if (apiLive) apiSetLeadStatus(r.id, next).catch((x) => toast(x instanceof Error ? x.message : T.ux.register.failed, { tone: "info" }));
                            toast(T.ux.toast.leadStatus);
                          }
                        }}
                      />
                    </td>
                  </tr>
                ))}
                {shown.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="mut">
                      {t.table.empty}
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>

          <div className="card" style={{ marginTop: 12 }}>
            <h2>{t.questions.title}</h2>
            <p className="mut small">{t.questions.hint}</p>
            {allQuestions.length === 0 ? <p className="mut">{t.questions.empty}</p> : null}
            {allQuestions.slice(0, 8).map((q) => (
              <div className="q" key={q.text}>
                <span>«{q.text}»</span>
                <Meter value={Math.round((100 * q.count) / maxQ)} cells={10} size="sm" fill="f" />
                <b>{q.count}</b>
              </div>
            ))}
          </div>
        </div>

        <aside className="grid" id="telegram">
          <TelegramCard preview={preview} />
        </aside>
      </div>
    </>
  );
}
