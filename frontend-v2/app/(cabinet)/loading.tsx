import { T } from "@/lib/texts";

/** Заготовка, пока сервер данных отвечает (в живом режиме запросы идут к бэкенду). */
export default function Loading() {
  return (
    <div aria-busy="true" aria-live="polite">
      <span className="sr-only">{T.wizard.loading}</span>
      <div className="skel" style={{ width: 220, height: 28, marginBottom: 10 }} />
      <div className="skel" style={{ width: 360, height: 16, marginBottom: 20 }} />
      <div className="grid g4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="card skel" style={{ height: 96 }} />
        ))}
      </div>
      <div className="card skel" style={{ height: 220, marginTop: 12 }} />
    </div>
  );
}
