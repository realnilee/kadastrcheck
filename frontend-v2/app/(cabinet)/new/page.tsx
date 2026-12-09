import type { Metadata } from "next";
import Link from "next/link";
import { TopTools } from "@/components/TopTools";
import { Wizard } from "@/components/Wizard";
import { getObject } from "@/lib/api";
import type { StoredObject } from "@/lib/storage";
import { T } from "@/lib/texts";

const w = T.wizard;

export async function generateMetadata({ searchParams }: { searchParams: Promise<{ edit?: string }> }): Promise<Metadata> {
  const { edit } = await searchParams;
  return { title: edit ? T.ux.edit.title : w.title };
}

export default async function NewObjectPage({ searchParams }: { searchParams: Promise<{ draft?: string; edit?: string }> }) {
  const { draft, edit } = await searchParams;
  // Для изменения демо-объекта берём его данные с сервера; объекты из браузера Wizard найдёт сам
  const demo = edit ? await getObject(edit) : null;
  const seed: StoredObject | null = demo?.values
    ? { id: demo.id, type: demo.type, values: demo.values, step: 1, status: demo.status, updatedAt: 0 }
    : null;
  return (
    <>
      <div className="top">
        <div>
          <div className="crumbs">
            <Link href="/objects">{w.crumbList}</Link> / {edit ? T.ux.edit.crumbHere : w.crumbHere}
          </div>
          <h1>{edit ? T.ux.edit.title : w.title}</h1>
          <p className="mut">{w.hint}</p>
        </div>
        <TopTools search={false} />
      </div>
      <Wizard draftId={draft} editId={edit} seed={seed} />
    </>
  );
}
