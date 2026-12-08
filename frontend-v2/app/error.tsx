"use client";

import { T } from "@/lib/texts";

/** Показывается, если сервер данных не ответил или вернул ошибку. */
export default function ErrorPage({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <div className="card" style={{ maxWidth: 460 }} role="alert">
        <h1>{T.ux.error.title}</h1>
        <p className="mut">{error.message && error.message.length < 200 ? error.message : T.ux.error.text}</p>
        <button type="button" className="btn pri" onClick={reset}>
          {T.ux.error.retry}
        </button>
      </div>
    </div>
  );
}
