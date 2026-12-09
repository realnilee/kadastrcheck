/**
 * Конфиг мастера: шаги и поля для трёх типов объектов.
 * Стартовый набор взят из макета v2. Позже поля поставляет бэкенд (конфиги типов у Коли),
 * экраны при этом не меняются: они строятся из этих описаний.
 */
import type { FieldValue, PropertyType, Values } from "./types";
import { rules, type Rule } from "./validators";

export type StepKey = "type" | "basic" | "legal" | "docs" | "check";
export type FieldStep = "basic" | "legal" | "docs";
export type { FieldValue, Values };

export const STEPS: { key: StepKey; icon: string }[] = [
  { key: "type", icon: "▣" },
  { key: "basic", icon: "▦" },
  { key: "legal", icon: "⚖" },
  { key: "docs", icon: "▤" },
  { key: "check", icon: "◎" },
];

export interface FieldDef {
  key: string;
  label: string;
  kind: "text" | "textarea" | "select" | "checkbox";
  step: FieldStep;
  /** Для каких типов поле показывается; без значения: для всех */
  types?: PropertyType[];
  /** Два поля с half подряд встают в одну строку */
  half?: boolean;
  placeholder?: string;
  hint?: string;
  options?: string[];
  /** Правило ввода: фильтр символов и проверка на корректность */
  rule?: Rule;
  /** Без значения шаг не пропускает дальше */
  required?: boolean;
  /** Вклад в готовность (0 = в балл не входит) */
  weight: number;
  /** Подсказка справа, пока поле не заполнено */
  tip?: string;
  /** Своё правило «заполнено» (по умолчанию: непустое значение или галочка) */
  filled?: (v: FieldValue | undefined) => boolean;
}

export const FIELDS: FieldDef[] = [
  // Основное: для всех типов
  { key: "address", label: "Адрес", kind: "text", step: "basic", placeholder: "Например: Москва, ул. Тверская, 18", hint: "Покажем на карте и оценим окружение.", rule: rules.address, required: true, weight: 10, tip: "Укажите адрес" },
  { key: "area", label: "Площадь, м²", kind: "text", step: "basic", half: true, placeholder: "например, 120", rule: rules.area, weight: 8, tip: "Укажите площадь" },
  { key: "price", label: "Цена, ₽", kind: "text", step: "basic", half: true, placeholder: "например, 18 500 000", rule: rules.money, weight: 10, tip: "Укажите цену" },
  { key: "cadastral", label: "Кадастровый номер", kind: "text", step: "basic", placeholder: "например, 77:01:0001001:1234", hint: "Есть в выписке ЕГРН, договоре или свидетельстве о собственности.", rule: rules.cadastral, weight: 6, tip: "Добавьте кадастровый номер" },

  // Основное: частная
  { key: "floors", label: "Этаж / этажность", kind: "text", step: "basic", types: ["private"], placeholder: "например, 5/9", rule: rules.floors, weight: 4, tip: "Укажите этаж и этажность" },

  // Основное: коммерческая
  { key: "premisesKind", label: "Вид помещения", kind: "select", step: "basic", types: ["commercial"], half: true, options: ["Офис", "Торговое", "Склад", "Свободного назначения"], weight: 5, tip: "Выберите вид помещения" },
  { key: "power", label: "Электрическая мощность, кВт", kind: "text", step: "basic", types: ["commercial"], half: true, placeholder: "например, 40", rule: rules.power, weight: 4, tip: "Укажите электрическую мощность" },
  { key: "noi", label: "Доход в месяц (NOI), ₽", kind: "text", step: "basic", types: ["commercial"], placeholder: "например, 260 000", rule: rules.money, weight: 6, tip: "Укажите доход в месяц (NOI)" },

  // Основное: инвестиционная
  { key: "format", label: "Формат", kind: "select", step: "basic", types: ["investment"], half: true, options: ["Эко-отель / экопарк", "Строительство", "Перепродажа"], weight: 5, tip: "Выберите формат" },
  { key: "stage", label: "Стадия", kind: "select", step: "basic", types: ["investment"], half: true, options: ["Проектирование", "Стройка", "Готово"], weight: 5, tip: "Выберите стадию" },
  { key: "raise", label: "Сколько нужно привлечь, ₽ и на что", kind: "textarea", step: "basic", types: ["investment"], placeholder: "Например: 120 млн ₽ на строительство второй очереди", rule: rules.description, weight: 8, tip: "Опишите, сколько и на что нужно привлечь" },

  // Юридическое
  { key: "owners", label: "Число собственников", kind: "text", step: "legal", types: ["private"], placeholder: "например, 1", rule: rules.owners, weight: 4, tip: "Укажите число собственников" },
  { key: "minors", label: "Есть несовершеннолетние собственники или прописанные", kind: "checkbox", step: "legal", types: ["private"], weight: 0 },
  { key: "matcap", label: "Куплена с материнским капиталом или в ипотеку", kind: "checkbox", step: "legal", types: ["private"], weight: 0 },
  { key: "tenants", label: "Арендаторы и договоры", kind: "select", step: "legal", types: ["commercial"], options: ["Есть арендатор, договор действует", "Свободно"], weight: 7, tip: "Укажите договоры аренды" },
  { key: "tax", label: "Налогообложение собственника", kind: "select", step: "legal", types: ["commercial"], options: ["Юрлицо, НДС", "Юрлицо, без НДС", "Физлицо"], weight: 5, tip: "Укажите налогообложение собственника" },
  { key: "management", label: "Модель управления", kind: "select", step: "legal", types: ["investment"], options: ["Договор управления с оператором", "Аренда с гарантированной выплатой", "Франшиза / бренд-оператор", "Пул сдачи в аренду", "Собственное управление"], hint: "Подскажем, на что обратить внимание при выбранной модели.", weight: 8, tip: "Выберите модель управления" },

  // Документы и фото: для всех типов
  { key: "hasEgrn", label: "Есть выписка ЕГРН", kind: "checkbox", step: "docs", weight: 10, tip: "Загрузите выписку ЕГРН" },
  { key: "photos", label: "Сколько фото готово", kind: "text", step: "docs", placeholder: "например, 8", hint: "Число обновляется, когда вы загружаете фото ниже; его можно поправить вручную.", rule: rules.photos, weight: 8, tip: "Не меньше 8 фото", filled: (v) => Number(String(v ?? "").trim()) >= 8 },
];

