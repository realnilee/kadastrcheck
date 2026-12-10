"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { useCabinet, useLeadRows, useObjects } from "@/lib/cabinet";
import { T } from "@/lib/texts";
import { draftPath, objectPath } from "@/lib/paths";

const s = T.ux.search;
export const OPEN_SEARCH = "kadastrio-open-search";

interface Item {
  key: string;
  group: string;
  label: string;
  sub?: string;
  href: string;
  /** Дополнительный текст для поиска (адрес и т. п.) */
  extra?: string;
}

/** Поиск по кабинету: ⌘K или Ctrl+K, либо клик по полю «Поиск». Ищет объекты, заявки и разделы. */
export function CommandPalette() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    const onOpen = () => setOpen(true);
    document.addEventListener("keydown", onKey);
    window.addEventListener(OPEN_SEARCH, onOpen);
    return () => {
      document.removeEventListener("keydown", onKey);
      window.removeEventListener(OPEN_SEARCH, onOpen);
    };
  }, []);

  return open ? <Palette onClose={() => setOpen(false)} /> : null;
}

/** Окно поиска монтируется только на время показа, поэтому запрос и выбор сбрасываются сами. */
function Palette({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const objects = useObjects();
  const leads = useLeadRows();
  const { objects: demoObjects } = useCabinet();
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    input.current?.focus();
    return () => prev?.focus?.();
  }, []);

  const titles = useMemo(() => Object.fromEntries([...demoObjects, ...objects].map((o) => [o.id, o.shortTitle])), [demoObjects, objects]);

  const items = useMemo<Item[]>(() => {
    const all: Item[] = [
      ...objects.map((o) => ({
        key: `o-${o.id}`,
        group: s.objects,
        label: o.title,
        sub: `${o.place} · ${o.priceLabel}`,
        href: o.status === "draft" ? draftPath(o.id) : objectPath(o.id),
        extra: typeof o.values?.address === "string" ? o.values.address : "",
      })),
      ...leads.map((l) => ({
        key: `l-${l.id}`,
        group: s.leads,
        label: l.name,
        sub: `${l.contact} · ${titles[l.objectId] ?? ""}`,
        href: "/leads",
      })),
      { key: "p1", group: s.pages, label: s.pageItems.objects, href: "/objects" },
      { key: "p2", group: s.pages, label: s.pageItems.leads, href: "/leads" },
      { key: "p3", group: s.pages, label: s.pageItems.telegram, href: "/leads#telegram" },
      { key: "p4", group: s.pages, label: s.pageItems.add, href: "/new" },
    ];
    const needle = q.trim().toLowerCase();
    if (!needle) return all.filter((i) => i.group === s.pages).concat(all.filter((i) => i.group !== s.pages).slice(0, 5));
    return all.filter((i) => `${i.label} ${i.sub ?? ""} ${i.extra ?? ""}`.toLowerCase().includes(needle)).slice(0, 12);
  }, [objects, leads, titles, q]);

  const go = (i: Item | undefined) => {
    if (!i) return;
    onClose();
    router.push(i.href);
  };
  const safe = Math.min(active, Math.max(items.length - 1, 0));

  return (
    <div className="modal-bg pos" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal pal" role="dialog" aria-modal="true" aria-label={s.title}>
        <div className="pal-in">
          <Icon name="search" />
          <input
            ref={input}
            value={q}
            placeholder={s.placeholder}
            aria-label={s.title}
            role="combobox"
            aria-expanded="true"
            aria-controls="pal-list"
            aria-activedescendant={items[safe] ? `pal-${items[safe].key}` : undefined}
            onChange={(e) => {
              setQ(e.target.value);
              setActive(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") onClose();
              else if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive(Math.min(safe + 1, items.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive(Math.max(safe - 1, 0));
              } else if (e.key === "Enter") {
                e.preventDefault();
                go(items[safe]);
              }
            }}
          />
        </div>
        <ul id="pal-list" role="listbox" className="pal-list">
          {items.map((it, i) => (
            <li
              key={it.key}
              id={`pal-${it.key}`}
              role="option"
              aria-selected={i === safe}
              className={i === safe ? "on" : undefined}
              onMouseMove={() => setActive(i)}
              onClick={() => go(it)}
            >
              <small>{it.group}</small>
              <b>{it.label}</b>
              {it.sub ? <span className="mut small">{it.sub}</span> : null}
            </li>
          ))}
          {items.length === 0 ? <li className="mut pal-empty">{s.empty}</li> : null}
        </ul>
        <div className="pal-foot mut small">{s.hint}</div>
      </div>
    </div>
  );
}
