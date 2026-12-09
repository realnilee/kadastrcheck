"""Показатели экрана «Мои объекты». Дельты и проценты считает бэкенд (вопрос 2 из контракта):
текущий период сравнивается с предыдущим такой же длины."""

import time
from datetime import datetime

from .. import db, schemas
from . import formatting as fmt
from . import readiness
from .report import readiness_score

PERIODS = {"7d": 7, "30d": 30, "3m": 90}
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
SOURCE_META = {
    "page": ("Страница", "#2b7bbf"),
    "telegram": ("Telegram", "#9cc9e8"),
    "social": ("Соцсети", "#f6d9bd"),
    "link": ("Ссылка", "#3b4350"),
}


def _delta_percent(current: int, previous: int) -> str:
    if previous == 0:
        return f"+{current}" if current else "0"
    change = round(100 * (current - previous) / previous)
    if change == 0:
        return "0%"
    return f"{'↑' if change > 0 else '↓'} {abs(change)}%"


def _shares(counts: dict[str, int]) -> list[int]:
    """Проценты, которые в сумме дают ровно 100 (метод наибольшего остатка)."""
    total = sum(counts.values())
    if not total:
        return [0] * len(counts)
    raw = [100 * c / total for c in counts.values()]
    floors = [int(r) for r in raw]
    rest = 100 - sum(floors)
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - floors[i], reverse=True)[:rest]:
        floors[i] += 1
    return floors


def build(user_id: int, period: str = "7d", now: float | None = None) -> schemas.Dashboard:
    now = now or time.time()
    days = PERIODS.get(period, 7)
    start = now - days * 86400
    prev_start = start - days * 86400

    objects = db.list_objects(user_id)
    leads = db.list_leads(user_id)

    scores = [readiness_score(o) for o in objects]
    in_period = [l for l in leads if l["created_at"] >= start]
    in_prev = [l for l in leads if prev_start <= l["created_at"] < start]

    by_weekday = [0] * 7
    for l in in_period:
        by_weekday[datetime.fromtimestamp(l["created_at"], fmt.MSK).weekday()] += 1
    hot = max(range(7), key=lambda i: by_weekday[i]) if any(by_weekday) else 0

    source_counts = {key: 0 for key in SOURCE_META}
    for l in in_period:
        source_counts[l["source"] if l["source"] in source_counts else "page"] += 1
    shares = _shares(source_counts)

    views = db.count_views(user_id, start, now + 1)
    views_prev = db.count_views(user_id, prev_start, start)

    return schemas.Dashboard(
        objects_in_work=len(objects),
        objects_delta=f"+{sum(1 for o in objects if o['created_at'] >= start)}",
        leads_week=len(in_period),
        leads_delta=_delta_percent(len(in_period), len(in_prev)),
        avg_readiness=round(sum(scores) / len(scores)) if scores else 0,
        gaps_count=sum(1 for s in scores if readiness.level(s) == "gaps"),
        views=views,
        views_delta=_delta_percent(views, views_prev),
        leads_by_day=schemas.LeadsByDay(labels=WEEKDAYS, values=by_weekday, hot_index=hot),
        sources=[
            schemas.LeadSourceShare(label=SOURCE_META[k][0], share=s, color=SOURCE_META[k][1])
            for k, s in zip(source_counts, shares)
        ],
        sources_total=len(in_period),
        new_leads=sum(1 for l in leads if l["status"] == "new"),
    )
