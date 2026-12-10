"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Icon } from "@/components/Icon";
import { deleteWithUndo } from "@/components/ObjectsTable";
import { apiLive, apiPublish, apiUnpublish } from "@/lib/api-client";
import { useCabinet, useObjects } from "@/lib/cabinet";
import { buildListing } from "@/lib/listing";
import { T } from "@/lib/texts";
import { toast } from "@/lib/toast";
import { editPath, publicPath } from "@/lib/paths";

/** Кнопки на странице объекта: публичная страница, публикация (с бэкендом), изменение данных, удаление с отменой. */
export function ObjectActions({ id }: { id: string }) {
  const router = useRouter();
  const { pageIds } = useCabinet();
  const object = useObjects().find((o) => o.id === id);
  const [busy, setBusy] = useState(false);
  // С бэкендом страница открыта только у опубликованных; локально — у всех, из которых можно собрать страницу
  const hasPage = apiLive ? object?.status === "published" : pageIds.includes(id) || (!!object && buildListing(object) !== null);
  const canPublish = apiLive && !!object && object.status !== "draft";

  function togglePublish() {
    if (!object) return;
    setBusy(true);
    const published = object.status === "published";
    (published ? apiUnpublish(id) : apiPublish(id))
      .then(() => {
        toast(published ? T.live.unpublished : T.live.published);
        router.refresh();
      })
      .catch((x) => toast(x instanceof Error ? x.message : T.ux.register.failed, { tone: "info" }))
      .finally(() => setBusy(false));
  }

  return (
    <div className="row" style={{ flexDirection: "column", alignItems: "stretch" }}>
      {hasPage ? (
        <Link className="btn pri" href={publicPath(id)}>
          {T.report.publicPage}
        </Link>
      ) : (
        <button type="button" className="btn pri" disabled title={apiLive ? T.live.publishHint : T.ux.objects.noPage}>
          {T.report.publicPage}
        </button>
      )}
      {!hasPage ? <p className="hint" style={{ margin: 0 }}>{apiLive ? T.live.publishHint : T.ux.objects.noPage}</p> : null}
      {canPublish ? (
        <button type="button" className={object.status === "published" ? "btn" : "btn pri"} disabled={busy} onClick={togglePublish}>
          {object.status === "published" ? T.live.unpublish : T.live.publish}
        </button>
      ) : null}
      <Link className="btn" href={editPath(id)}>
        <Icon name="edit" /> {T.report.editData}
      </Link>
      <button
        type="button"
        className="btn danger"
        onClick={() => {
          deleteWithUndo(id, router.refresh);
          router.push("/objects");
        }}
      >
        <Icon name="trash" /> {T.ux.preview.remove}
      </button>
    </div>
  );
}
