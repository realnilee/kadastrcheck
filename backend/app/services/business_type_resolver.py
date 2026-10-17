"""Распознавание произвольного (введённого пользователем) типа бизнеса в OSM-теги
и категории Overture Maps — через LLM-провайдер (см. llm_provider.py: Ollama локально
или Anthropic в хостинг-развёртывании). Используется, когда пользователь не выбрал
готовый тип из справочника business_types.py, а ввёл свой текст (например
"зоомагазин" или "веганская кофейня").

Маленькие локальные модели (qwen2.5:7b и подобные) ненадёжны, если просить их
придумать теги/категории "с нуля" — на практике возвращают дословную копию инструкции
вместо запроса или теги, вообще не похожие на тип бизнеса (сушибар -> cafe+bakery).
Поэтому вместо свободной генерации модель ВЫБИРАЕТ подходящие значения из закрытых
списков реально существующих OSM-тегов и категорий Overture Maps — так она не может
промахнуться мимо валидных значений, в худшем случае выберет не самые точные. Та же
осторожность оправдана и для более крупных моделей (Claude) — ограничение не снимаем.

Результат — временный BusinessType с типовыми площадью/ремонтом, усреднёнными по
справочнику (модель для денежных цифр ненадёжна и не должна их придумывать).
"""

import json

from ..business_types import BUSINESS_TYPES, BusinessType
from . import llm_provider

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

# Закрытый список значений basic_category Overture Maps (см. overture_client.py) —
# объединение всех overture_categories справочника business_types.py плюс категории,
# реально встретившиеся в двух живых тестовых выборках (центр Москвы и спальный район,
# 2026-10) и подходящие под "конкурента" конкретному бизнесу, а не общий ландшафт
# (намеренно исключены historic_site/monument/park/library и т.п. — это не бизнесы).
ALLOWED_OVERTURE_CATEGORIES: list[str] = sorted(
    {c for bt in BUSINESS_TYPES.values() for c in bt.overture_categories}
    | {
        "animal_or_pet_service",
        "automotive_service",
        "electronics_store",
        "books_music_and_video_store",
        "flowers_and_gifts_store",
        "arts_crafts_and_hobby_store",
        "hardware_home_and_garden_store",
        "laundry_service",
        "dental_clinic",
        "pediatric_clinic",
        "primary_care_or_general_clinic",
        "vision_or_eye_care_clinic",
        "nightlife_venue",
        "dance_club",
        "musical_instrument_and_pro_audio_store",
        "specialty_store",
        "second_hand_store",
        "department_store",
        "sporting_goods_store",
    }
)
_ALLOWED_CATEGORIES_SET = set(ALLOWED_OVERTURE_CATEGORIES)
_ALLOWED_CATEGORIES_TEXT = ", ".join(ALLOWED_OVERTURE_CATEGORIES)

SYSTEM_PROMPT = f"""Тебе дан список реальных тегов OpenStreetMap:

{_ALLOWED_TAGS_TEXT}

И список реальных категорий Overture Maps:
{_ALLOWED_CATEGORIES_TEXT}

Пользователь называет тип бизнеса. Выбери из списка тегов OSM от 1 до 4 тега, которыми
в OSM помечают заведения ИМЕННО этого типа (конкурентов), и из списка категорий Overture
от 1 до 2 категории. Не придумывай значения, которых нет в списках — если точного
соответствия нет, выбери ближайшее по смыслу.

Ответь СТРОГО одной строкой JSON, без пояснений, в формате:
{{"osm_tags": [["key", "value"]], "overture_categories": ["category"]}}

Пример для "суши-бар":
{{"osm_tags": [["amenity", "restaurant"], ["amenity", "fast_food"]], "overture_categories": ["restaurant", "fast_food_restaurant"]}}"""


class BusinessResolverError(Exception):
    pass


async def resolve_custom_business_type(label: str) -> BusinessType:
    label = label.strip()
    if not label:
        raise BusinessResolverError("Пустое название типа бизнеса")

    try:
        raw_response = await llm_provider.generate_json(SYSTEM_PROMPT, f'Тип бизнеса: "{label}"', timeout=60)
        data = json.loads(raw_response)
        raw_tags = [(str(k), str(v)) for k, v in data["osm_tags"]]
        tags = [t for t in raw_tags if t in _ALLOWED_TAGS_SET][:4]
        if not tags:
            raise ValueError(f"Ollama не вернула ни одного тега из разрешённого списка: {raw_tags}")
        raw_categories = [str(c) for c in data.get("overture_categories") or []]
        categories = [c for c in raw_categories if c in _ALLOWED_CATEGORIES_SET][:2]
    except Exception as e:
        detail = str(e) or type(e).__name__
        raise BusinessResolverError(f"Не удалось распознать тип бизнеса через Ollama: {detail}") from e

    return BusinessType(
        key="custom",
        label=label,
        osm_tags=tags,
        overture_categories=categories,
        typical_area_m2=AVG_TYPICAL_AREA_M2,
        fitout_cost_per_m2=AVG_FITOUT_COST_PER_M2,
    )
