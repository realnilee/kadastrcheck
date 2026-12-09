"""Факты об объекте в человекочитаемом виде — единый источник для заголовков, шаблонных
текстов, промпта LLM, чата и публичной страницы. Модель видит ровно эти факты и ничего
больше, а проверка её ответа (ai_texts.py) сверяет числа именно с ними.

Персональные и чувствительные поля (число собственников, дети, материнский капитал) сюда
не попадают никогда: они нужны только для подводных камней в кабинете владельца.
"""

import re

from ..field_config import parse_number
from . import formatting as fmt
from . import location as loc_svc

TYPE_LABELS = {"private": "Частная", "commercial": "Коммерческая", "investment": "Инвестиционная"}
TYPE_CHIP_LABELS = {
    "private": "Частная недвижимость",
    "commercial": "Коммерческая недвижимость",
    "investment": "Инвестиционный объект",
}
_INVESTMENT_KIND = {
    "Эко-отель / экопарк": "Эко-отель",
    "Строительство": "Инвестпроект",
    "Перепродажа": "Объект под перепродажу",
}
TENANT_YES = "Есть арендатор, договор действует"


def _s(values: dict, key: str) -> str:
    v = values.get(key)
    return v.strip() if isinstance(v, str) else ""


def kind_word(obj_type: str, values: dict) -> str:
    if obj_type == "commercial":
        return _s(values, "premisesKind") or "Коммерческое помещение"
    if obj_type == "investment":
        return _INVESTMENT_KIND.get(_s(values, "format"), "Инвестиционный объект")
    return "Квартира" if _s(values, "floors") else "Жильё"


# Типы улиц и служебные слова: и «ул. Тверская, 18», и формат DaData «г Москва, ул Тверская, д 18»
_STREET_PREFIX = re.compile(
    r"^(ул|улица|пр-кт|пр-т|просп|проспект|пер|переулок|ш|шоссе|б-р|бульвар|наб|набережная|пл|площадь|"
    r"проезд|туп|тупик|аллея|мкр|микрорайон)\.?\s+",
    re.IGNORECASE,
)
_CITY_PREFIX = re.compile(r"^(г|город|пос|поселок|посёлок|п|с|село|дер|деревня|пгт|рп)\.?\s+", re.IGNORECASE)
_HOUSE_PREFIX = re.compile(r"^(д|дом)\.?\s*(?=\d)", re.IGNORECASE)


def split_address(address: str) -> tuple[str, str]:
    """«Москва, ул. Тверская, 18» и «г Москва, ул Тверская, д 18» -> («Москва», «Тверская 18»).
    Эвристика для коротких подписей в списках, сам адрес хранится как ввели."""
    parts = [p.strip() for p in address.split(",") if p.strip()]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return "", parts[0]
    city = _CITY_PREFIX.sub("", parts[0])
    rest = [_HOUSE_PREFIX.sub("", _STREET_PREFIX.sub("", p)) for p in parts[1:]]
    return city, " ".join(rest)


def place(values: dict, geocoded: dict | None = None) -> str:
    if geocoded:
        addr = geocoded.get("address") or {}
        city = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("state")
        if city:
            return city
    city, _ = split_address(_s(values, "address"))
    return city or "Адрес не указан"


def titles(obj_type: str, values: dict) -> tuple[str, str]:
    """(title, shortTitle) как в мок-данных: «Офис 120 м², Тверская 18» / «Офис, Тверская 18»."""
    address = _s(values, "address")
    kind = kind_word(obj_type, values)
    if not address:
        return f"{TYPE_LABELS[obj_type]} объект без адреса", f"{TYPE_LABELS[obj_type]} объект"
    _, short = split_address(address)
    short = short or address
    area = parse_number(values.get("area"))
    title = f"{kind} {fmt.number(area)} м², {short}" if area else f"{kind}, {short}"
    return title, f"{kind}, {short}"


def price_label(values: dict, status: str) -> str:
    price = parse_number(values.get("price"))
    if price:
        return fmt.money_short(price)
    return "черновик" if status == "draft" else "цена не указана"


def transit_phrase(location: dict | None) -> str | None:
    """«Метро «Тверская» в 4 минутах пешком» или None."""
    if not location:
        return None
    t = loc_svc.nearest_transit(location)
    if not t:
        return None
    cat, item = t
    minutes = fmt.walk_minutes(item["distance_m"])
    noun = {"metro": "Метро", "rail": "Ж/д станция", "stop": "Остановка"}[cat]
    name = f" «{item['name']}»" if cat == "metro" and item.get("name") else ""
    return f"{noun}{name} в {minutes} {fmt.plural(minutes, 'минуте', 'минутах', 'минутах')} пешком"


def headline(obj_type: str, values: dict, location: dict | None) -> str:
    title, _ = titles(obj_type, values)
    phrase = transit_phrase(location)
    if phrase and location:
        cat, item = loc_svc.nearest_transit(location)
        if cat == "metro" and item["distance_m"] <= 1200:
            minutes = fmt.walk_minutes(item["distance_m"])
            return f"{title}, {minutes} {fmt.plural(minutes, 'минута', 'минуты', 'минут')} от метро"
    return title


