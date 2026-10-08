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
# диапазоном 1-10 — большие значения API отклоняет с ошибкой 400. Пагинируем через
# параметр page, чтобы получать не только первую "страницу" из 10 объектов: в плотных
# районах (типа Китай-города) результатов на один запрос легко бывает 20-50+.
MAX_PAGE_SIZE = 10
# Жёсткий потолок на число страниц — защита от неожиданно огромных выдач (сотни
# объектов) и от лишней нагрузки на API при каждом анализе.
MAX_PAGES = 10


async def search_places(lat: float, lng: float, radius_m: int, query: str, limit: int | None = None) -> list[dict]:
    if not config.GIS2_API_KEY:
        raise Gis2Error("GIS2_API_KEY не задан")

    results: list[dict] = []
    page = 1

    async with httpx.AsyncClient(timeout=15) as client:
        while True:
            params = {
                "q": query,
                "point": f"{lng},{lat}",
                "radius": radius_m,
                "key": config.GIS2_API_KEY,
                "page_size": MAX_PAGE_SIZE,
                "page": page,
                "fields": "items.point,items.name,items.address_name,items.reviews",
            }
            try:
                resp = await client.get(BASE_URL, params=params)
            except httpx.HTTPError as e:
                # Сетевые сбои (таймаут/разрыв соединения) — особенно вероятны, когда
                # по нескольким поисковым терминам одного типа бизнеса запросы идут
                # параллельно. Оборачиваем в Gis2Error, чтобы вызывающий код откатился
                # на OSM, а не упал необработанным исключением (было 500 на проде).
                detail = str(e) or type(e).__name__
                raise Gis2Error(f"2GIS недоступен: {detail}") from e

            if resp.status_code != 200:
                raise Gis2Error(f"2GIS вернул статус {resp.status_code}: {resp.text[:200]}")

            data = resp.json()
            meta = data.get("meta", {})
            if meta.get("code") not in (200, None):
                # itemNotFound на первой странице значит "ничего не нашлось" — это не
                # ошибка; на последующих страницах означает, что страницы закончились.
                if meta.get("error", {}).get("type") == "itemNotFound":
                    break
                raise Gis2Error(f"2GIS API error: {meta}")

            result = data.get("result", {})
            items = result.get("items", [])
            for item in items:
                point = item.get("point")
                if not point:
                    continue
                reviews = item.get("reviews") or {}
                results.append(
                    {
                        # id нужен вызывающему коду, чтобы дедуплицировать результаты
                        # нескольких разных поисковых запросов (см. business_types.py).
                        "id": item.get("id"),
                        "name": item.get("name", query),
                        "lat": point["lat"],
                        "lng": point["lon"],
                        "address": item.get("address_name", ""),
                        # rating/review_count — агрегированная оценка 2ГИС (general_rating),
                        # не финансовые показатели (выручка/прибыль недоступны ни в одном
                        # открытом или коммерческом картографическом API).
                        "rating": reviews.get("general_rating") or None,
                        "review_count": reviews.get("general_review_count") or None,
                    }
                )

            total = result.get("total", len(results))
            if limit is not None and len(results) >= limit:
                return results[:limit]
            if len(results) >= total or not items or page >= MAX_PAGES:
                break
            page += 1

    return results
