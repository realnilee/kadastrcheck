import Link from "next/link";
import { T } from "@/lib/texts";

export default function PublicNotReady() {
  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <div className="card" style={{ maxWidth: 460 }}>
        <h1>{T.ux.publicNotReady.title}</h1>
        <p className="mut">{T.ux.publicNotReady.text}</p>
        <Link className="btn pri" href="/objects">
          {T.ux.publicNotReady.back}
        </Link>
      </div>
    </div>
  );
}
