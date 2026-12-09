import Link from "next/link";
import { T } from "@/lib/texts";

export default function NotFound() {
  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <div className="card" style={{ maxWidth: 420 }}>
        <h1>{T.notFound.title}</h1>
        <p className="mut">{T.notFound.text}</p>
        <Link className="btn pri" href="/objects">
          {T.notFound.back}
        </Link>
      </div>
    </div>
  );
}
