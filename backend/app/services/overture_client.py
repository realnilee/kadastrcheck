"""Клиент Overture Maps Places (https://docs.overturemaps.org/guides/places/) —
открытый датасет точек интереса (рестораны, магазины, услуги и т.д.), собранный из
данных Meta/Microsoft/Foursquare/PinMeTo. НЕ требует ключа/регистрации, лицензия
CDLA-Permissive-2.0/Apache-2.0 — коммерческое автоматизированное использование прямо
разрешено (в отличие от 2ГИС/Яндекс.Карт, которые были в проекте раньше и убраны —
платный доступ для автоматизированных запросов, см. историю git). Данные — НЕ
переиспользованный OSM, независимый источник.

Проверено вживую (2026-10) двумя реальными запросами в Москве: центр (у Кремля) —
1027 объектов в радиусе ~600м, включая настоящие рестораны/отели с телефонами и
сайтами; спальный район (Марьино) — 340 объектов в том же радиусе. Заметно плотнее
голого OSM. У каждой записи есть числовой confidence (0-1) — используем порог
MIN_CONFIDENCE, чтобь отсечь шумные/малодостоверные записи, а не выдавать их наравне
с остальными.

Важное архитектурное ограничение: запрос идёт по сети к публичному хранилищу
Parquet-файлов и стабильно занимает ~7 секунд даже для маленького bbox (сам Overture
Maps, не наш код, — задержка на стороне их STAC-каталога и чтения Parquet). Поэтому
используется ТОЛЬКО в полном анализе (fast=False) — см. analysis_service.py, где
вызов пропускается в быстром скрининге автоподбора по той же причине, что и кадастр
НСПД (иначе 40 последовательных точек скрининга умножают эти 7 секунд на десятки).
"""

import asyncio
import math

from .geo_utils import haversine_distance_m

METERS_PER_DEGREE_LAT = 111320.0

# Подобрано по распределению confidence в двух живых тестовых выборках (медиана
# 0.75-0.8, нижний квартиль 0.5-0.56, минимум встречался до 0.17) — не официальный
# порог Overture, решение по наблюдаемым данным, чтобы отсечь совсем малодостоверные
# записи, не теряя основную массу нормальных.
MIN_CONFIDENCE = 0.3

# Одно и то же здание иногда отдаёт несколько записей-вариантов названия на разных
# языках с РАЗНЫМИ id (например, "Российская государственная библиотека" отдельными
# записями на русском/турецком/французском/персидском) — такие объекты сливаются в
# один при дедупликации по близости, остаётся запись с наибольшим confidence.
DEDUPE_RADIUS_M = 25.0

OVERTURE_REQUEST_TIMEOUT_S = 20


class OvertureError(Exception):
    pass


def _bbox_for_radius(lat: float, lng: float, radius_m: int) -> tuple[float, float, float, float]:
    d_lat = radius_m / METERS_PER_DEGREE_LAT
    d_lng = radius_m / (METERS_PER_DEGREE_LAT * math.cos(math.radians(lat)))
    return (lng - d_lng, lat - d_lat, lng + d_lng, lat + d_lat)


def _fetch_sync(bbox: tuple[float, float, float, float], categories: frozenset[str]) -> list[dict]:
    # Импорт внутри функции — тяжёлые зависимости (pyarrow/shapely/numpy) нужны
    # только здесь, не тянем их на старте всего приложения, если модуль не используется.
    from overturemaps import core

    reader = core.record_batch_reader("place", bbox=bbox, stac=True)
    if reader is None:
        raise OvertureError("Overture Maps: не удалось открыть источник данных")

    table = reader.read_all().select(["id", "basic_category", "confidence", "bbox", "names", "addresses"])
    rows = table.to_pylist()

    results = []
    for row in rows:
        if row.get("basic_category") not in categories:
            continue
        confidence = row.get("confidence")
        if confidence is None or confidence < MIN_CONFIDENCE:
            continue
        bbox_struct = row.get("bbox") or {}
        lng = bbox_struct.get("xmin")
        lat = bbox_struct.get("ymin")
        if lng is None or lat is None:
            continue
        names = row.get("names") or {}
        name = names.get("primary") or row["basic_category"]
        addresses = row.get("addresses") or []
        address = (addresses[0].get("freeform") or "") if addresses and addresses[0] else ""
        results.append(
            {
                "id": row["id"],
                "name": name,
                "lat": lat,
                "lng": lng,
                "address": address,
                "rating": None,
                "review_count": None,
                "_confidence": confidence,
            }
        )
    return results


def _dedupe_by_proximity(places: list[dict]) -> list[dict]:
    """Жадно: сортируем по убыванию confidence, берём запись только если она дальше
    DEDUPE_RADIUS_M от уже принятых — отличается от _dedupe_by_id в analysis_service.py
    тем, что у записей-вариантов нет общего id, различать дубликаты можно только по
    расстоянию."""
    ordered = sorted(places, key=lambda p: p["_confidence"], reverse=True)
    accepted: list[dict] = []
    for p in ordered:
        if all(haversine_distance_m(p["lat"], p["lng"], a["lat"], a["lng"]) > DEDUPE_RADIUS_M for a in accepted):
            accepted.append(p)
    for p in accepted:
        p.pop("_confidence", None)
    return accepted


async def search_places(lat: float, lng: float, radius_m: int, categories: list[str]) -> list[dict]:
    if not categories:
        return []
    bbox = _bbox_for_radius(lat, lng, radius_m)
    try:
        raw = await asyncio.wait_for(
            asyncio.to_thread(_fetch_sync, bbox, frozenset(categories)), timeout=OVERTURE_REQUEST_TIMEOUT_S
        )
    except asyncio.TimeoutError as e:
        raise OvertureError("Overture Maps не ответил вовремя") from e
    except Exception as e:
        raise OvertureError(f"Overture Maps: {e}") from e

    # bbox — приближение круга прямоугольником (как и в других местах проекта, см.
    # candidate_points.py) — здесь дорезаем до реального радиуса точным расстоянием.
    in_radius = [p for p in raw if haversine_distance_m(lat, lng, p["lat"], p["lng"]) <= radius_m]
    return _dedupe_by_proximity(in_radius)
