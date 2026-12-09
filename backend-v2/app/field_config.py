"""Поля мастера для трёх типов объектов и серверная проверка значений.

Зеркало frontend-v2/lib/wizard-config.ts и lib/validators.ts: те же ключи, веса и правила.
Если меняете поле — меняйте в обоих местах и в API_CONTRACT.md (ключи полей — часть контракта).
GET /api/meta/fields отдаёт этот список, чтобы фронтенд со временем мог строить форму по нему.
"""

import re
from dataclasses import dataclass, field

TYPES = ("private", "commercial", "investment")

# Группы для балла готовности (см. services/readiness.py).
GROUP_DATA = "data"
GROUP_DOCS = "docs"
GROUP_PHOTOS = "photos"


@dataclass(frozen=True)
class FieldDef:
    key: str
    label: str
    kind: str  # text | textarea | select | checkbox
    step: str  # basic | legal | docs
    weight: int
    types: tuple[str, ...] | None = None
    options: tuple[str, ...] | None = None
    rule: str | None = None
    required: bool = False
    group: str = GROUP_DATA
    tip: str | None = None
    extra: dict = field(default_factory=dict)

    def applies_to(self, obj_type: str) -> bool:
        return self.types is None or obj_type in self.types


FIELDS: list[FieldDef] = [
    # Основное: для всех типов
    FieldDef("address", "Адрес", "text", "basic", 10, rule="address", required=True, tip="Укажите адрес"),
    FieldDef("area", "Площадь, м²", "text", "basic", 8, rule="area", tip="Укажите площадь"),
    FieldDef("price", "Цена, ₽", "text", "basic", 10, rule="money", tip="Укажите цену"),
    FieldDef("cadastral", "Кадастровый номер", "text", "basic", 6, rule="cadastral", group=GROUP_DOCS,
             tip="Добавьте кадастровый номер"),
    # Основное: частная
    FieldDef("floors", "Этаж / этажность", "text", "basic", 4, types=("private",), rule="floors",
             tip="Укажите этаж и этажность"),
    # Основное: коммерческая
    FieldDef("premisesKind", "Вид помещения", "select", "basic", 5, types=("commercial",),
             options=("Офис", "Торговое", "Склад", "Свободного назначения"), tip="Выберите вид помещения"),
    FieldDef("power", "Электрическая мощность, кВт", "text", "basic", 4, types=("commercial",), rule="power",
             tip="Укажите электрическую мощность"),
    FieldDef("noi", "Доход в месяц (NOI), ₽", "text", "basic", 6, types=("commercial",), rule="money",
             tip="Укажите доход в месяц (NOI)"),
    # Основное: инвестиционная
    FieldDef("format", "Формат", "select", "basic", 5, types=("investment",),
             options=("Эко-отель / экопарк", "Строительство", "Перепродажа"), tip="Выберите формат"),
    FieldDef("stage", "Стадия", "select", "basic", 5, types=("investment",),
             options=("Проектирование", "Стройка", "Готово"), tip="Выберите стадию"),
    FieldDef("raise", "Сколько нужно привлечь, ₽ и на что", "textarea", "basic", 8, types=("investment",),
             rule="description", tip="Опишите, сколько и на что нужно привлечь"),
    # Юридическое
    FieldDef("owners", "Число собственников", "text", "legal", 4, types=("private",), rule="owners",
             tip="Укажите число собственников"),
    FieldDef("minors", "Есть несовершеннолетние собственники или прописанные", "checkbox", "legal", 0,
             types=("private",)),
    FieldDef("matcap", "Куплена с материнским капиталом или в ипотеку", "checkbox", "legal", 0,
             types=("private",)),
    FieldDef("tenants", "Арендаторы и договоры", "select", "legal", 7, types=("commercial",),
             options=("Есть арендатор, договор действует", "Свободно"), tip="Укажите договоры аренды"),
    FieldDef("tax", "Налогообложение собственника", "select", "legal", 5, types=("commercial",),
             options=("Юрлицо, НДС", "Юрлицо, без НДС", "Физлицо"), tip="Укажите налогообложение собственника"),
    FieldDef("management", "Модель управления", "select", "legal", 8, types=("investment",),
             options=("Договор управления с оператором", "Аренда с гарантированной выплатой",
                      "Франшиза / бренд-оператор", "Пул сдачи в аренду", "Собственное управление"),
             tip="Выберите модель управления"),
    # Документы и фото
    FieldDef("hasEgrn", "Есть выписка ЕГРН", "checkbox", "docs", 10, group=GROUP_DOCS, tip="Загрузите выписку ЕГРН"),
    FieldDef("photos", "Сколько фото готово", "text", "docs", 8, rule="photos", group=GROUP_PHOTOS,
             tip="Не меньше 8 фото", extra={"filled_min": 8}),
    # Скрытые поля: мастер их не показывает, а заполняет сам — координаты из выбранной подсказки
    # адреса (тогда геокодинг не нужен) и данные, подтянутые из ЕГРН по кадастровому номеру.
    FieldDef("lat", "Широта", "hidden", "basic", 0, rule="lat"),
    FieldDef("lng", "Долгота", "hidden", "basic", 0, rule="lng"),
    FieldDef("egrnArea", "Площадь по ЕГРН, м²", "hidden", "basic", 0, rule="area"),
    FieldDef("egrnAddress", "Адрес по ЕГРН", "hidden", "basic", 0),
    FieldDef("egrnPurpose", "Назначение по ЕГРН", "hidden", "basic", 0),
    FieldDef("egrnCost", "Кадастровая стоимость, ₽", "hidden", "basic", 0),
    FieldDef("egrnSource", "Источник данных ЕГРН", "hidden", "basic", 0),
]

