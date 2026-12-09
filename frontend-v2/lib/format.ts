/** Подпись времени для списка заявок: «сегодня 14:20», «вчера», «3 дня назад». */
export function whenLabel(ts: number): string {
  const now = new Date();
  const d = new Date(ts);
  const startOf = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const days = Math.round((startOf(now) - startOf(d)) / 86_400_000);
  if (days <= 0) {
    return `сегодня ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  }
  if (days === 1) return "вчера";
  const mod10 = days % 10;
  const mod100 = days % 100;
  const word = mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? "дня" : mod10 === 1 && mod100 !== 11 ? "день" : "дней";
  return `${days} ${word} назад`;
}

/** Склонение по числу: plural(3, ["объект", "объекта", "объектов"]) → «3 объекта». */
export function plural(n: number, forms: [string, string, string]): string {
  const mod10 = n % 10;
  const mod100 = n % 100;
  const form = mod10 === 1 && mod100 !== 11 ? forms[0] : mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14) ? forms[1] : forms[2];
  return `${n} ${form}`;
}
