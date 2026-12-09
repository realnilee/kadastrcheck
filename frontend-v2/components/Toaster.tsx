"use client";

import { dismissToast, useToasts } from "@/lib/toast";

/** Всплывающие подтверждения («Объект сохранён», «Удалено» с кнопкой «Отменить»). */
export function Toaster() {
  const toasts = useToasts();
  return (
    <div className="toasts" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={t.tone === "info" ? "toast info" : "toast"}>
          <span>{t.text}</span>
          {t.action ? (
            <button
              type="button"
              onClick={() => {
                t.action?.run();
                dismissToast(t.id);
              }}
            >
              {t.action.label}
            </button>
          ) : null}
          <button type="button" className="x" aria-label="Закрыть" onClick={() => dismissToast(t.id)}>
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
