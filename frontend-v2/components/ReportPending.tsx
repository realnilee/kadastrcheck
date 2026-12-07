import Link from "next/link";
import { T } from "@/lib/texts";

const r = T.report;

/** Заглушка вместо отчёта: для объектов из мастера и демо-объектов без готового отчёта. */
export function ReportPending({ title, text }: { title: string; text: string }) {
  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">
            <Link href="/objects">{r.crumbList}</Link>
          </div>
          <h1>{title}</h1>
        </div>
      </div>
      <div className="card" style={{ maxWidth: 640 }}>
        <p className="mut">{text}</p>
        <div className="row" style={{ marginTop: 12 }}>
          <Link className="btn pri" href="/objects/office-tverskaya">
            {r.example}
          </Link>
          <Link className="btn" href="/objects">
            {r.toList}
          </Link>
        </div>
      </div>
    </>
  );
}
