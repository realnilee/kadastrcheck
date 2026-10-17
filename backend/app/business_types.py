"""Справочник типов бизнеса: как искать конкурентов в Overture Maps/OSM и типовые
параметры для оценки стартовых расходов. Список намеренно ограничен на старте —
каждую категорию нужно осмысленно замаппить на категории Overture Maps и теги OSM.

2ГИС/Яндекс.Карты сознательно не используются (платный доступ для автоматизированных
запросов — см. комментарий в analysis_service.py._competitor_points) — справочник
поэтому не хранит поисковые термины для них.

overture_categories — значения поля basic_category в Overture Maps Places (см.
services/overture_client.py). Для coffee/restaurant/pharmacy/fitness/grocery/
beauty_salon/clothing подтверждены живыми запросами (две реальные точки в Москве,
2026-10) — реально встречались в ответе. Для bakery — НЕ подтверждено живым запросом
(не попалась в тестовой выборке), категория добавлена по общему смыслу таксономии
Overture; если окажется неверной, просто не даёт результатов и ничего не ломает
(OSM в цепочке подхватит, см. analysis_service.py).
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class BusinessType:
    key: str
    label: str
    osm_tags: list[tuple[str, str]]
    typical_area_m2: int
    fitout_cost_per_m2: int  # ориентировочные расходы на ремонт/оснащение, руб/м2
    overture_categories: list[str] = field(default_factory=list)


BUSINESS_TYPES: dict[str, BusinessType] = {
    bt.key: bt
    for bt in [
        BusinessType(
            key="coffee",
            label="Кофейня",
            osm_tags=[
                ("amenity", "cafe"),
                ("shop", "coffee"),
                ("cuisine", "coffee_shop"),
                ("amenity", "fast_food"),
            ],
            overture_categories=["coffee_shop", "cafe"],
            typical_area_m2=60,
            fitout_cost_per_m2=40000,
        ),
        BusinessType(
            key="restaurant",
            label="Ресторан / кафе",
            osm_tags=[
                ("amenity", "restaurant"),
                ("amenity", "cafe"),
                ("amenity", "fast_food"),
                ("amenity", "bar"),
                ("amenity", "pub"),
                ("amenity", "food_court"),
            ],
            overture_categories=["restaurant", "fast_food_restaurant", "casual_eatery", "bar", "food_and_drink"],
            typical_area_m2=150,
            fitout_cost_per_m2=70000,
        ),
        BusinessType(
            key="pharmacy",
            label="Аптека",
            osm_tags=[("amenity", "pharmacy"), ("shop", "chemist")],
            overture_categories=["pharmacy_and_drug_store"],
            typical_area_m2=50,
            fitout_cost_per_m2=35000,
        ),
        BusinessType(
            key="fitness",
            label="Фитнес-клуб",
            # Раньше был ("shop", "sports") — это магазин СПОРТТОВАРОВ (розница), а не
            # фитнес-зал/абонемент, т.е. не реальный конкурент. Завышал competitors_count
            # и занижал competition_score для точек рядом с любым спортивным магазином.
            osm_tags=[
                ("leisure", "fitness_centre"),
                ("leisure", "sports_centre"),
                ("sport", "fitness"),
            ],
            overture_categories=["gym", "sport_or_fitness_facility", "fitness_studio", "sport_or_recreation_club"],
            typical_area_m2=350,
            fitout_cost_per_m2=50000,
        ),
        BusinessType(
            key="grocery",
            label="Продуктовый магазин",
            osm_tags=[
                ("shop", "supermarket"),
                ("shop", "convenience"),
                ("shop", "grocery"),
                ("shop", "greengrocer"),
                ("shop", "general"),
            ],
            overture_categories=["food_and_beverage_store", "convenience_store", "discount_store"],
            typical_area_m2=150,
            fitout_cost_per_m2=45000,
        ),
        BusinessType(
            key="beauty_salon",
            label="Салон красоты",
            osm_tags=[
                ("shop", "hairdresser"),
                ("shop", "beauty"),
                ("shop", "cosmetics"),
                ("shop", "nails"),
                ("amenity", "spa"),
            ],
            overture_categories=["personal_or_beauty_service", "personal_care_and_beauty_store", "wellness_service"],
            typical_area_m2=70,
            fitout_cost_per_m2=60000,
        ),
        BusinessType(
            key="bakery",
            label="Пекарня",
            osm_tags=[("shop", "bakery"), ("shop", "pastry"), ("shop", "confectionery")],
            # Не подтверждено живым запросом (см. docstring модуля) — best-effort.
            overture_categories=["bakery"],
            typical_area_m2=60,
            fitout_cost_per_m2=45000,
        ),
        BusinessType(
            key="clothing",
            label="Магазин одежды",
            osm_tags=[
                ("shop", "clothes"),
                ("shop", "shoes"),
                ("shop", "boutique"),
                ("shop", "fashion"),
            ],
            overture_categories=["fashion_and_apparel_store"],
            typical_area_m2=90,
            fitout_cost_per_m2=50000,
        ),
    ]
}

# Сопутствующая инфраструктура вокруг точки (не конкуренты, а контекст пешеходного
# трафика) — если для КОНКРЕТНОГО типа бизнеса здесь оказывается тот же тег, что и
# в его собственных osm_tags (например shop=supermarket для типа "grocery"), эти
# точки отфильтровываются из infra как дубликаты конкурентов, см. _exclude_duplicates
# в analysis_service.py — специально держать списки непересекающимися не нужно.
INFRA_OSM_TAGS: list[tuple[str, str]] = [
    ("amenity", "school"),
    ("amenity", "kindergarten"),
    ("shop", "supermarket"),
    ("amenity", "bank"),
    ("shop", "mall"),
    ("amenity", "hospital"),
    ("amenity", "cinema"),
]
# Подтверждено живыми запросами (см. docstring про overture_categories выше).
INFRA_OVERTURE_CATEGORIES: list[str] = [
    "food_and_beverage_store",
    "bank_or_credit_union",
    "shopping_mall",
    "hospital",
    "movie_theater",
    "college_university",
]

OFFICE_OSM_TAGS: list[tuple[str, str]] = [
    ("office", "*"),
    ("building", "office"),
]
