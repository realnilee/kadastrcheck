"""Загрузка базы знаний (app/knowledge/*.yaml) и выбор записей, подходящих объекту.

Код только выбирает записи по условиям и подставляет значения полей в текст — ни одной
нормы или факта здесь не сочиняется. Формат записи описан в app/knowledge/README.md.
"""

import time
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

import yaml

from .. import config
from ..field_config import parse_number
from . import formatting as fmt

_FILE_TYPES = {
    "common": ("private", "commercial", "investment"),
    "private": ("private",),
    "commercial": ("commercial",),
    "investment": ("investment",),
    "hotel_management": ("investment",),
}
_DEFAULT_PENALTY = {"bad": 8, "warn": 3}
STALE_AFTER_DAYS = 180
_REQUIRED = ("id", "kind", "title", "text", "checked_at")
_OPS = {"eq", "in", "not_in", "lt", "gte", "empty"}


class KnowledgeError(Exception):
    pass


@dataclass(frozen=True)
class Entry:
    id: str
    kind: str  # pitfall | advantage
    types: tuple[str, ...]
    when: dict
    title: str
    text: str
    severity: str | None
    badge: str | None
    penalty: int
    how: str | None
    public: str | None
    source: str | None
    legal: bool
    checked_at: date
    legal_checked: bool

    @property
    def is_stale(self) -> bool:
        return (date.fromtimestamp(time.time()) - self.checked_at).days > STALE_AFTER_DAYS


def _parse_entry(raw: dict, file_types: tuple[str, ...]) -> Entry:
    for key in _REQUIRED:
        if not raw.get(key):
            raise KnowledgeError(f"Запись {raw.get('id', '?')}: нет поля {key}")
    kind = raw["kind"]
    if kind not in ("pitfall", "advantage"):
        raise KnowledgeError(f"Запись {raw['id']}: kind должен быть pitfall или advantage")
    severity = raw.get("severity")
    if kind == "pitfall" and severity not in ("bad", "warn"):
        raise KnowledgeError(f"Запись {raw['id']}: у подводного камня severity bad или warn")
    when = raw.get("when") or {}
    for field_key, cond in when.items():
        if isinstance(cond, dict) and not set(cond) <= _OPS:
            raise KnowledgeError(f"Запись {raw['id']}: неизвестное условие {cond} для {field_key}")
    checked = raw["checked_at"]
    if not isinstance(checked, date):
        checked = date.fromisoformat(str(checked))
    return Entry(
        id=raw["id"],
        kind=kind,
        types=tuple(raw.get("types") or file_types),
        when=when,
        title=str(raw["title"]),
        text=str(raw["text"]),
        severity=severity,
        badge=raw.get("badge"),
        penalty=int(raw["penalty"]) if raw.get("penalty") is not None else _DEFAULT_PENALTY.get(severity, 0),
        how=raw.get("how"),
        public=raw.get("public"),
        source=raw.get("source"),
        legal=bool(raw.get("legal", False)),
        checked_at=checked,
        legal_checked=bool(raw.get("legal_checked", False)),
    )


@lru_cache(maxsize=1)
def load() -> tuple[Entry, ...]:
    entries: list[Entry] = []
    seen: set[str] = set()
    for name, file_types in _FILE_TYPES.items():
        path = config.KNOWLEDGE_DIR / f"{name}.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        for raw in data:
            entry = _parse_entry(raw, file_types)
            if entry.id in seen:
                raise KnowledgeError(f"Повторяется id записи: {entry.id}")
            seen.add(entry.id)
            entries.append(entry)
    return tuple(entries)


def _is_empty(v) -> bool:
    return v is None or v is False or (isinstance(v, str) and not v.strip())


def _matches(cond, value) -> bool:
    if isinstance(cond, bool):
        return (value is True) == cond
    if not isinstance(cond, dict):
        return value == cond
    for op, arg in cond.items():
        if op == "empty":
            if _is_empty(value) != bool(arg):
                return False
        elif op == "eq":
            num = parse_number(value) if isinstance(arg, (int, float)) else None
            if (num if num is not None else value) != arg:
                return False
        elif op == "in":
            if value not in arg:
                return False
        elif op == "not_in":
            if value in arg:
                return False
        elif op in ("lt", "gte"):
            num = parse_number(value)
            if num is None:
                return False  # нет значения — не можем утверждать ни «меньше», ни «больше»
            if op == "lt" and not num < arg:
                return False
            if op == "gte" and not num >= arg:
                return False
    return True


def matches(entry: Entry, obj_type: str, values: dict) -> bool:
    if obj_type not in entry.types:
        return False
    return all(_matches(cond, values.get(key)) for key, cond in entry.when.items())


def select(obj_type: str, values: dict) -> list[Entry]:
    return [e for e in load() if matches(e, obj_type, values)]


class _Blank(dict):
    def __missing__(self, key):
        return ""


def placeholders(values: dict) -> dict:
    out = _Blank()
    area = parse_number(values.get("area"))
    power = parse_number(values.get("power"))
    price = parse_number(values.get("price"))
    noi = parse_number(values.get("noi"))
    if area:
        out["area"] = fmt.number(area)
    if power:
        out["power"] = fmt.number(power)
    if price:
        out["price_label"] = fmt.money(price)
    if noi:
        out["noi_label"] = fmt.money(noi)
        out["noi_sentence"] = f": {fmt.money(noi)} в месяц по данным собственника."
    else:
        out["noi_sentence"] = "."
    return out


def render(text: str, values: dict) -> str:
    return text.format_map(placeholders(values))


def source_label(entry: Entry) -> str | None:
    if not entry.source:
        return None
    label = f"{entry.source}; сверено {entry.checked_at:%d.%m.%Y}"
    if entry.is_stale:
        label += " — давно не проверялось, сверьте с актуальной редакцией"
    return label
