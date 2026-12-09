"use client";

import { useEffect, useRef, useState } from "react";
import { apiSuggestAddress, type AddressSuggestion } from "@/lib/api-client";
import { T } from "@/lib/texts";
import { rules } from "@/lib/validators";

const t = T.live.address;
const DEBOUNCE_MS = 350;
const MIN_CHARS = 3;

/**
 * Поле адреса с подсказками (только с бэкендом: подсказки идут через backend-v2 → DaData или
 * OpenStreetMap). Выбор подсказки отдаёт и точные координаты, и, если известен, кадастровый номер.
 * Работает с клавиатуры: ↑/↓ — выбор, Enter — подставить, Esc — закрыть.
 */
export function AddressInput({
  id,
  value,
  picked,
  invalid,
  describedBy,
  placeholder,
  onChange,
  onPick,
  onBlur,
}: {
  id: string;
  value: string;
  /** Адрес выбран из подсказки (есть координаты) — показываем отметку «найден на карте» */
  picked: boolean;
  invalid?: boolean;
  describedBy?: string;
  placeholder?: string;
  onChange: (v: string) => void;
  onPick: (s: AddressSuggestion) => void;
  onBlur?: () => void;
}) {
  const [items, setItems] = useState<AddressSuggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [state, setState] = useState<"idle" | "loading" | "empty" | "error">("idle");
  const seq = useRef(0);
  const timer = useRef<number | undefined>(undefined);
  const listId = `${id}-list`;

  useEffect(() => () => window.clearTimeout(timer.current), []);

  /** Запрос подсказок по тому, что человек набрал сам (подставленное из подсказки не ищем). */
  function typed(next: string) {
    onChange(next);
    window.clearTimeout(timer.current);
    const my = ++seq.current;
    const q = next.trim();
    if (q.length < MIN_CHARS) {
      setItems([]);
      setState("idle");
      return;
    }
    setState("loading");
    timer.current = window.setTimeout(() => {
      apiSuggestAddress(q)
        .then((res) => {
          if (my !== seq.current) return; // пришёл ответ на устаревший запрос
          setItems(res);
          setActive(res.length ? 0 : -1);
          setState(res.length ? "idle" : "empty");
          setOpen(true);
        })
        .catch(() => my === seq.current && setState("error"));
    }, DEBOUNCE_MS);
  }

  function pick(s: AddressSuggestion) {
    window.clearTimeout(timer.current);
    seq.current++;
    setOpen(false);
    setItems([]);
    setState("idle");
    onPick(s);
  }

  function onKey(e: React.KeyboardEvent<HTMLInputElement>) {
    if (!open || !items.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((a) => (a + 1) % items.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => (a - 1 + items.length) % items.length);
    } else if (e.key === "Enter" && active >= 0) {
      e.preventDefault();
      pick(items[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  const showList = open && (items.length > 0 || state === "empty");
  return (
    <div className="suggest">
      <input
        id={id}
        type="text"
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList && active >= 0 ? `${listId}-${active}` : undefined}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        autoComplete="off"
        placeholder={placeholder}
        value={value}
        onChange={(e) => typed(rules.address.format(e.target.value))}
        onKeyDown={onKey}
        onFocus={() => items.length && setOpen(true)}
        onBlur={() => {
          // Даём клику по подсказке сработать раньше, чем список закроется
          window.setTimeout(() => setOpen(false), 150);
          onBlur?.();
        }}
      />
      {showList ? (
        <ul className="suggest-list" id={listId} role="listbox">
          {items.map((s, i) => (
            <li
              key={`${s.value}-${i}`}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              className={i === active ? "on" : undefined}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(s);
              }}
              onMouseEnter={() => setActive(i)}
            >
              <span>{s.value}</span>
              {!s.exact ? <small>{t.notHouse}</small> : null}
            </li>
          ))}
          {state === "empty" ? <li className="mut" role="option" aria-selected={false} aria-disabled="true">{t.nothing}</li> : null}
        </ul>
      ) : null}
      <div className="hint" aria-live="polite">
        {state === "loading" ? t.loading : state === "error" ? t.error : picked ? <span className="ok-text">{t.picked}</span> : t.hint}
      </div>
    </div>
  );
}
