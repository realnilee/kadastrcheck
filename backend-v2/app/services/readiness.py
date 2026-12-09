"""Балл готовности к продаже (0–100) — детерминированно, по правилам, без LLM.

Разбивка повторяет экран отчёта из макета (frontend-v2/lib/mocks.ts, scoreBreakdown):
  Заполненность данных 20 · Документы 25 · Фото и материалы 15 · Юридическая чистота 20 · Локация 20.
К каждому недобранному баллу привязано улучшение с прибавкой — «добавьте выписку ЕГРН (+15)».
"""

import math
from dataclasses import dataclass, field

from .. import field_config as fc
from . import knowledge
from . import location as loc_svc

MAX_DATA, MAX_DOCS, MAX_PHOTOS, MAX_LEGAL, MAX_LOCATION = 20, 25, 15, 20, 20
EGRN_POINTS, CADASTRAL_POINTS = 15, 10
LOCATION_NEUTRAL = 10  # окружение ещё считается или Overpass не ответил — не штрафуем
ECO_LOCATION_FLOOR = 12  # для загородного экопарка городская инфраструктура рядом не обязательна
LEGAL_NO_DATA_CAP = 10  # юридический раздел не заполнен: подтвердить чистоту нечем

_LEGAL_KEYS = {
    "private": ("owners",),
    "commercial": ("tenants", "tax"),
    "investment": ("management",),
}


@dataclass
class Improvement:
    points: int
    title: str
    text: str


@dataclass
class Evaluation:
    score: int
    breakdown: list[tuple[str, int, int]]
    improvements: list[Improvement]
    pitfalls: list[knowledge.Entry]
    advantages: list[knowledge.Entry]
    walkability: float | None = None
    notes: list[str] = field(default_factory=list)


def _data_score(obj_type: str, values: dict) -> tuple[int, list[Improvement]]:
    scored = [f for f in fc.fields_for(obj_type) if f.group == fc.GROUP_DATA and f.weight > 0]
    total = sum(f.weight for f in scored)
    got_w = sum(f.weight for f in scored if fc.is_filled(f, values.get(f.key)))
    got = round(MAX_DATA * got_w / total) if total else MAX_DATA
    improvements = [
        Improvement(
            points=max(1, round(MAX_DATA * f.weight / total)),
            title=f.tip or f"Заполнить поле «{f.label}»",
            text="Чем полнее карточка, тем меньше вопросов до звонка и тем больше заявок.",
        )
        for f in scored
        if not fc.is_filled(f, values.get(f.key))
    ]
    return got, improvements


def _docs_score(values: dict) -> tuple[int, list[Improvement]]:
    got, improvements = 0, []
    if values.get("hasEgrn") is True:
        got += EGRN_POINTS
    else:
        improvements.append(Improvement(
            EGRN_POINTS, "Загрузить выписку ЕГРН",
            "Объявления с документами вызывают больше доверия: покупатель сразу видит, что с правами всё в порядке.",
        ))
    if fc.is_filled(fc.FIELDS_BY_KEY["cadastral"], values.get("cadastral")):
        got += CADASTRAL_POINTS
    else:
        improvements.append(Improvement(
            CADASTRAL_POINTS, "Добавить кадастровый номер",
            "По номеру покупатель сам проверит объект на публичной кадастровой карте.",
        ))
    return got, improvements


def _photos_score(values: dict) -> tuple[int, list[Improvement]]:
    n = fc.parse_number(values.get("photos"))
    n = int(n) if n is not None and n >= 0 else 0
    if n >= fc.MIN_PHOTOS:
        return MAX_PHOTOS, []
    got = math.floor(MAX_PHOTOS * n / fc.MIN_PHOTOS)
    need = fc.MIN_PHOTOS - n
    return got, [Improvement(
        MAX_PHOTOS - got,
        f"Добавить ещё {need} фото и планировку",
        f"Сейчас фото: {n}, комфортный минимум {fc.MIN_PHOTOS} — каждое помещение, вход, вид из окна.",
    )]


def _legal_score(obj_type: str, values: dict, pitfalls: list[knowledge.Entry]) -> tuple[int, list[Improvement]]:
    legal = [p for p in pitfalls if p.legal and p.penalty > 0]
    got = max(0, MAX_LEGAL - sum(p.penalty for p in legal))
    improvements = [
        Improvement(p.penalty, f"Снять риск: {p.title[0].lower()}{p.title[1:]}", p.how or p.text) for p in legal
    ]
    keys = _LEGAL_KEYS.get(obj_type, ())
    if keys and not any(fc.is_filled(fc.FIELDS_BY_KEY[k], values.get(k)) for k in keys) and got > LEGAL_NO_DATA_CAP:
        improvements.append(Improvement(
            got - LEGAL_NO_DATA_CAP, "Заполнить юридический раздел",
            "Без сведений о собственниках и договорах система не может подтвердить юридическую чистоту объекта.",
        ))
        got = LEGAL_NO_DATA_CAP
    return got, improvements


def _location_score(obj_type: str, values: dict, location: dict | None, status: str) -> tuple[int, list[Improvement], float | None]:
    eco = obj_type == "investment" and values.get("format") == "Эко-отель / экопарк"
    if status == "not_found":
        return 0, [Improvement(
            MAX_LOCATION, "Уточнить адрес",
            "Адрес не нашёлся на карте, поэтому окружение объекта не оценено. Укажите город, улицу и дом.",
        )], None
    if status != "ok" or not location:
        return LOCATION_NEUTRAL, [], None
    walk = loc_svc.walkability(location)
    got = min(MAX_LOCATION, round(walk * 2))
    if eco:
        got = max(got, ECO_LOCATION_FLOOR)
    return got, [], walk


def evaluate(obj_type: str, values: dict, location: dict | None = None, location_status: str = "none") -> Evaluation:
    entries = knowledge.select(obj_type, values)
    pitfalls = [e for e in entries if e.kind == "pitfall"]
    advantages = [e for e in entries if e.kind == "advantage"]

    data, imp_data = _data_score(obj_type, values)
    docs, imp_docs = _docs_score(values)
    photos, imp_photos = _photos_score(values)
    legal, imp_legal = _legal_score(obj_type, values, pitfalls)
    loc, imp_loc, walk = _location_score(obj_type, values, location, location_status)

    breakdown = [
        ("Заполненность данных", data, MAX_DATA),
        ("Документы", docs, MAX_DOCS),
        ("Фото и материалы", photos, MAX_PHOTOS),
        ("Юридическая чистота", legal, MAX_LEGAL),
        ("Локация", loc, MAX_LOCATION),
    ]
    improvements = sorted(
        imp_docs + imp_photos + imp_legal + imp_loc + imp_data, key=lambda i: i.points, reverse=True
    )
    return Evaluation(
        score=sum(got for _, got, _ in breakdown),
        breakdown=breakdown,
        improvements=improvements,
        pitfalls=pitfalls,
        advantages=advantages,
        walkability=walk,
    )


def level(score: int) -> str:
    """Как readinessLevel() во frontend-v2/lib/types.ts."""
    if score >= 80:
        return "good"
    if score >= 40:
        return "gaps"
    return "bad"
