"""Справочник типов бизнеса: как искать конкурентов в 2ГИС/OSM и типовые параметры
для оценки стартовых расходов. Список намеренно ограничен на старте — каждую
категорию нужно осмысленно замаппить на поисковые запросы 2ГИС и теги OSM.

gis2_queries — НЕСКОЛЬКО поисковых терминов, не один. 2ГИС ищет по точному текстовому
совпадению названия/рубрики, поэтому один узкий термин вроде "ресторан" пропускает
пиццерии/кофейни/фастфуд рядом (проверено на практике: "ресторан" у метро Бабушкинская
нашёл 3 места, а "фастфуд" отдельно — 17). Запросы объединяются и дедуплицируются по id.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BusinessType:
    key: str
    label: str
    gis2_queries: list[str]
    osm_tags: list[tuple[str, str]]
    typical_area_m2: int
    fitout_cost_per_m2: int  # ориентировочные расходы на ремонт/оснащение, руб/м2


BUSINESS_TYPES: dict[str, BusinessType] = {
    bt.key: bt
    for bt in [
        BusinessType(
            key="coffee",
            label="Кофейня",
            gis2_queries=["кофейня", "кофе с собой"],
            osm_tags=[
                ("amenity", "cafe"),
                ("shop", "coffee"),
                ("cuisine", "coffee_shop"),
                ("amenity", "fast_food"),
            ],
            typical_area_m2=60,
            fitout_cost_per_m2=40000,
        ),
        BusinessType(
            key="restaurant",
            label="Ресторан / кафе",
            gis2_queries=["ресторан", "кафе", "фастфуд", "пиццерия", "бар"],
            osm_tags=[
                ("amenity", "restaurant"),
                ("amenity", "cafe"),
                ("amenity", "fast_food"),
                ("amenity", "bar"),
                ("amenity", "pub"),
                ("amenity", "food_court"),
            ],
            typical_area_m2=150,
            fitout_cost_per_m2=70000,
        ),
        BusinessType(
            key="pharmacy",
            label="Аптека",
            gis2_queries=["аптека"],
            osm_tags=[("amenity", "pharmacy"), ("shop", "chemist")],
            typical_area_m2=50,
            fitout_cost_per_m2=35000,
        ),
        BusinessType(
            key="fitness",
            label="Фитнес-клуб",
            gis2_queries=["фитнес клуб", "тренажерный зал", "спортивный клуб"],
            osm_tags=[
                ("leisure", "fitness_centre"),
                ("leisure", "sports_centre"),
                ("sport", "fitness"),
                ("shop", "sports"),
            ],
            typical_area_m2=350,
            fitout_cost_per_m2=50000,
        ),
        BusinessType(
            key="grocery",
            label="Продуктовый магазин",
            gis2_queries=["продуктовый магазин", "супермаркет", "магазин продукты"],
            osm_tags=[
                ("shop", "supermarket"),
                ("shop", "convenience"),
                ("shop", "grocery"),
                ("shop", "greengrocer"),
            ],
            typical_area_m2=150,
            fitout_cost_per_m2=45000,
        ),
        BusinessType(
            key="beauty_salon",
            label="Салон красоты",
            gis2_queries=["салон красоты", "парикмахерская", "маникюр"],
            osm_tags=[
                ("shop", "hairdresser"),
                ("shop", "beauty"),
                ("shop", "cosmetics"),
                ("shop", "nails"),
                ("amenity", "spa"),
            ],
            typical_area_m2=70,
            fitout_cost_per_m2=60000,
        ),
        BusinessType(
            key="bakery",
            label="Пекарня",
            gis2_queries=["пекарня", "кондитерская"],
            osm_tags=[("shop", "bakery"), ("shop", "pastry"), ("shop", "confectionery")],
            typical_area_m2=60,
            fitout_cost_per_m2=45000,
        ),
        BusinessType(
            key="clothing",
            label="Магазин одежды",
            gis2_queries=["магазин одежды", "обувной магазин"],
            osm_tags=[
                ("shop", "clothes"),
                ("shop", "shoes"),
                ("shop", "boutique"),
                ("shop", "fashion"),
            ],
            typical_area_m2=90,
            fitout_cost_per_m2=50000,
        ),
    ]
}

# Сопутствующая инфраструктура вокруг точки (не конкуренты, а контекст пешеходного трафика)
INFRA_QUERIES = ["школа", "детский сад", "супермаркет", "остановка транспорта"]
INFRA_OSM_TAGS: list[tuple[str, str]] = [
    ("amenity", "school"),
    ("amenity", "kindergarten"),
    ("shop", "supermarket"),
    ("amenity", "bank"),
]

OFFICE_OSM_TAGS: list[tuple[str, str]] = [
    ("office", "*"),
    ("building", "office"),
]
