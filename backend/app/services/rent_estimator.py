"""Оценка ставки аренды. В открытом доступе в РФ нет бесплатного API с реальными
ставками аренды (ЦИАН/Авито закрыты для автоматического сбора), поэтому используется
комбинация: точечная справочная таблица по районам (где есть) + оценка по удалённости
от центра города (работает для ЛЮБОЙ точки, не только тех 10-15 районов, что есть в
таблице) + возможность ручного ввода пользователем, который перекрывает всё остальное.
"""

import json

import httpx

from .. import config
from .geo_utils import haversine_distance_m

with open(config.RENT_REFERENCE_PATH, encoding="utf-8") as f:
    _REFERENCE = json.load(f)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"

# Кремль — используется как условный центр Москвы для оценки по удалённости.
MOSCOW_CENTER = (55.7520, 37.6175)

# Опорные точки (км от центра, руб/м²/мес) для интерполяции. Калибровка приблизительная,
# по общему порядку цен стрит-ретейла в разных поясах Москвы — не биржевые данные.
MOSCOW_RENT_CURVE: list[tuple[float, float]] = [
    (0, 9000),
    (3, 6500),
    (6, 4500),
    (10, 3200),
    (15, 2400),
    (20, 1900),
    (30, 1400),
    (45, 1100),
]


def _interpolate_rent_by_distance(distance_km: float) -> float:
    points = MOSCOW_RENT_CURVE
    if distance_km <= points[0][0]:
        return points[0][1]
    if distance_km >= points[-1][0]:
        return points[-1][1]
    for (d1, r1), (d2, r2) in zip(points, points[1:]):
        if d1 <= distance_km <= d2:
            t = (distance_km - d1) / (d2 - d1)
            return r1 + t * (r2 - r1)
    return points[-1][1]


async def _reverse_geocode_district(lat: float, lng: float) -> tuple[str | None, str | None]:
    """Возвращает (район/город из адреса, город) через Nominatim (OSM), либо (None, None)."""
    params = {"lat": lat, "lon": lng, "format": "jsonv2", "zoom": 14, "addressdetails": 1}
    headers = {"User-Agent": "location-analyzer-mvp/1.0"}
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(NOMINATIM_URL, params=params, headers=headers)
        if resp.status_code != 200:
            return None, None
        data = resp.json()
        address = data.get("address", {})
        district = (
            address.get("suburb")
            or address.get("city_district")
            or address.get("borough")
            or address.get("neighbourhood")
        )
        city = address.get("city") or address.get("town")
        return district, city
    except httpx.HTTPError:
        return None, None


async def estimate_rent(lat: float, lng: float, rent_override: float | None) -> tuple[float, str]:
    if rent_override is not None:
        return rent_override, "user_override"

    district, city = await _reverse_geocode_district(lat, lng)
    is_moscow = bool(city) and "моск" in city.lower()

    if district:
        for entry in _REFERENCE["moscow_districts"]:
            if entry["district_keyword"].lower() in district.lower():
                return float(entry["rent_per_m2_month"]), "reference_table"

    if is_moscow:
        distance_km = haversine_distance_m(lat, lng, *MOSCOW_CENTER) / 1000
        return round(_interpolate_rent_by_distance(distance_km), -2), "distance_estimate"

    return float(_REFERENCE["other_city_default"]), "citywide_default"
