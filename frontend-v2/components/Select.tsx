"use client";

import { useEffect, useId, useRef, useState } from "react";

/**
 * Выпадающий список в общем стиле вместо системного <select>: у системного нельзя менять вид списка.
 * Клавиатура: стрелки, Home/End, Enter/пробел, Esc, быстрый выбор по первой букве.
 */
export function Select({
  id,
  value,
  options,
  onChange,
  placeholder,
  invalid,
  describedBy,
  onBlur,
  label,
  compact,
}: {
  id: string;
  value: string;
  options: readonly string[];
  onChange: (value: string) => void;
  placeholder: string;
  invalid?: boolean;
  describedBy?: string;
  onBlur?: () => void;
  /** Название поля для скринридера, если рядом нет <label> */
  label?: string;
  compact?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [up, setUp] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const listId = useId();
  const selected = options.indexOf(value);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  useEffect(() => {
    if (open && active >= 0) list.current?.children[active]?.scrollIntoView({ block: "nearest" });
  }, [open, active]);

  function show() {
    const r = root.current?.getBoundingClientRect();
    if (r) {
      const below = window.innerHeight - r.bottom;
      setUp(below < 280 && r.top > below);
    }
    setActive(selected >= 0 ? selected : 0);
    setOpen(true);
  }

  function choose(i: number) {
    onChange(options[i]);
    setOpen(false);
  }

  function onKeyDown(e: React.KeyboardEvent) {
    const last = options.length - 1;
    switch (e.key) {
      case "ArrowDown":
        e.preventDefault();
        if (!open) show();
        else setActive((a) => Math.min(a + 1, last));
        break;
      case "ArrowUp":
        e.preventDefault();
        if (!open) show();
        else setActive((a) => Math.max(a - 1, 0));
        break;
      case "Home":
        if (open) {
          e.preventDefault();
          setActive(0);
        }
        break;
      case "End":
        if (open) {
          e.preventDefault();
          setActive(last);
        }
        break;
      case "Enter":
      case " ":
        e.preventDefault();
        if (!open) show();
        else if (active >= 0) choose(active);
        break;
      case "Escape":
        if (open) {
          e.preventDefault();
          setOpen(false);
        }
        break;
      case "Tab":
        setOpen(false);
        break;
      default:
        if (e.key.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey) {
          const ch = e.key.toLowerCase();
          const from = open ? active + 1 : 0;
          const order = [...options.keys()];
          const hit = [...order.slice(from), ...order.slice(0, from)].find((i) => options[i].toLowerCase().startsWith(ch));
          if (hit !== undefined) {
            if (!open) show();
            setActive(hit);
          }
        }
    }
  }

  return (
    <div className={compact ? "sel compact" : "sel"} ref={root}>
      <button
        id={id}
        type="button"
        role="combobox"
        className="sel-btn"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        aria-activedescendant={open && active >= 0 ? `${listId}-${active}` : undefined}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        aria-label={label}
        onClick={() => (open ? setOpen(false) : show())}
        onKeyDown={onKeyDown}
        onBlur={onBlur}
      >
        <span className={value ? undefined : "sel-ph"}>{value || placeholder}</span>
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
          <path d="M3 5.5 7 9.5l4-4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      {open ? (
        <ul role="listbox" id={listId} ref={list} className={up ? "sel-list up" : "sel-list"}>
          {options.map((o, i) => (
            <li
              key={o}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === selected}
              className={i === active ? "act" : undefined}
              onMouseEnter={() => setActive(i)}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => choose(i)}
            >
              <span>{o}</span>
              {i === selected ? (
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
                  <path d="m3 7.5 2.8 2.8L11 4.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
