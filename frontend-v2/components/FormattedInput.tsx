"use client";

import { useLayoutEffect, useRef } from "react";
import type { Rule } from "@/lib/validators";

/** Символы, которые маска добавляет сама: при пересчёте позиции курсора они не считаются. */
const FORMAT_ONLY = /[\s()-]/;

/**
 * Текстовое поле с маской: не пускает лишние символы (rule.format) и сохраняет позицию курсора,
 * когда форматирование меняет текст в середине строки.
 */
export function FormattedInput({
  id,
  value,
  onValueChange,
  rule,
  type = "text",
  placeholder,
  invalid,
  describedBy,
  onBlur,
}: {
  id: string;
  value: string;
  onValueChange: (next: string) => void;
  rule?: Rule;
  type?: "text" | "password";
  placeholder?: string;
  invalid?: boolean;
  describedBy?: string;
  onBlur?: () => void;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const caret = useRef<number | null>(null);

  function handle(e: React.ChangeEvent<HTMLInputElement>) {
    const raw = e.target.value;
    const next = rule ? rule.format(raw) : raw;
    const pos = e.target.selectionStart ?? raw.length;
    if (next === raw) {
      caret.current = null;
    } else if (pos >= raw.length) {
      caret.current = next.length;
    } else {
      // Считаем значимые символы слева от курсора и ставим курсор после стольких же в новом тексте
      const left = [...raw.slice(0, pos)].filter((c) => !FORMAT_ONLY.test(c)).length;
      let seen = 0;
      let at = 0;
      while (at < next.length && seen < left) {
        if (!FORMAT_ONLY.test(next[at])) seen++;
        at++;
      }
      caret.current = at;
    }
    onValueChange(next);
  }

  useLayoutEffect(() => {
    const el = ref.current;
    if (caret.current !== null && el && document.activeElement === el) {
      el.setSelectionRange(caret.current, caret.current);
    }
    caret.current = null;
  });

  return (
    <input
      ref={ref}
      id={id}
      type={type}
      value={value}
      placeholder={placeholder}
      inputMode={rule?.inputMode}
      autoComplete={rule?.autoComplete}
      aria-invalid={invalid || undefined}
      aria-describedby={describedBy}
      onChange={handle}
      onBlur={onBlur}
    />
  );
}
