"""Свод метрик в шкалу 0-100 для наглядности в UI. Пороговые значения ниже — это
эвристика для ориентировочной оценки, а не откалиброванная на реальных продажах
модель. LLM получает и сырые цифры, и эти скоры, чтобы объяснить их словами.
"""

import math

from .. import schemas

# Референсные значения "хорошей" локации в спальном районе крупного города — подобраны
# как разумные ориентиры, не как статистически выведенные пороги.
FOOTFALL_REFERENCE = 8000  # население + офисная аудитория*2 + остановки*300, при котором score ~ 80
# Плотность конкурентов в плотной жилой застройке крупного города обычно 10-20/км² —
# подняли порог, иначе почти любая городская локация получала score около 0.
COMPETITOR_DENSITY_REFERENCE = 20.0
# В плотной застройке (дороги + тротуары) плотность легко достигает 30 000-50 000 м/км² —
# старый порог 6000 почти всегда давал 100, из-за чего скор выглядел "всегда зелёным".
ROAD_DENSITY_REFERENCE_M_PER_KM2 = 35000


def _clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))


def _log_score(value: float, reference: float) -> int:
    if value <= 0:
        return 0
    score = 100 * math.log1p(value) / math.log1p(reference * 2)
    return int(_clamp(score))


def compute_scores(
    *,
    population_estimate: int,
    office_audience_estimate: int,
    transit_stops_count: int,
    competitors_density_per_km2: float,
    road_length_m: float,
    radius_m: int,
    rent_per_m2_month: float,
) -> dict[str, int]:
    footfall_raw = population_estimate + office_audience_estimate * 2 + transit_stops_count * 300
    footfall_score = _log_score(footfall_raw, FOOTFALL_REFERENCE)

    competition_score = int(_clamp(100 - (competitors_density_per_km2 / COMPETITOR_DENSITY_REFERENCE) * 100))

    area_km2 = math.pi * (radius_m / 1000) ** 2
    road_density = road_length_m / area_km2 if area_km2 > 0 else 0
    accessibility_score = int(_clamp(100 * road_density / ROAD_DENSITY_REFERENCE_M_PER_KM2))

    affordability_score = int(_clamp(100 - (rent_per_m2_month / 9000) * 100))

    return {
        "footfall_score": footfall_score,
        "competition_score": competition_score,
        "accessibility_score": accessibility_score,
        "affordability_score": affordability_score,
    }


def evaluate_against_profile(metrics: "schemas.Metrics", profile: dict) -> tuple[float, list[str]]:
    """Взвешенный общий балл + список нарушенных жёстких ограничений профиля скоринга
    (profile — строка из db.scoring_profiles). Точка, нарушившая ограничение, НЕ
    исключается из результата — вызывающий код должен показать её с явной пометкой,
    а не скрыть (может быть хорошим вариантом, который просто не укладывается в бюджет)."""
    weights = {
        "footfall": profile["weight_footfall"],
        "competition": profile["weight_competition"],
        "accessibility": profile["weight_accessibility"],
        "affordability": profile["weight_affordability"],
    }
    total_weight = sum(weights.values()) or 1.0
    overall_score = (
        metrics.footfall_score * weights["footfall"]
        + metrics.competition_score * weights["competition"]
        + metrics.accessibility_score * weights["accessibility"]
        + metrics.affordability_score * weights["affordability"]
    ) / total_weight

    violations: list[str] = []
    if profile.get("max_rent_per_m2") is not None and metrics.rent_per_m2_month > profile["max_rent_per_m2"]:
        violations.append(
            f"Аренда {metrics.rent_per_m2_month:.0f} ₽/м² выше лимита {profile['max_rent_per_m2']:.0f} ₽/м²"
        )
    if profile.get("max_competitors_count") is not None and metrics.competitors_count > profile["max_competitors_count"]:
        violations.append(
            f"Конкурентов {metrics.competitors_count} больше лимита {profile['max_competitors_count']}"
        )
    if (
        profile.get("min_population_estimate") is not None
        and metrics.population_estimate < profile["min_population_estimate"]
    ):
        violations.append(
            f"Население {metrics.population_estimate} меньше минимума {profile['min_population_estimate']}"
        )
    if (
        profile.get("max_estimated_startup_cost") is not None
        and metrics.estimated_startup_cost > profile["max_estimated_startup_cost"]
    ):
        violations.append(
            f"Расходы на запуск {metrics.estimated_startup_cost:.0f} ₽ выше лимита "
            f"{profile['max_estimated_startup_cost']:.0f} ₽"
        )
    if (
        profile.get("max_nearest_transit_distance_m") is not None
        and metrics.nearest_transit_distance_m is not None
        and metrics.nearest_transit_distance_m > profile["max_nearest_transit_distance_m"]
    ):
        violations.append(
            f"До транспорта {metrics.nearest_transit_distance_m:.0f} м — дальше лимита "
            f"{profile['max_nearest_transit_distance_m']:.0f} м"
        )

    return round(overall_score, 1), violations
