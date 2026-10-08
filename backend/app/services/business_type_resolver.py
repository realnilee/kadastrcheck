"""Распознавание произвольного (введённого пользователем) типа бизнеса в OSM-теги
и поисковый запрос 2ГИС — через локальную Ollama. Используется, когда пользователь
не выбрал готовый тип из справочника business_types.py, а ввёл свой текст
(например "зоомагазин" или "веганская кофейня").

Маленькие локальные модели (qwen2.5:7b и подобные) ненадёжны, если просить их
придумать OSM-теги "с нуля" — на практике возвращают дословную копию инструкции
вместо запроса или теги, вообще не похожие на тип бизнеса (сушибар -> cafe+bakery).
Поэтому вместо свободной генерации модель ВЫБИРАЕТ подходящие теги из закрытого
списка реально существующих OSM-тегов — так она не может промахнуться мимо
валидных значений, в худшем случае выберет не самые точные.

Результат — временный BusinessType с типовыми площадью/ремонтом, усреднёнными по
справочнику (Ollama для денежных цифр ненадёжна и не должна их придумывать).
"""

import json

import httpx

from .. import config
from ..business_types import BUSINESS_TYPES, BusinessType

AVG_TYPICAL_AREA_M2 = int(sum(bt.typical_area_m2 for bt in BUSINESS_TYPES.values()) / len(BUSINESS_TYPES))
AVG_FITOUT_COST_PER_M2 = int(sum(bt.fitout_cost_per_m2 for bt in BUSINESS_TYPES.values()) / len(BUSINESS_TYPES))

# Закрытый список тегов, из которых модель выбирает — объединение всех тегов справочника
# business_types.py плюс несколько часто нужных категорий, которых там нет.
ALLOWED_OSM_TAGS: list[tuple[str, str]] = sorted(
    {tag for bt in BUSINESS_TYPES.values() for tag in bt.osm_tags}
    | {
        ("shop", "pet"),
        ("shop", "bicycle"),
        ("shop", "electronics"),
        ("shop", "mobile_phone"),
        ("shop", "books"),
        ("shop", "florist"),
        ("shop", "toys"),
        ("shop", "furniture"),
        ("shop", "car_repair"),
        ("shop", "laundry"),
        ("shop", "dry_cleaning"),
        ("amenity", "veterinary"),
        ("amenity", "dentist"),
        ("amenity", "clinic"),
        ("amenity", "driving_school"),
        ("amenity", "nightclub"),
        ("amenity", "ice_cream"),
        ("leisure", "sauna"),
        ("craft", "tailor"),
        ("craft", "photographer"),
    }
)
_ALLOWED_TAGS_SET = set(ALLOWED_OSM_TAGS)
_ALLOWED_TAGS_TEXT = "\n".join(f'- {k}={v}' for k, v in ALLOWED_OSM_TAGS)

SYSTEM_PROMPT = f"""Тебе дан список реальных тегов OpenStreetMap:

{_ALLOWED_TAGS_TEXT}

Пользователь называет тип бизнеса. Выбери из списка выше от 1 до 4 тега, которыми в OSM
помечают заведения ИМЕННО этого типа (конкурентов). Не придумывай теги, которых нет в списке.

Ответь СТРОГО одной строкой JSON, без пояснений, в формате:
{{"gis2_query": "<короткий поисковый запрос на русском из 1-3 слов для этого типа бизнеса>", "osm_tags": [["key", "value"]]}}

Пример для "суши-бар":
{{"gis2_query": "суши бар", "osm_tags": [["amenity", "restaurant"], ["amenity", "fast_food"]]}}"""


class BusinessResolverError(Exception):
    pass


async def resolve_custom_business_type(label: str) -> BusinessType:
    label = label.strip()
    if not label:
        raise BusinessResolverError("Пустое название типа бизнеса")

    payload = {
        "model": config.OLLAMA_MODEL,
        "prompt": f'Тип бизнеса: "{label}"',
        "system": SYSTEM_PROMPT,
        "stream": False,
        "format": "json",
    }
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(f"{config.OLLAMA_HOST}/api/generate", json=payload)
        resp.raise_for_status()
        data = json.loads(resp.json().get("response", "{}"))
        raw_tags = [(str(k), str(v)) for k, v in data["osm_tags"]]
        tags = [t for t in raw_tags if t in _ALLOWED_TAGS_SET][:4]
        if not tags:
            raise ValueError(f"Ollama не вернула ни одного тега из разрешённого списка: {raw_tags}")
        gis2_query = str(data.get("gis2_query") or label).strip()
        if not gis2_query or len(gis2_query) > 60:
            gis2_query = label
    except Exception as e:
        detail = str(e) or type(e).__name__
        raise BusinessResolverError(f"Не удалось распознать тип бизнеса через Ollama: {detail}") from e

    # И сгенерированный запрос, и исходная фраза пользователя — чем пользователь уже
    # называет это заведение, обычно само по себе неплохой поисковый термин.
    gis2_queries = [gis2_query] if gis2_query == label else [gis2_query, label]

    return BusinessType(
        key="custom",
        label=label,
        gis2_queries=gis2_queries,
        osm_tags=tags,
        typical_area_m2=AVG_TYPICAL_AREA_M2,
        fitout_cost_per_m2=AVG_FITOUT_COST_PER_M2,
    )