export function fieldsFor(type: PropertyType, step: FieldStep): FieldDef[] {
  return FIELDS.filter((f) => f.step === step && (!f.types || f.types.includes(type)));
}

/** Текст ошибки для заполненного поля: null, если значение корректно или поле пустое. */
export function fieldError(f: FieldDef, v: FieldValue | undefined): string | null {
  if (!f.rule || typeof v !== "string") return null;
  const t = v.trim();
  return t ? f.rule.validate(t) : null;
}

export function isFilled(f: FieldDef, v: FieldValue | undefined): boolean {
  if (fieldError(f, v)) return false; // некорректное значение в балл не идёт
  if (f.filled) return f.filled(v);
  if (f.kind === "checkbox") return v === true;
  return typeof v === "string" && v.trim() !== "";
}

function scored(type: PropertyType): FieldDef[] {
  return FIELDS.filter((f) => f.weight > 0 && (!f.types || f.types.includes(type)));
}

/** Временный балл готовности по заполненности полей (0–100). Настоящий считает бэкенд. */
export function readinessScore(type: PropertyType, values: Values): number {
  const list = scored(type);
  const total = list.reduce((s, f) => s + f.weight, 0);
  const got = list.reduce((s, f) => s + (isFilled(f, values[f.key]) ? f.weight : 0), 0);
  return total ? Math.round((100 * got) / total) : 0;
}

/** Самые «дорогие» незаполненные поля: подсказки с прибавкой к баллу. */
export function missingTips(
  type: PropertyType,
  values: Values,
  limit = 4,
): { text: string; points: number; label: string }[] {
  const list = scored(type);
  const total = list.reduce((s, f) => s + f.weight, 0);
  return list
    .filter((f) => !isFilled(f, values[f.key]))
    .sort((a, b) => b.weight - a.weight)
    .slice(0, limit)
    .map((f) => ({ text: f.tip ?? f.label, points: Math.round((100 * f.weight) / total), label: f.label }));
}