FIELDS_BY_KEY = {f.key: f for f in FIELDS}

MIN_PHOTOS = 8


def fields_for(obj_type: str) -> list[FieldDef]:
    return [f for f in FIELDS if f.applies_to(obj_type)]


# --- правила ввода (как lib/validators.ts) ---

_LETTER = "A-Za-zА-Яа-яЁё"
_HAS_LETTER = re.compile(f"[{_LETTER}]")


def parse_number(value) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).replace(" ", "").replace(" ", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _integer(lo: int, hi: int, message: str):
    def check(v: str) -> str | None:
        return None if v.isdigit() and lo <= int(v) <= hi else message

    return check


def _floors(v: str) -> str | None:
    m = re.fullmatch(r"(\d{1,3})/(\d{1,3})", v)
    return None if m and 1 <= int(m.group(1)) <= int(m.group(2)) else "Формат: этаж/этажность, например 5/9"


RULES = {
    "address": lambda v: None if len(v) >= 5 and _HAS_LETTER.search(v) else "Укажите адрес: город, улицу и дом",
    "area": lambda v: None if (n := parse_number(v)) is not None and 0 < n < 1_000_000 else "Площадь — число больше нуля",
    "power": lambda v: None if (n := parse_number(v)) is not None and 0 < n <= 100_000 else "Мощность — число больше нуля",
    "money": lambda v: None if re.fullmatch(r"[\d ]+", v) and (parse_number(v) or 0) > 0 else "Сумма — число больше нуля",
    "cadastral": lambda v: None if re.fullmatch(r"\d{2}:\d{2}:\d{6,7}:\d+", v) else "Формат: 77:01:0001001:1234",
    "floors": _floors,
    "owners": _integer(1, 99, "Число собственников от 1 до 99"),
    "photos": _integer(0, 200, "Число фото от 0 до 200"),
    "description": lambda v: None if len(v) >= 10 else "Опишите подробнее, хотя бы 10 символов",
    "lat": lambda v: None if (n := parse_number(v)) is not None and 41 <= n <= 82 else "Широта вне России",
    "lng": lambda v: None if (n := parse_number(v)) is not None and (19 <= n <= 180 or -180 <= n <= -168) else "Долгота вне России",
}

_MAX_TEXT_LEN = {"textarea": 1000, "text": 200, "hidden": 300}


def normalize_values(obj_type: str, raw: dict) -> dict:
    """Оставляет только известные поля этого типа и приводит значения к виду, который хранит
    мастер: строки для текстовых полей и списков, bool для галочек. Неизвестные ключи
    выбрасываются молча — так старый черновик не ломается, если поле убрали из конфига."""
    out: dict = {}
    for f in fields_for(obj_type):
        if f.key not in raw:
            continue
        v = raw[f.key]
        if f.kind == "checkbox":
            out[f.key] = v is True or (isinstance(v, str) and v.lower() == "true")
        else:
            if isinstance(v, bool):
                continue
            s = str(v).strip()[: _MAX_TEXT_LEN.get(f.kind, 200)]
            if s:
                out[f.key] = s
    return out


def field_error(f: FieldDef, value) -> str | None:
    """Ошибка для заполненного значения (пустое — не ошибка, кроме обязательных полей)."""
    if f.kind == "checkbox":
        return None
    s = str(value).strip() if value is not None and not isinstance(value, bool) else ""
    if not s:
        return "Обязательное поле" if f.required else None
    if f.kind == "select" and f.options and s not in f.options:
        return "Выберите значение из списка"
    if f.rule:
        return RULES[f.rule](s)
    return None


def validate_values(obj_type: str, values: dict, *, full: bool) -> dict[str, str]:
    """full=True — проверка перед сохранением «на проверку» (все поля, включая обязательные).
    full=False — черновик: обязательность не требуется, но уже введённое значение должно быть
    корректным только при полной проверке (мастер сохраняет черновик без проверки, так же и тут)."""
    if not full:
        return {}
    errors = {}
    for f in fields_for(obj_type):
        err = field_error(f, values.get(f.key))
        if err:
            errors[f.key] = err
    return errors


def is_filled(f: FieldDef, value) -> bool:
    if field_error(f, value):
        return False
    if f.kind == "checkbox":
        return value is True
    if value is None or (isinstance(value, str) and not value.strip()):
        return False
    if "filled_min" in f.extra:
        n = parse_number(value)
        return n is not None and n >= f.extra["filled_min"]
    return True
