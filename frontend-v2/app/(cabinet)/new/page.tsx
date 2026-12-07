import Link from "next/link";
import { Wizard } from "@/components/Wizard";
import { T } from "@/lib/texts";

const w = T.wizard;

export default async function NewObjectPage({ searchParams }: { searchParams: Promise<{ draft?: string }> }) {
  const { draft } = await searchParams;
  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">
            <Link href="/objects">{w.crumbList}</Link> / {w.crumbHere}
          </div>
          <h1>{w.title}</h1>
          <p className="mut">{w.hint}</p>
        </div>
        <div className="tools">
          <div className="ib">🔔</div>
        </div>
      </div>
      <Wizard draftId={draft} />
    </>
  );
}
