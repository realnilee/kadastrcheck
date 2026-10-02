"""Клиент НСПД (nspd.gov.ru) — неофициального API Росреестра для получения реальных
кадастровых данных (номер участка, площадь по ЕГРН, категория/назначение), вместо
эвристики по OSM.

ВАЖНО: это неофициальный, незадокументированный API (как и у всех инструментов такого
рода, например github.com/rendrom/rosreestr2coord, на чей заголовочный "рецепт" мы
опираемся). НСПД, по данным сообщества, блокирует запросы с иностранных/датацентровых
IP и может менять поведение без предупреждения — это не наш баг, если запросы вдруг
начнут возвращать пусто/ошибку с другой сети.

Нет единого "все объекты в радиусе" эндпоинта без браузера, поэтому используется
сеточный опрос точками внутри круга через поисковый эндпоинт v2/search/geoportal
(тот же, что использует rosreestr2coord). Запросы идут строго последовательно с
паузой между ними, чтобы не долбить их сервер и не словить блокировку.
"""

import asyncio
import math
import time

import httpx

from . import geo_utils

SEARCH_URL = "https://nspd.gov.ru/api/geoportal/v2/search/geoportal"
REFERER = "https://nspd.gov.ru/map?thematic=PKK"
_HEADERS = {
    "accept": "*/*",
    "accept-language": "en-US,en;q=0.9,ru-RU;q=0.8,ru;q=0.7",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "referer": REFERER,
    "origin": "https://nspd.gov.ru",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
    ),
}

GRID_SPACING_M = 200
MAX_GRID_POINTS = 50
DELAY_BETWEEN_REQUESTS_S = 0.5
EARTH_RADIUS_M = 6_378_137.0  # сфера для обратного преобразования координат НСПД (Web Mercator)


class CadastreError(Exception):
    pass


def _mercator_to_wgs(x: float, y: float) -> tuple[float, float]:
    lng = math.degrees(x / EARTH_RADIUS_M)
    lat = math.degrees(2 * math.atan(math.exp(y / EARTH_RADIUS_M)) - math.pi / 2)
    return lat, lng


def _transform_geometry_to_wgs(geometry: dict) -> dict:
    def conv_ring(ring):
        return [list(_mercator_to_wgs(x, y)[::-1]) for x, y in ring]  # [lng, lat] как в GeoJSON

    geom = dict(geometry)
    if geom.get("type") == "Polygon":
        geom["coordinates"] = [conv_ring(ring) for ring in geom["coordinates"]]
    elif geom.get("type") == "MultiPolygon":
        geom["coordinates"] = [[conv_ring(ring) for ring in poly] for poly in geom["coordinates"]]
    return geom


async def _search_at_point(client: httpx.AsyncClient, lat: float, lng: float) -> list[dict]:
    params = {
        "thematicSearchId": 1,
        "query": f"{lat:.6f} {lng:.6f}",
        "CRS": "EPSG:4326",
    }
    resp = await client.get(SEARCH_URL, params=params, headers=_HEADERS, timeout=15)
    if resp.status_code != 200:
        raise CadastreError(f"НСПД вернул статус {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    return data.get("data", {}).get("features", []) or []


def _feature_cadastral_number(feature: dict) -> str | None:
    props = feature.get("properties", {}) or {}
    options = props.get("options", {}) or {}
    return options.get("cad_num") or props.get("descr") or props.get("label")


def _feature_declared_area_m2(feature: dict) -> float | None:
    props = feature.get("properties", {}) or {}
    options = props.get("options", {}) or {}
    for key in ("land_record_area_value", "area_value", "declared_area"):
        value = options.get(key)
        if value:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return None


async def fetch_cadastral_objects_in_radius(lat: float, lng: float, radius_m: int) -> list[dict]:
    """Возвращает список уникальных кадастровых объектов (участки/здания/ОКС), найденных
    сеточным опросом точек внутри круга. Каждый элемент: name, lat, lng, declared_area_m2,
    raw (полный ответ объекта для отладки/дальнейшего использования)."""
    spacing = GRID_SPACING_M
    points = geo_utils.generate_grid_points(lat, lng, radius_m, spacing)
    while len(points) > MAX_GRID_POINTS and spacing < radius_m:
        spacing *= 1.5
        points = geo_utils.generate_grid_points(lat, lng, radius_m, spacing)

    seen_numbers: set[str] = set()
    results: list[dict] = []

    async with httpx.AsyncClient() as client:
        for i, (plat, plng) in enumerate(points):
            if i > 0:
                await asyncio.sleep(DELAY_BETWEEN_REQUESTS_S)
            try:
                features = await _search_at_point(client, plat, plng)
            except (CadastreError, httpx.HTTPError):
                continue

            for feature in features:
                cad_num = _feature_cadastral_number(feature)
                key = cad_num or f"{plat:.5f},{plng:.5f}"
                if key in seen_numbers:
                    continue
                seen_numbers.add(key)

                geometry = feature.get("geometry")
                centroid_lat, centroid_lng = plat, plng
                if geometry:
                    try:
                        wgs_geom = _transform_geometry_to_wgs(geometry)
                        ring = wgs_geom["coordinates"][0] if wgs_geom["type"] == "Polygon" else wgs_geom["coordinates"][0][0]
                        centroid_lng = sum(p[0] for p in ring) / len(ring)
                        centroid_lat = sum(p[1] for p in ring) / len(ring)
                    except (KeyError, IndexError, ZeroDivisionError, TypeError):
                        pass

                results.append(
                    {
                        "name": cad_num or "Объект ЕГРН",
                        "lat": centroid_lat,
                        "lng": centroid_lng,
                        "cadastral_number": cad_num,
                        "declared_area_m2": _feature_declared_area_m2(feature),
                    }
                )

    return results
