/**
 * Публичная страница из данных, которые ввёл владелец. Ничего не домысливаем:
 * нет описания, преимуществ и ответов чата, только факты и пометки, чего в карточке не хватает.
 */
import { T, typeLabels } from "./texts";
import type { PropertyObject, PublicListing } from "./types";

const t = T.ux.listing;
const str = (v: unknown) => (typeof v === "string" ? v.trim() : "");
const num = (v: unknown) => Number(str(v).replace(/\s/g, "").replace(",", "."));
const money = (n: number) => `${Math.round(n).toLocaleString("ru-RU")} ₽`;

export function buildListing(o: PropertyObject): PublicListing | null {
  const v = o.values;
  if (!v || o.status === "draft") return null;
  const address = str(v.address);
  const price = num(v.price);
  if (!address || !price) return null;

  const area = num(v.area);
  const facts: { value: string; label: string }[] = [];
  const add = (value: string, label: string) => value && facts.push({ value, label });
  if (area > 0) add(`${area.toLocaleString("ru-RU")} м²`, t.area);
  if (num(v.power) > 0) add(`${num(v.power)} кВт`, t.power);
  if (num(v.noi) > 0) add(money(num(v.noi)), t.noi);
  add(str(v.floors), t.floors);
  add(str(v.premisesKind), t.kind);
  add(str(v.format), t.format);
  add(str(v.stage), t.stage);
  add(str(v.tenants), t.tenants);
  add(str(v.management), t.management);

  const mustKnow = [
    v.hasEgrn === true ? t.egrnYes : t.egrnNo,
    str(v.cadastral) ? `${t.cadastral}: ${str(v.cadastral)}` : t.cadastralNo,
  ];
  if (str(v.owners)) mustKnow.push(`${t.owners}: ${str(v.owners)}`);
  if (v.minors === true) mustKnow.push(t.minors);
  if (v.matcap === true) mustKnow.push(t.matcap);

  return {
    objectId: o.id,
    chips: [{ label: typeLabels[o.type], tone: "info" }],
    headline: address,
    address,
    facts: facts.slice(0, 6),
    about: t.about,
    advantages: [],
    mustKnow,
    price,
    priceLabel: money(price),
    // Для инвестиционных объектов цена может быть за номер или долю, поэтому цену за м² не считаем
    pricePerUnit: area > 0 && o.type !== "investment" ? `${money(price / area)} ${t.perM2}` : "",
    pins: [{ label: t.pin, left: 50, top: 50, good: o.readiness >= 60 }],
    chat: { greeting: t.greeting, quick: [] },
  };
}