def fact_list(obj_type: str, values: dict, location: dict | None) -> list[tuple[str, str]]:
    """Публичные факты (подпись, значение) — только то, что можно показать покупателю."""
    out: list[tuple[str, str]] = [("Тип", TYPE_CHIP_LABELS[obj_type]), ("Вид", kind_word(obj_type, values))]
    if a := _s(values, "address"):
        out.append(("Адрес", a))
    area = parse_number(values.get("area"))
    price = parse_number(values.get("price"))
    if area:
        out.append(("Площадь", f"{fmt.number(area)} м²"))
    if price:
        out.append(("Цена", fmt.money(price)))
        if area:
            out.append(("Цена за м²", fmt.money(price / area)))
    if obj_type == "private" and (fl := _s(values, "floors")):
        floor, total = fl.split("/") if "/" in fl else (fl, "")
        out.append(("Этаж", f"{floor} из {total}" if total else floor))
    if obj_type == "commercial":
        if (p := parse_number(values.get("power"))):
            out.append(("Электрическая мощность", f"{fmt.number(p)} кВт"))
        if t := _s(values, "tenants"):
            out.append(("Арендатор", "есть, договор действует" if t == TENANT_YES else "нет, помещение свободно"))
        if (noi := parse_number(values.get("noi"))) and _s(values, "tenants") == TENANT_YES:
            out.append(("Арендный доход в месяц по данным собственника", fmt.money(noi)))
        if t := _s(values, "tax"):
            out.append(("Налогообложение продавца", t))
    if obj_type == "investment":
        for key, label in (("format", "Формат"), ("stage", "Стадия"), ("management", "Модель управления")):
            if v := _s(values, key):
                out.append((label, v))
        if r := _s(values, "raise"):
            out.append(("Что нужно привлечь (со слов собственника)", r))
    if p := _s(values, "egrnPurpose"):
        out.append(("Назначение по ЕГРН", p))
    out.append(("Выписка ЕГРН", "есть, доступна по запросу" if values.get("hasEgrn") is True else "не указана"))
    if location:
        if phrase := transit_phrase(location):
            out.append(("Транспорт", phrase))
        pills = loc_svc.pills(location)
        if pills:
            out.append(("Рядом (OpenStreetMap)", ", ".join(pills)))
    return out


def facts_text(facts: list[tuple[str, str]]) -> str:
    return "\n".join(f"- {label}: {value}" for label, value in facts)


# --- шаблонные тексты (без LLM): используются как есть, пока модель не ответила, или
#     вместо её ответа, если он не прошёл проверку ---


def template_texts(obj_type: str, values: dict, location: dict | None) -> dict[str, str]:
    title, short_title = titles(obj_type, values)
    area = parse_number(values.get("area"))
    price = parse_number(values.get("price"))
    noi = parse_number(values.get("noi"))
    power = parse_number(values.get("power"))
    phrase = transit_phrase(location)
    egrn = values.get("hasEgrn") is True

    ad_parts = [title + "."]
    if phrase:
        ad_parts.append(phrase + ".")
    if obj_type == "commercial":
        bits = []
        if _s(values, "tenants") == TENANT_YES:
            bits.append("действующий арендатор")
        if power:
            bits.append(f"{fmt.number(power)} кВт электрической мощности")
        if bits:
            ad_parts.append(bits[0][0].upper() + ", ".join(bits)[1:] + ".")
    if obj_type == "private" and (fl := _s(values, "floors")) and "/" in fl:
        floor, total = fl.split("/")
        ad_parts.append(f"Этаж {floor} из {total}.")
    if obj_type == "investment":
        for key, label in (("format", "Формат"), ("stage", "Стадия"), ("management", "Модель управления")):
            if v := _s(values, key):
                ad_parts.append(f"{label}: {v.lower() if key != 'format' else v}.")
    if price:
        ad_parts.append(f"Цена {fmt.money(price)}.")
    if egrn:
        ad_parts.append("Выписка ЕГРН готова к показу.")
    ad = " ".join(ad_parts)

    if obj_type == "commercial":
        if _s(values, "tenants") == TENANT_YES and noi:
            second = (
                f"Объект с действующим арендатором: поступления {fmt.money(noi)} в месяц по данным собственника. "
                "Расчёт доходности зависит от налогового режима и расходов на содержание. Доходность не гарантируется."
            )
        else:
            second = (
                f"{title}. Подходит для собственного бизнеса или сдачи в аренду. "
                "Расчёт с допущениями собственник пришлёт по запросу. Доходность не гарантируется."
            )
        second_label = "Для инвестора"
    elif obj_type == "investment":
        bits = [f"{kind_word(obj_type, values)}."]
        if r := _s(values, "raise"):
            bits.append(f"Задача проекта со слов собственника: {r.rstrip('.')}.")
        if m := _s(values, "management"):
            bits.append(f"Модель управления: {m.lower()}.")
        bits.append("Условия участия и расчёт с допущениями — по запросу. Доходность не гарантируется.")
        second = " ".join(bits)
        second_label = "Для инвестора"
    else:
        bits = [title + "."]
        if area and price:
            bits.append(f"Стоимость квадратного метра {fmt.money(price / area)}.")
        if phrase:
            bits.append(phrase + ".")
        bits.append("Покажем объект в удобное время, документы — по запросу.")
        second = " ".join(bits)
        second_label = "Для покупателя"

    post = f"{short_title}" + (f", {fmt.number(area)} м²" if area else "") + (
        f", {fmt.money_short(price)}" if price else ""
    ) + ". Подробности по ссылке."

    about_bits = [title + "."]
    if phrase:
        about_bits.append(phrase + ".")
    if obj_type == "commercial" and _s(values, "tenants") == TENANT_YES:
        about_bits.append("Действующий арендатор.")
    if egrn:
        about_bits.append("Документы готовы к показу.")
    about = " ".join(about_bits)

    return {"about": about, "ad": ad, "second": second, "second_label": second_label, "post": post}
