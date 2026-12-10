"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { OPEN_SEARCH } from "@/components/CommandPalette";
import { Icon } from "@/components/Icon";
import { useLeadRows, useObjects } from "@/lib/cabinet";
import { createStore } from "@/lib/local-store";
import { T } from "@/lib/texts";
import { draftPath, editPath } from "@/lib/paths";

const b = T.ux.bell;
const seenStore = createStore<{ id: string }>("kadastrio_seen");

interface Note {
  id: string;
  kind: string;
  text: string;
  href: string;
}

/** Поиск, колокольчик с уведомлениями и (по желанию) кнопка добавления объекта: общая панель сверху экранов кабинета. */
export function TopTools({ search = true, add }: { search?: boolean; add?: { label: string; href: string } }) {
  const leads = useLeadRows();
  const objects = useObjects();
  const seen = seenStore.useList();
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const notes: Note[] = [
    ...leads.filter((l) => l.status === "new").map((l) => ({ id: `lead-${l.id}`, kind: b.newLead, text: `${l.name}, ${l.role.toLowerCase()}`, href: "/leads" })),
    ...objects
      .filter((o) => o.status === "draft")
      .map((o) => ({ id: `draft-${o.id}`, kind: b.draft, text: o.shortTitle, href: draftPath(o.id) })),
    ...objects
      .filter((o) => o.status !== "draft" && o.readiness < 60)
      .map((o) => ({ id: `low-${o.id}`, kind: b.lowReadiness, text: `${o.shortTitle} · ${o.readiness} из 100`, href: editPath(o.id) })),
  ];
  const seenIds = new Set(seen.map((s) => s.id));
  const fresh = notes.filter((n) => !seenIds.has(n.id));

  return (
    <div className="tools">
      {search ? (
        <button type="button" className="search" onClick={() => window.dispatchEvent(new Event(OPEN_SEARCH))} aria-label={T.ux.search.open}>
          <span>
            <Icon name="search" size={14} /> {T.objects.search}
          </span>
          <kbd>⌘K</kbd>
        </button>
      ) : null}
      <div className="bellbox" ref={root}>
        <button type="button" className="ib" aria-label={`${b.open}${fresh.length ? `: ${fresh.length}` : ""}`} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          <Icon name="bell" size={18} />
          {fresh.length ? <i className="dotn">{fresh.length}</i> : null}
        </button>
        {open ? (
          <div className="pop" role="dialog" aria-label={b.title}>
            <div className="row spread" style={{ marginBottom: 6 }}>
              <b>{b.title}</b>
              {fresh.length ? (
                <button type="button" className="linkbtn" onClick={() => seenStore.write([...seen, ...fresh.map((n) => ({ id: n.id }))])}>
                  {b.markRead}
                </button>
              ) : null}
            </div>
            {fresh.length === 0 ? <p className="mut small">{b.empty}</p> : null}
            {fresh.slice(0, 8).map((n) => (
              <Link
                key={n.id}
                href={n.href}
                className="note-item"
                onClick={() => {
                  seenStore.write([...seen, { id: n.id }]);
                  setOpen(false);
                }}
              >
                <small>{n.kind}</small>
                <span>{n.text}</span>
              </Link>
            ))}
          </div>
        ) : null}
      </div>
      {add ? (
        <Link className="btn pri" href={add.href}>
          {add.label}
        </Link>
      ) : null}
    </div>
  );
}
