"""Подбор точек-кандидатов для автоподбора по зоне на основе РЕАЛЬНЫХ зданий OSM —
вместо слепой равномерной сетки (которая может расставлять точки в парках, дворах,
воде или на пустырях, где открыть точку физически нельзя).

Если по зоне не нашлось зданий (OSM почти не покрывает её) или зона слишком большая
для безопасного запроса к Overpass — возвращаем пустой список и явно объясняем почему
через source/note, а не тихо подменяем сеткой на бэкенде: решение, строить ли сетку,
остаётся на фронте (lib/geo.ts generateGridPoints), где оно уже реализовано и может
быть явно показано пользователю как fallback, а не выдано за то же самое.
"""

import math

from .. import schemas
from .geo_utils import haversine_distance_m
from . import osm_client

# Ограничение на площадь зоны — запрос к Overpass с geometry по городу/мегаполису
# целиком был бы неоправданно тяжёлым (десятки-сотни тысяч зданий). Величина подобрана
# по аналогии с уже работающими запросами в osm_client.fetch_area_data (круг до ~3000м,
# то есть до ~28 км²).
MAX_AREA_KM2 = 25.0
# Защита производительности farthest-point sampling ниже (O(max_points^2 * N)) — при
# очень плотной застройке зданий в bbox может быть больше, чем разумно перебирать.
MAX_RAW_BUILDINGS = 4000

METERS_PER_DEGREE_LAT = 111320.0


def _point_in_ring(lat: float, lng: float, ring: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        yi, xi = ring[i]
        yj, xj = ring[j]
        if (yi > lat) != (yj > lat):
            x_intersect = (xj - xi) * (lat - yi) / (yj - yi) + xi
            if lng < x_intersect:
                inside = not inside
        j = i
    return inside


def _point_in_polygon(lat: float, lng: float, rings: list[list[tuple[float, float]]]) -> bool:
    inside = False
    for ring in rings:
        if _point_in_ring(lat, lng, ring):
            inside = not inside
    return inside


def _area_bbox_and_km2(area: "schemas.AreaBoundaryIn") -> tuple[float, float, float, float, float]:
    if area.type == "circle":
        d_lat = area.radius_m / METERS_PER_DEGREE_LAT
        d_lng = area.radius_m / (METERS_PER_DEGREE_LAT * math.cos(math.radians(area.center.lat)))
        min_lat, max_lat = area.center.lat - d_lat, area.center.lat + d_lat
        min_lng, max_lng = area.center.lng - d_lng, area.center.lng + d_lng
    else:
        lats = [pt.lat for ring in area.rings for pt in ring]
        lngs = [pt.lng for ring in area.rings for pt in ring]
        min_lat, max_lat = min(lats), max(lats)
        min_lng, max_lng = min(lngs), max(lngs)
    mid_lat = (min_lat + max_lat) / 2
    lat_span_m = (max_lat - min_lat) * METERS_PER_DEGREE_LAT
    lng_span_m = (max_lng - min_lng) * METERS_PER_DEGREE_LAT * math.cos(math.radians(mid_lat))
    area_km2 = max(lat_span_m, 0) * max(lng_span_m, 0) / 1_000_000
    return min_lat, min_lng, max_lat, max_lng, area_km2


def _is_inside(lat: float, lng: float, area: "schemas.AreaBoundaryIn") -> bool:
    if area.type == "circle":
        return haversine_distance_m(lat, lng, area.center.lat, area.center.lng) <= area.radius_m
    rings = [[(pt.lat, pt.lng) for pt in ring] for ring in area.rings]
    return _point_in_polygon(lat, lng, rings)


def _farthest_point_sample(buildings: list[dict], max_points: int) -> list[dict]:
    """Жадный max-min отбор: сначала самое крупное здание (вероятнее значимо для
    коммерции), затем на каждом шаге — здание, максимально удалённое от уже выбранных.
    Даёт равномерный разброс по площади вместо случайного/первого попавшегося кластера,
    и естественным образом не выбирает два здания практически в одной точке."""
    if not buildings:
        return []
    remaining = sorted(buildings, key=lambda b: b["footprint_area_m2"], reverse=True)
    selected = [remaining.pop(0)]
    while remaining and len(selected) < max_points:
        best_idx, best_dist = 0, -1.0
        for i, b in enumerate(remaining):
            d = min(haversine_distance_m(b["lat"], b["lng"], s["lat"], s["lng"]) for s in selected)
            if d > best_dist:
                best_dist, best_idx = d, i
        selected.append(remaining.pop(best_idx))
    return selected


async def find_candidate_points(area: "schemas.AreaBoundaryIn", max_points: int) -> "schemas.CandidatePointsResponse":
    min_lat, min_lng, max_lat, max_lng, area_km2 = _area_bbox_and_km2(area)

    if area_km2 > MAX_AREA_KM2:
        return schemas.CandidatePointsResponse(
            points=[],
            source="area_too_large",
            building_count=0,
            note=(
                f"Область ~{area_km2:.0f} км² — слишком большая для подбора по реальным "
                f"зданиям (лимит {MAX_AREA_KM2:.0f} км², иначе запрос к OpenStreetMap будет "
                "слишком тяжёлым). Используется равномерная сетка."
            ),
        )

    raw_buildings = await osm_client.fetch_buildings_in_bbox(min_lat, min_lng, max_lat, max_lng)
    inside = [b for b in raw_buildings if _is_inside(b["lat"], b["lng"], area)]

    if not inside:
        return schemas.CandidatePointsResponse(
            points=[],
            source="no_buildings_found",
            building_count=0,
            note=(
                "В этой области OpenStreetMap не содержит данных о зданиях — возможно, "
                "карта этой местности неполная. Используется равномерная сетка."
            ),
        )

    if len(inside) > MAX_RAW_BUILDINGS:
        inside.sort(key=lambda b: b["footprint_area_m2"], reverse=True)
        inside = inside[:MAX_RAW_BUILDINGS]

    selected = _farthest_point_sample(inside, max_points)
    return schemas.CandidatePointsResponse(
        points=[schemas.CandidatePointOut(lat=b["lat"], lng=b["lng"]) for b in selected],
        source="osm_buildings",
        building_count=len(inside),
        note=None,
    )
