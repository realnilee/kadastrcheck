"""Форматирование чисел, денег и дат по-русски. Время сервера считаем московским (UTC+3,
без перехода на летнее время) — фиксированный сдвиг, чтобы не зависеть от tzdata в Windows."""

from datetime import datetime, timedelta, timezone

MSK = timezone(timedelta(hours=3))


def group(n: float | int) -> str:
    """18500000 -> «18 500 000» (неразрывный пробел не используем: фронтенд сравнивает строки)."""
    return f"{int(round(n)):,}".replace(",", " ")


def money(n: float | int) -> str:
    return f"{group(n)} ₽"


def decimal_ru(x: float, digits: int = 1) -> str:
    s = f"{x:.{digits}f}".rstrip("0").rstrip(".") if digits else str(int(round(x)))
    return s.replace(".", ",")


def money_short(n: float | int) -> str:
    """«18,5 млн ₽», «260 тыс. ₽», «950 ₽» — для списков и фактов."""
    if n >= 1_000_000_000:
        return f"{decimal_ru(n / 1_000_000_000)} млрд ₽"
    if n >= 1_000_000:
        return f"{decimal_ru(n / 1_000_000)} млн ₽"
    if n >= 10_000:
        return f"{decimal_ru(n / 1_000, 0)} тыс. ₽"
    return money(n)


def number(x: float) -> str:
    """120 -> «120», 120.5 -> «120,5»."""
    return decimal_ru(x, 2) if x != int(x) else group(x)


def plural(n: int, one: str, few: str, many: str) -> str:
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, MSK).isoformat(timespec="seconds")


def date_ru(ts: float) -> str:
    return datetime.fromtimestamp(ts, MSK).strftime("%d.%m.%Y")


def when_label(ts: float, now: float) -> str:
    """Как frontend-v2/lib/format.ts: «сегодня 14:20», «вчера», «3 дня назад»."""
    d = datetime.fromtimestamp(ts, MSK)
    today = datetime.fromtimestamp(now, MSK).date()
    days = (today - d.date()).days
    if days <= 0:
        return f"сегодня {d:%H:%M}"
    if days == 1:
        return "вчера"
    return f"{days} {plural(days, 'день', 'дня', 'дней')} назад"


def walk_minutes(distance_m: float) -> int:
    # ~80 м в минуту — обычный пешеходный темп с учётом светофоров.
    return max(1, round(distance_m / 80))
