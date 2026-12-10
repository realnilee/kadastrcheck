"""Показатели экрана «Мои объекты». Дельты и проценты считает бэкенд (вопрос 2 из контракта):
текущий период сравнивается с предыдущим такой же длины."""

import time
from datetime import datetime, timedelta

from .. import db, schemas
from . import formatting as fmt
from . import readiness
from .report import readiness_score

PERIODS = {"7d": 7, "30d": 30, "3m": 90}
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
# График «Заявки по дням»: последние CHART_DAYS календарных дней по Москве, последний столбец — сегодня
CHART_DAYS = 14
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
    """Карточки подписаны во фронтенде фиксированно («Заявок за неделю», «к прошлой неделе»,
    «за месяц»), поэтому считаются за свои окна независимо от period; period управляет только
    источниками заявок («последние 30 дней» и т.п.); график «Заявки по дням» — всегда последние
    CHART_DAYS дней."""
    now = now or time.time()
    week, month = 7 * 86400, 30 * 86400
    days = PERIODS.get(period, 7)
    chart_start = now - days * 86400

    objects = db.list_objects(user_id)
    leads = db.list_leads(user_id)
    scores = [readiness_score(o) for o in objects]

    this_week = [l for l in leads if l["created_at"] >= now - week]
    prev_week = [l for l in leads if now - 2 * week <= l["created_at"] < now - week]
    in_chart = [l for l in leads if l["created_at"] >= chart_start]

    today = datetime.fromtimestamp(now, fmt.MSK).date()
    chart_days = [today - timedelta(days=CHART_DAYS - 1 - i) for i in range(CHART_DAYS)]
    index = {day: i for i, day in enumerate(chart_days)}
    by_day = [0] * CHART_DAYS
    for l in leads:
        i = index.get(datetime.fromtimestamp(l["created_at"], fmt.MSK).date())
        if i is not None:
            by_day[i] += 1
    # Подпись: число месяца; у понедельника — ещё и день недели, чтобы читались недели
    day_labels = [f"{WEEKDAYS[d.weekday()]} {d.day}" if d.weekday() == 0 else str(d.day) for d in chart_days]

    source_counts = {key: 0 for key in SOURCE_META}
    for l in in_chart:
        source_counts[l["source"] if l["source"] in source_counts else "page"] += 1
    shares = _shares(source_counts)

    views = db.count_views(user_id, now - week, now + 1)
    views_prev = db.count_views(user_id, now - 2 * week, now - week)

    return schemas.Dashboard(
        objects_in_work=len(objects),
        objects_delta=f"+{sum(1 for o in objects if o['created_at'] >= now - month)}",
        leads_week=len(this_week),
        leads_delta=_delta_percent(len(this_week), len(prev_week)),
        avg_readiness=round(sum(scores) / len(scores)) if scores else 0,
        gaps_count=sum(1 for s in scores if readiness.level(s) == "gaps"),
        views=views,
        views_delta=_delta_percent(views, views_prev),
        leads_by_day=schemas.LeadsByDay(labels=day_labels, values=by_day, hot_index=CHART_DAYS - 1),
        sources=[
            schemas.LeadSourceShare(label=SOURCE_META[k][0], share=s, color=SOURCE_META[k][1])
            for k, s in zip(source_counts, shares)
        ],
        sources_total=len(in_chart),
        new_leads=sum(1 for l in leads if l["status"] == "new"),
    )
