"use client";

import { useState } from "react";
import { T } from "@/lib/texts";
import type { ReportText } from "@/lib/types";

const r = T.report;

/** Вкладки с готовыми текстами и копирование. Генерация другого варианта появится вместе с ИИ. */
export function ReportTexts({ texts }: { texts: ReportText[] }) {
  const [active, setActive] = useState(texts[0]?.key);
  const [copied, setCopied] = useState(false);
  const current = texts.find((t) => t.key === active) ?? texts[0];
  if (!current) return null;

  async function copy() {
    try {
      await navigator.clipboard.writeText(current.body);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <>
      <div className="tabs" role="tablist">
        {texts.map((t) => (
          <button
            key={t.key}
            type="button"
            role="tab"
            className="tab"
            aria-selected={t.key === current.key}
            onClick={() => setActive(t.key)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div className="txt" role="tabpanel">
        {current.body}
      </div>
      <div className="row" style={{ marginTop: 10 }}>
        <button type="button" className="btn sm" onClick={copy}>
          {copied ? r.copied : r.copy}
        </button>
        <button type="button" className="btn sm" disabled title={r.anotherHint} style={{ opacity: 0.5, cursor: "not-allowed" }}>
          {r.another}
        </button>
      </div>
      <p className="src">{r.textsNote}</p>
    </>
  );
}
