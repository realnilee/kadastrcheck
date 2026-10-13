"""Генерация аналитического резюме локации через провайдер LLM (см. llm_provider.py)."""

from . import llm_provider

SYSTEM_PROMPT = """Ты — аналитик коммерческой недвижимости, который помогает предпринимателям
выбирать локации для офлайн-бизнеса. Тебе даны посчитанные метрики по конкретной точке
на карте и радиусу вокруг неё. Напиши понятное резюме на русском языке со следующей структурой:

1. Клиентский поток — что говорят цифры о потенциальном потоке (жители + офисы + транспорт).
2. Конкуренция — насколько плотно и что это значит для нового бизнеса.
3. Стоимость запуска — интерпретация аренды и ориентировочных расходов.
4. Плюсы локации.
5. Минусы и риски.
6. На что обратить внимание перед решением.

Пиши кратко и по делу, без воды, используй конкретные цифры из данных. Если данные неполные
(например, нет ключа 2ГИС и используется OSM), упомяни, что оценка приблизительная.

Если в данных указаны рейтинги/отзывы конкретных конкурентов — упомяни самых заметных по имени,
это ценная информация для предпринимателя. Но НИКОГДА не придумывай выручку, прибыль или другие
финансовые показатели конкурентов — такие данные не публикуются нигде и не входят в исходные
данные; если пользователь спрашивает о них в резюме, явно напиши, что этой информации нет."""


COMPARISON_SYSTEM_PROMPT = """Ты — аналитик коммерческой недвижимости. Тебе даны несколько
локаций-кандидатов для одного и того же бизнеса, уже проанализированных по отдельности
(метрики, итоговый балл, нарушенные ограничения, если задан профиль скоринга).

Напиши короткое сравнительное резюме на русском языке:

1. Какая точка (или точки) выглядит предпочтительнее и почему — опирайся на конкретные
   цифры и балл, а не только на звание "лучшая по баллу".
2. Если у лидера по баллу есть нарушенные ограничения — явно скажи об этом, не замалчивай.
3. Главные компромиссы между точками (например: одна дешевле, но дальше от транспорта).
4. Итоговая рекомендация: что выбрать и с какой оговоркой, если она есть.

Пиши кратко и по делу, без воды. Никогда не придумывай финансовые показатели (выручку,
прибыль) — их нет в данных ни у одной локации."""


async def generate_summary(context: dict) -> str:
    prompt = _build_prompt(context)
    return await llm_provider.generate_text(SYSTEM_PROMPT, prompt, timeout=180)


async def generate_comparison_summary(business_label: str, points: list[dict]) -> str:
    """points — список {label, metrics (dict), overall_score, violations} для точек
    со статусом done. Сравнительная сводка по всем сразу, отдельно от резюме каждой точки."""
    lines = []
    for p in points:
        m = p["metrics"]
        violations_line = f", нарушения: {'; '.join(p['violations'])}" if p["violations"] else ""
        score_line = f", балл {p['overall_score']:.1f}/100" if p["overall_score"] is not None else ""
        lines.append(
            f"- {p['label']}: население {m['population_estimate']}, конкурентов {m['competitors_count']}, "
            f"аренда {m['rent_per_m2_month']:.0f} ₽/м², расходы на запуск {m['estimated_startup_cost']:.0f} ₽"
            f"{score_line}{violations_line}"
        )
    prompt = f"Тип бизнеса: {business_label}.\n\nСравниваемые точки:\n" + "\n".join(lines)
    return await llm_provider.generate_text(COMPARISON_SYSTEM_PROMPT, prompt, timeout=180)


def _build_prompt(ctx: dict) -> str:
    cadastre_line = ""
    if ctx.get("cadastral_objects_count") is not None:
        cadastre_line = (
            f"- Данные ЕГРН (НСПД): найдено {ctx['cadastral_objects_count']} объектов, "
            f"суммарная заявленная площадь {ctx.get('cadastral_total_declared_area_m2') or 0:.0f} м²\n"
        )

    top_competitors = ctx.get("top_competitors") or []
    competitors_line = ""
    if top_competitors:
        lines = "\n".join(
            f"  - {c['name']}: рейтинг {c.get('rating', '?')}★, {c.get('review_count', 0)} отзывов"
            for c in top_competitors
        )
        competitors_line = f"\nСамые заметные конкуренты поблизости (по числу отзывов в 2ГИС):\n{lines}\n"

    return f"""Данные по локации (координаты {ctx['lat']:.5f}, {ctx['lng']:.5f}, радиус {ctx['radius_m']} м),
тип бизнеса: {ctx['business_label']}.

- Оценка населения в радиусе: {ctx['population_estimate']} чел. ({ctx['residential_buildings_count']} жилых зданий)
{cadastre_line}
- Офисные здания: {ctx['office_buildings_count']} (оценка офисной аудитории: {ctx['office_audience_estimate']} чел.)
- Конкуренты того же типа: {ctx['competitors_count']} (плотность {ctx['competitors_density_per_km2']:.1f} на км²)
{competitors_line}
- Сопутствующая инфраструктура рядом: {ctx['infra_points_count']} точек
- Остановки транспорта в радиусе: {ctx['transit_stops_count']}
- Плотность дорожно-пешеходной сети: {ctx['road_length_m']:.0f} м в радиусе
- Аренда: {ctx['rent_per_m2_month']:.0f} руб/м²/мес (источник: {ctx['rent_source']})
- Площадь помещения: {ctx['typical_area_m2']:.0f} м² ({"введена пользователем" if ctx.get('area_source') == 'user_provided' else "типичная для этого бизнеса, не введена пользователем"})
- Отделка помещения: {"уже есть, ремонт не нужен" if ctx.get('has_renovation') else "нет, потребуется ремонт с нуля"}
- Ориентировочная аренда в месяц: {ctx['estimated_monthly_rent']:.0f} руб
- Ориентировочные расходы на запуск (ремонт/оснащение): {ctx['estimated_startup_cost']:.0f} руб

Скоры (0-100): поток {ctx['footfall_score']}, низкая конкуренция {ctx['competition_score']},
доступность {ctx['accessibility_score']}, доступность по цене {ctx['affordability_score']}.

Источник данных о точках: {ctx['data_source_note']}.

Напиши структурированное резюме по этой локации."""
