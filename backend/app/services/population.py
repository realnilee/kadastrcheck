"""Эвристическая оценка численности населения по геометрии жилой застройки.

Это НЕ официальная статистика (Росстат не даёт открытых данных по точке/радиусу),
а приближённая оценка: площадь пятна застройки x этажность x доля жилой площади,
делённая на норматив площади на человека. Используется как ориентир, а не точная цифра.
"""

LIVING_AREA_EFFICIENCY = 0.8  # доля этажной площади, приходящаяся на жильё (за вычетом стен, лестниц и т.п.)
M2_PER_PERSON = 20.0  # ориентировочный норматив жилой площади на человека в РФ


def estimate_population(buildings: list[dict]) -> tuple[int, int]:
    """Возвращает (оценка_населения, количество_жилых_зданий)."""
    total_living_area = 0.0
    for b in buildings:
        floor_area_total = b["footprint_area_m2"] * b["levels"]
        total_living_area += floor_area_total * LIVING_AREA_EFFICIENCY

    population = int(total_living_area / M2_PER_PERSON)
    return population, len(buildings)
