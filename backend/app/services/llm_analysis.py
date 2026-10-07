"""Генерация аналитического резюме локации через локальную модель Ollama."""

import httpx

from .. import config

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


class OllamaError(Exception):
    pass


async def generate_summary(context: dict) -> str:
    prompt = _build_prompt(context)
    payload = {
        "model": config.OLLAMA_MODEL,
        "prompt": prompt,
        "system": SYSTEM_PROMPT,
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            resp = await client.post(f"{config.OLLAMA_HOST}/api/generate", json=payload)
    except httpx.HTTPError as e:
        detail = str(e) or type(e).__name__
        raise OllamaError(f"Не удалось связаться с Ollama ({config.OLLAMA_HOST}): {detail}") from e

    if resp.status_code != 200:
        raise OllamaError(f"Ollama вернула статус {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    return data.get("response", "").strip()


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
