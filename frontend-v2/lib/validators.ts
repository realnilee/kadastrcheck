/**
 * Правила ввода для полей: format не пускает лишние символы и приводит значение к виду,
 * validate проверяет непустое значение на корректность. Тексты ошибок лежат в lib/texts.ts.
 */
import { T } from "./texts";

const m = T.validation;

export interface Rule {
  /** Убирает недопустимые символы и расставляет разделители по мере ввода */
  format: (raw: string) => string;
  /** Проверка непустого значения: текст ошибки или null, если всё верно */
  validate: (value: string) => string | null;
  inputMode?: "numeric" | "decimal" | "tel" | "email" | "text";
  autoComplete?: string;
}

const LETTER = "A-Za-zА-Яа-яЁё";
const digitsOf = (s: string) => s.replace(/\D/g, "");
const groupDigits = (d: string) => d.replace(/\B(?=(\d{3})+(?!\d))/g, " ");

/** Телефон РФ: +7 (900) 000-00-00. Разделитель добавляется только перед следующей цифрой, чтобы его можно было стереть. */
export function formatPhone(raw: string): string {
  let d = digitsOf(raw);
  if (!d) return raw.includes("+") ? "+" : "";
  if (d[0] === "8") d = "7" + d.slice(1);
  else if (d[0] !== "7") d = "7" + d;
  const p = d.slice(1, 11);
  let out = "+7";
  if (p.length > 0) out += " (" + p.slice(0, 3);
  if (p.length > 3) out += ") " + p.slice(3, 6);
  if (p.length > 6) out += "-" + p.slice(6, 8);
  if (p.length > 8) out += "-" + p.slice(8, 10);
  return out;
}

const isPhone = (v: string) => digitsOf(v).length === 11 && digitsOf(v)[0] === "7";
const isTelegram = (v: string) => /^@[A-Za-z][A-Za-z0-9_]{4,31}$/.test(v);

function decimal(maxInt: number, maxFrac: number) {
  return (raw: string): string => {
    const s = raw.replace(/[^\d.,]/g, "").replace(/\./g, ",");
    const i = s.indexOf(",");
    let int = (i < 0 ? s : s.slice(0, i)).replace(/,/g, "").replace(/^0+(?=\d)/, "").slice(0, maxInt);
    if (i < 0) return int;
    int = int || "0";
    return int + "," + s.slice(i + 1).replace(/,/g, "").slice(0, maxFrac);
  };
}

const toNumber = (v: string) => Number(v.replace(/\s/g, "").replace(",", "."));

function integer(min: number, max: number, maxDigits: number, message: string): Rule {
  return {
    inputMode: "numeric",
    format: (raw) => digitsOf(raw).replace(/^0+(?=\d)/, "").slice(0, maxDigits),
    validate: (v) => (Number(v) >= min && Number(v) <= max ? null : message),
  };
}

export const rules = {
  name: {
    autoComplete: "name",
    format: (raw) =>
      raw
        .replace(new RegExp(`[^${LETTER}\\s.'’-]`, "g"), "")
        .replace(/\s{2,}/g, " ")
        .replace(/^\s+/, "")
        .slice(0, 60),
    validate: (v) => ((v.match(new RegExp(`[${LETTER}]`, "g")) ?? []).length >= 2 ? null : m.name),
  } satisfies Rule,

  /** Телефон или ник Telegram: по первому символу выбирается режим */
  contact: {
    format: (raw) => {
      const s = raw.trimStart();
      if (!s) return "";
      if (/^[@A-Za-z]/.test(s)) return "@" + s.replace(/^@+/, "").replace(/[^A-Za-z0-9_]/g, "").slice(0, 32);
      return formatPhone(s);
    },
    validate: (v) => (v.startsWith("@") ? (isTelegram(v) ? null : m.contact) : isPhone(v) ? null : m.contact),
  } satisfies Rule,

  email: {
    inputMode: "email",
    autoComplete: "email",
    format: (raw) => raw.replace(/\s/g, "").slice(0, 254),
    validate: (v) => (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(v) ? null : m.email),
  } satisfies Rule,

  address: {
    autoComplete: "street-address",
    format: (raw) =>
      raw
        .replace(new RegExp(`[^${LETTER}0-9\\s.,\\-/№()"'«»:;]`, "g"), "")
        .replace(/\s{2,}/g, " ")
        .replace(/^\s+/, "")
        .slice(0, 200),
    validate: (v) => (v.length >= 5 && new RegExp(`[${LETTER}]`).test(v) ? null : m.address),
  } satisfies Rule,

  area: {
    inputMode: "decimal",
    format: decimal(6, 2),
    validate: (v) => (toNumber(v) > 0 && toNumber(v) < 1_000_000 ? null : m.area),
  } satisfies Rule,

  power: {
    inputMode: "decimal",
    format: decimal(5, 1),
    validate: (v) => (toNumber(v) > 0 && toNumber(v) <= 100_000 ? null : m.power),
  } satisfies Rule,

  /** Сумма в рублях: только цифры, группы по три через пробел */
  money: {
    inputMode: "numeric",
    format: (raw) => groupDigits(digitsOf(raw).replace(/^0+(?=\d)/, "").slice(0, 13)),
    validate: (v) => (toNumber(v) > 0 ? null : m.money),
  } satisfies Rule,

  cadastral: {
    inputMode: "numeric",
    format: (raw) =>
      raw
        .replace(/[^\d:]/g, "")
        .replace(/:{2,}/g, ":")
        .replace(/^:/, "")
        .slice(0, 40),
    validate: (v) => (/^\d{2}:\d{2}:\d{6,7}:\d+$/.test(v) ? null : m.cadastral),
  } satisfies Rule,

  /** Этаж и этажность: 5/9 */
  floors: {
    inputMode: "numeric",
    format: (raw) => {
      const s = raw.replace(/[^\d/]/g, "");
      const i = s.indexOf("/");
      if (i < 0) return s.slice(0, 3);
      return s.slice(0, i).slice(0, 3) + "/" + s.slice(i + 1).replace(/\//g, "").slice(0, 3);
    },
    validate: (v) => {
      const x = /^(\d{1,3})\/(\d{1,3})$/.exec(v);
      return x && Number(x[1]) >= 1 && Number(x[1]) <= Number(x[2]) ? null : m.floors;
    },
  } satisfies Rule,

  owners: integer(1, 99, 2, m.owners),
  photos: integer(0, 200, 3, m.photos),

  description: {
    format: (raw) => raw.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").slice(0, 1000),
    validate: (v) => (v.length >= 10 ? null : m.description),
  } satisfies Rule,
};
