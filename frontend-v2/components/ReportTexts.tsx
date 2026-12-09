"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { apiLive, apiRegenerateTexts } from "@/lib/api-client";
import { T } from "@/lib/texts";
import { toast } from "@/lib/toast";
import type { Report, ReportText } from "@/lib/types";

const r = T.report;

/** Вкладки с готовыми текстами и копирование. С бэкендом можно попросить ИИ написать другой вариант. */
export function ReportTexts({ texts, objectId, aiStatus }: { texts: ReportText[]; objectId?: string; aiStatus?: Report["aiStatus"] }) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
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
        {apiLive && objectId ? (
          <button
            type="button"
            className="btn sm"
            disabled={asking || aiStatus === "pending"}
            onClick={() => {
              setAsking(true);
              apiRegenerateTexts(objectId)
                .then(() => {
                  toast(T.live.regenerating);
                  router.refresh();
                })
                .catch((x) => toast(x instanceof Error ? x.message : T.ux.register.failed, { tone: "info" }))
                .finally(() => setAsking(false));
            }}
          >
            {aiStatus === "pending" ? T.live.regenerating : r.another}
          </button>
        ) : (
          <button type="button" className="btn sm" disabled title={r.anotherHint} style={{ opacity: 0.5, cursor: "not-allowed" }}>
            {r.another}
          </button>
        )}
      </div>
      <p className="src">{r.textsNote}</p>
    </>
  );
}
