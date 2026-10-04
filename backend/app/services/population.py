"""Эвристическая оценка численности населения по геометрии жилой застройки.

Это НЕ официальная статистика (Росстат не даёт открытых данных по точке/радиусу),
а приближённая оценка: площадь пятна застройки x этажность x доля жилой площади,
делённая на норматив площади на человека. Используется как ориентир, а не точная цифра.
"""

LIVING_AREA_EFFICIENCY = 0.8  # доля этажной площади, приходящаяся на жильё (за вычетом стен, лестниц и т.п.)
M2_PER_PERSON = 20.0  # ориентировочный норматив жилой площади на человека в РФ

# Для офисов: доля этажной площади под рабочие места (за вычетом коридоров/санузлов/переговорных)
# и норматив площади на одно рабочее место — стандартный открытый опен-спейс в РФ (СП 118.13330).
OFFICE_AREA_EFFICIENCY = 0.7
M2_PER_OFFICE_WORKER = 10.0
# Если офис известен OSM только как точка (node/way без геометрии здания — одна контора среди
# нескольких в доме), площадь здания посчитать нельзя. Берём условную площадь на одну такую
# контору как грубую оценку, чтобы не терять её из подсчёта аудитории совсем.
ASSUMED_AREA_PER_OFFICE_POINT_M2 = 150.0


def estimate_population(buildings: list[dict]) -> tuple[int, int]:
    """Возвращает (оценка_населения, количество_жилых_зданий)."""
    total_living_area = 0.0
    for b in buildings:
        floor_area_total = b["footprint_area_m2"] * b["levels"]
        total_living_area += floor_area_total * LIVING_AREA_EFFICIENCY

    population = int(total_living_area / M2_PER_PERSON)
    return population, len(buildings)


def estimate_office_audience(office_buildings: list[dict], office_points_count: int) -> int:
    """Оценка офисной аудитории: площадь офисных зданий (с известной геометрией и этажностью)
    плюс условная площадь для отдельных офисных точек без геометрии здания — делённые на
    норматив площади на рабочее место. Это НЕ подсчёт "N офисов × фиксированное число людей":
    несколько контор в одном доме, попавших в OSM как way["building"="office"] с единой
    геометрией, посчитаются по площади этого одного здания, а не умножатся на число контор."""
    total_office_area = 0.0
    for b in office_buildings:
        floor_area_total = b["footprint_area_m2"] * b["levels"]
        total_office_area += floor_area_total * OFFICE_AREA_EFFICIENCY

    total_office_area += office_points_count * ASSUMED_AREA_PER_OFFICE_POINT_M2 * OFFICE_AREA_EFFICIENCY

    return int(total_office_area / M2_PER_OFFICE_WORKER)
