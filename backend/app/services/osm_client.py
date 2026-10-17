"""Клиент Overpass API (OpenStreetMap) — бесплатный, без ключа. Используется для
геометрии застройки/дорог/остановок и как запасной источник точек интереса, когда
нет ключа 2ГИС.
"""

import asyncio

import httpx

from . import geo_utils

# Типы зданий, которые физически не могут быть точкой продаж/офиса — исключаем их из
# подбора кандидатов по реальным зданиям (fetch_buildings_in_bbox), иначе автоподбор
# мог бы всерьёз предложить открыть кофейню в трансформаторной будке или гараже.
EXCLUDED_BUILDING_VALUES = {
    "garage", "garages", "shed", "roof", "greenhouse", "hut", "ruins",
    "construction", "service", "silo", "static_caravan", "houseboat",
    "bunker", "digester", "carport", "cabin", "barn", "farm_auxiliary",
    "transformer_tower", "water_tower", "ventilation_shaft", "substation",
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Overpass отклоняет запросы без внятного User-Agent (политика использования требует
# идентификации клиента) — без заголовка сервер возвращает 406.
_HEADERS = {"User-Agent": "location-analyzer-mvp/1.0"}
# Публичный overpass-api.de жёстко ограничивает число одновременных запросов с одного
# клиента (иначе отдаёт 429/504) — один анализ делает 5 запросов, поэтому сериализуем их.
_SEMAPHORE = asyncio.Semaphore(2)


class OsmError(Exception):
    pass


_MAX_ATTEMPTS = 5


async def _run(query: str) -> dict:
    last_error: Exception | None = None
    for attempt in range(_MAX_ATTEMPTS):
        try:
            async with _SEMAPHORE:
                async with httpx.AsyncClient(timeout=60) as client:
                    resp = await client.post(OVERPASS_URL, data={"data": query}, headers=_HEADERS)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code in (429, 502, 503, 504):
                # 502/503 от overpass-api.de на практике означают то же самое, что 429/504
                # ("All query workers are busy, retry with exponential backoff" — буквальный
                # текст ответа сервера), а не постоянную ошибку запроса.
                last_error = OsmError(f"Overpass перегружен (статус {resp.status_code}), повтор...")
                if attempt < _MAX_ATTEMPTS - 1:
                    await asyncio.sleep(min(3 * (attempt + 1), 15))
                continue
            raise OsmError(f"Overpass вернул статус {resp.status_code}: {resp.text[:200]}")
        except httpx.HTTPError as e:
            last_error = OsmError(f"Overpass недоступен: {e}")
            if attempt < _MAX_ATTEMPTS - 1:
                await asyncio.sleep(min(3 * (attempt + 1), 15))
    raise last_error or OsmError("Overpass: неизвестная ошибка")


RESIDENTIAL_BUILDING_VALUES = {
    "apartments", "house", "residential", "terrace", "semidetached_house", "dormitory",
}
ROAD_HIGHWAY_VALUES = {
    "primary", "secondary", "tertiary", "residential", "living_street", "pedestrian", "footway",
}


def _parse_levels(raw: str | None) -> int:
    try:
        return max(1, int(float(raw)))
    except (TypeError, ValueError):
        return 3


async def fetch_area_data(lat: float, lng: float, radius_m: int) -> dict:
    """Застройка, офисы, остановки и дороги — одним запросом вместо четырёх отдельных
    round-trip'ов, чтобы не упираться в лимит одновременных запросов публичного Overpass
    (который и был причиной ~80-секундных задержек при последовательных запросах)."""
    query = f"""
    [out:json][timeout:40];
    (
      way["building"~"^(apartments|house|residential|terrace|semidetached_house|dormitory)$"]
        (around:{radius_m},{lat},{lng});
    )->.residential;
    (
      way["building"="office"](around:{radius_m},{lat},{lng});
    )->.office_buildings;
    (
      way["office"](around:{radius_m},{lat},{lng});
      node["office"](around:{radius_m},{lat},{lng});
    )->.office_points;
    (
      node["highway"="bus_stop"](around:{radius_m},{lat},{lng});
      node["railway"="tram_stop"](around:{radius_m},{lat},{lng});
      node["station"="subway"](around:{radius_m},{lat},{lng});
      node["railway"="station"](around:{radius_m},{lat},{lng});
    )->.transit;
    (
      way["highway"~"^(primary|secondary|tertiary|residential|living_street|pedestrian|footway)$"]
        (around:{radius_m},{lat},{lng});
    )->.roads;
    .residential out geom;
    .office_buildings out geom;
    .office_points out center;
    .transit out;
    .roads out geom;
    """
    data = await _run(query)

    buildings: list[dict] = []
    office_buildings: list[dict] = []
    office_points: list[dict] = []
    transit: list[dict] = []
    road_length_m = 0.0

    for el in data.get("elements", []):
        tags = el.get("tags", {})

        if tags.get("building") in RESIDENTIAL_BUILDING_VALUES:
            geom = el.get("geometry")
            if geom and len(geom) >= 3:
                coords = [(pt["lat"], pt["lon"]) for pt in geom]
                area = geo_utils.polygon_area_m2(coords, lat, lng)
                buildings.append({"footprint_area_m2": area, "levels": _parse_levels(tags.get("building:levels"))})

        elif tags.get("building") == "office":
            geom = el.get("geometry")
            if geom and len(geom) >= 3:
                coords = [(pt["lat"], pt["lon"]) for pt in geom]
                area = geo_utils.polygon_area_m2(coords, lat, lng)
                office_buildings.append(
                    {"footprint_area_m2": area, "levels": _parse_levels(tags.get("building:levels"))}
                )

        elif "office" in tags:
            if el["type"] == "node":
                center = {"lat": el["lat"], "lon": el["lon"]}
            else:
                center = el.get("center")
            if center:
                office_points.append({"name": tags.get("name", "Офис"), "lat": center["lat"], "lng": center["lon"]})

        elif tags.get("highway") == "bus_stop" or tags.get("railway") in ("tram_stop", "station") or tags.get("station") == "subway":
            if el["type"] == "node":
                transit.append({"name": tags.get("name", "Остановка"), "lat": el["lat"], "lng": el["lon"]})

        elif tags.get("highway") in ROAD_HIGHWAY_VALUES:
            geom = el.get("geometry")
            if geom and len(geom) >= 2:
                for a, b in zip(geom, geom[1:]):
                    road_length_m += geo_utils.haversine_distance_m(a["lat"], a["lon"], b["lat"], b["lon"])

    return {
        "buildings": buildings,
        "office_buildings": office_buildings,
        "office_points": office_points,
        "transit": transit,
        "road_length_m": road_length_m,
    }


async def fetch_buildings_in_bbox(min_lat: float, min_lng: float, max_lat: float, max_lng: float) -> list[dict]:
    """Реальные здания (контуры, не хозпостройки/гаражи/руины — см. EXCLUDED_BUILDING_VALUES)
    внутри прямоугольной области. Используется для подбора кандидатов автоподбора по зоне
    (services/candidate_points.py) — вместо слепой равномерной сетки, которая может ставить
    точки в парках, дворах, воде или на пустырях. Возвращаемая "lat"/"lng" — среднее вершин
    контура здания (не истинный геометрический центроид с учётом площади), для типичного
    городского здания расхождение несущественно для выбора точки на карте."""
    query = f"""
    [out:json][timeout:40];
    way["building"]({min_lat},{min_lng},{max_lat},{max_lng});
    out geom;
    """
    data = await _run(query)
    buildings: list[dict] = []
    for el in data.get("elements", []):
        tags = el.get("tags", {})
        if tags.get("building", "yes") in EXCLUDED_BUILDING_VALUES:
            continue
        geom = el.get("geometry")
        if not geom or len(geom) < 3:
            continue
        coords = [(pt["lat"], pt["lon"]) for pt in geom]
        centroid_lat = sum(c[0] for c in coords) / len(coords)
        centroid_lng = sum(c[1] for c in coords) / len(coords)
        area = geo_utils.polygon_area_m2(coords, centroid_lat, centroid_lng)
        buildings.append(
            {
                "lat": centroid_lat,
                "lng": centroid_lng,
                "footprint_area_m2": area,
                "has_address": bool(tags.get("addr:housenumber")),
            }
        )
    return buildings


async def fetch_poi_by_tags(lat: float, lng: float, radius_m: int, tags: list[tuple[str, str]]) -> list[dict]:
    clauses = []
    for key, value in tags:
        if value == "*":
            clauses.append(f'node["{key}"](around:{radius_m},{lat},{lng});')
            clauses.append(f'way["{key}"](around:{radius_m},{lat},{lng});')
        else:
            clauses.append(f'node["{key}"="{value}"](around:{radius_m},{lat},{lng});')
            clauses.append(f'way["{key}"="{value}"](around:{radius_m},{lat},{lng});')
    query = f"""
    [out:json][timeout:25];
    (
      {" ".join(clauses)}
    );
    out center;
    """
    data = await _run(query)
    results = []
    for el in data.get("elements", []):
        if el["type"] == "node":
            lat_v, lng_v = el["lat"], el["lon"]
        else:
            center = el.get("center")
            if not center:
                continue
            lat_v, lng_v = center["lat"], center["lon"]
        results.append(
            {
                "name": el.get("tags", {}).get("name") or el.get("tags", {}).get("shop") or el.get("tags", {}).get("amenity") or "Точка",
                "lat": lat_v,
                "lng": lng_v,
            }
        )
    return results
