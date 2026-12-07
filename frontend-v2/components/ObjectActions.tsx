"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Icon } from "@/components/Icon";
import { deleteWithUndo } from "@/components/ObjectsTable";
import { useCabinet } from "@/lib/cabinet";
import { T } from "@/lib/texts";

/** Кнопки на странице объекта: публичная страница, изменение данных, удаление (с возможностью отменить). */
export function ObjectActions({ id }: { id: string }) {
  const router = useRouter();
  const { pageIds } = useCabinet();
  const hasPage = pageIds.includes(id);
  return (
    <div className="row" style={{ flexDirection: "column", alignItems: "stretch" }}>
      {hasPage ? (
        <Link className="btn pri" href={`/o/${id}`}>
          {T.report.publicPage}
        </Link>
      ) : (
        <button type="button" className="btn pri" disabled title={T.ux.objects.noPage}>
          {T.report.publicPage}
        </button>
      )}
      {!hasPage ? <p className="hint" style={{ margin: 0 }}>{T.ux.objects.noPage}</p> : null}
      <Link className="btn" href={`/new?edit=${id}`}>
        <Icon name="edit" /> {T.report.editData}
      </Link>
      <button
        type="button"
        className="btn danger"
        onClick={() => {
          deleteWithUndo(id);
          router.push("/objects");
        }}
      >
        <Icon name="trash" /> {T.ux.preview.remove}
      </button>
    </div>
  );
}
