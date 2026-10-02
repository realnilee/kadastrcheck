"""Клиент 2ГИС Catalog API (https://docs.2gis.com/ru/api/search/places/overview).

Используется полнотекстовый поиск (`q`) в радиусе от точки — не требует знания
внутренних rubric_id 2ГИС, поэтому работает сразу после получения ключа. Точность
фильтрации по категориям можно повысить позже, подобрав rubric_id под конкретные
типы бизнеса.
"""

import httpx

from .. import config

BASE_URL = "https://catalog.api.2gis.com/3.0/items"


class Gis2Error(Exception):
    pass


# Тарифный план многих ключей 2ГИС (включая пробные) ограничивает page_size
# диапазоном 1-10 — большие значения API отклоняет с ошибкой 400.
MAX_PAGE_SIZE = 10


async def search_places(lat: float, lng: float, radius_m: int, query: str, limit: int = MAX_PAGE_SIZE) -> list[dict]:
    if not config.GIS2_API_KEY:
        raise Gis2Error("GIS2_API_KEY не задан")

    params = {
        "q": query,
        "point": f"{lng},{lat}",
        "radius": radius_m,
        "key": config.GIS2_API_KEY,
        "page_size": min(limit, MAX_PAGE_SIZE),
        "fields": "items.point,items.name,items.address_name",
    }

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(BASE_URL, params=params)

    if resp.status_code != 200:
        raise Gis2Error(f"2GIS вернул статус {resp.status_code}: {resp.text[:200]}")

    data = resp.json()
    meta = data.get("meta", {})
    if meta.get("code") not in (200, None):
        raise Gis2Error(f"2GIS API error: {meta}")

    items = data.get("result", {}).get("items", [])
    results = []
    for item in items:
        point = item.get("point")
        if not point:
            continue
        results.append(
            {
                "name": item.get("name", query),
                "lat": point["lat"],
                "lng": point["lon"],
                "address": item.get("address_name", ""),
            }
        )
    return results
