"""Оценка ставки аренды. В открытом доступе в РФ нет бесплатного API с реальными
ставками аренды (ЦИАН/Авито закрыты для автоматического сбора), поэтому используется
справочная таблица примерных средних цен по районам + возможность ручного ввода
пользователем, который её перекрывает.
"""

import json

import httpx

from .. import config

with open(config.RENT_REFERENCE_PATH, encoding="utf-8") as f:
    _REFERENCE = json.load(f)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"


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
        return float(_REFERENCE["moscow_citywide_default"]), "citywide_default"

    return float(_REFERENCE["other_city_default"]), "citywide_default"
