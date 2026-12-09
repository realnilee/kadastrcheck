"""Окружение объекта: геокодинг адреса и инфраструктура вокруг из OpenStreetMap (Overpass).

Из старого backend/ взят подход к Overpass (один комбинированный запрос вместо нескольких,
User-Agent обязателен, семафор и повтор при 429/50x) — см. backend/app/services/osm_client.py
и PROJECT_CONTEXT.md, раздел 4.1. Окружение здесь — аргументы «за» в карточке
(метро, кафе, школы, парки), а не оценка трафика под бизнес, как в kadastrcheck.
"""

import asyncio
import math
import time

import httpx

from . import formatting as fmt
from . import nominatim_client

# Порядок попыток: основной сервер (медленный под нагрузкой, но самый надёжный), между ними
# зеркала. Зеркала периодически ломаются целиком (проверено 2026-12: kumi отвечал HTML-ошибкой
# «open64 … osm3s_osm_base», mail.ru — 504), поэтому полагаться только на них нельзя.
_MAIN = "https://overpass-api.de/api/interpreter"
OVERPASS_ATTEMPTS = [
    _MAIN,
    "https://overpass.kumi.systems/api/interpreter",
    _MAIN,
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    _MAIN,
]
_HEADERS = {"User-Agent": "kadastrio/0.1 (real-estate listing assistant)"}
_SEMAPHORE = asyncio.Semaphore(2)

NEAR_M = 500  # «в шаговой доступности» для кафе, магазинов, банков


class LocationError(Exception):
    pass


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


async def _overpass(query: str) -> dict:
    last: Exception | None = None
    for attempt, url in enumerate(OVERPASS_ATTEMPTS):
        try:
            async with _SEMAPHORE:
                async with httpx.AsyncClient(timeout=90) as client:
                    resp = await client.post(url, data={"data": query}, headers=_HEADERS)
            if resp.status_code == 200:
                try:
                    return resp.json()
                except ValueError:
                    # Зеркала иногда отвечают 200 с HTML-страницей вместо JSON — пробуем другой сервер.
                    last = LocationError(f"{url} вернул не JSON")
                    continue
            if resp.status_code in (429, 502, 503, 504):
                last = LocationError(f"Overpass перегружен (статус {resp.status_code})")
            else:
                raise LocationError(f"Overpass вернул статус {resp.status_code}")
        except httpx.HTTPError as e:
            last = LocationError(f"Overpass недоступен: {e}")
        if attempt < len(OVERPASS_ATTEMPTS) - 1:
            await asyncio.sleep(min(2 * (attempt + 1), 8))
    raise last or LocationError("Overpass: неизвестная ошибка")


def _category(tags: dict) -> str | None:
    if tags.get("railway") == "subway_entrance" or tags.get("station") == "subway":
        return "metro"
    if tags.get("railway") == "station":
        return "rail"
    if tags.get("highway") == "bus_stop" or tags.get("railway") == "tram_stop":
        return "stop"
    amenity = tags.get("amenity")
    if amenity in ("cafe", "restaurant", "fast_food"):
        return "food"
    if amenity in ("bank", "pharmacy", "parking"):
        return amenity
    if amenity in ("school", "kindergarten"):
        return "school"
    if amenity in ("clinic", "hospital"):
        return "medical"
    if tags.get("shop") in ("supermarket", "convenience", "mall"):
        return "shop"
    if tags.get("leisure") == "park":
        return "park"
    return None


def summarize(elements: list[dict], lat: float, lng: float, radius_m: int) -> dict:
    """Сводка по элементам Overpass: ближайшие объекты по категориям и количества.
    Отдельной функцией, чтобы тестировать без сети."""
    nearest: dict[str, dict] = {}
    counts_near: dict[str, int] = {}
    counts_radius: dict[str, int] = {}
    metro_names: list[tuple[float, str]] = []
    for el in elements:
        tags = el.get("tags") or {}
        cat = _category(tags)
        if not cat:
            continue
        p_lat = el.get("lat") or (el.get("center") or {}).get("lat")
        p_lng = el.get("lon") or (el.get("center") or {}).get("lon")
        if p_lat is None or p_lng is None:
            continue
        d = haversine_m(lat, lng, p_lat, p_lng)
        if d > radius_m:
            continue
        counts_radius[cat] = counts_radius.get(cat, 0) + 1
        if d <= NEAR_M:
            counts_near[cat] = counts_near.get(cat, 0) + 1
        name = tags.get("name") or ""
        if cat == "metro" and tags.get("station") == "subway" and name:
            metro_names.append((d, name))
        if cat not in nearest or d < nearest[cat]["distance_m"]:
            nearest[cat] = {"name": name, "distance_m": round(d), "lat": p_lat, "lng": p_lng}
    # Вход в метро обычно без названия станции — берём имя ближайшей станции.
    if "metro" in nearest and metro_names and not nearest["metro"]["name"]:
        nearest["metro"]["name"] = min(metro_names)[1]
    return {
        "fetched_at": time.time(),
        "radius_m": radius_m,
        "nearest": nearest,
        "counts_near": counts_near,
        "counts_radius": counts_radius,
    }


async def fetch_surroundings(lat: float, lng: float, radius_m: int) -> dict:
    around = f"(around:{radius_m},{lat},{lng})"
    query = f"""
    [out:json][timeout:60];
    (
      node["railway"="subway_entrance"]{around};
      node["station"="subway"]{around};
      node["railway"="station"]{around};
      node["highway"="bus_stop"]{around};
      node["railway"="tram_stop"]{around};
      nwr["amenity"~"^(cafe|restaurant|fast_food|bank|pharmacy|school|kindergarten|clinic|hospital|parking)$"]{around};
      nwr["shop"~"^(supermarket|convenience|mall)$"]{around};
      nwr["leisure"="park"]{around};
    );
    out center tags;
    """
    data = await _overpass(query)
    return summarize(data.get("elements", []), lat, lng, radius_m)


async def geocode(address: str) -> dict | None:
    try:
        return await nominatim_client.geocode(address)
    except nominatim_client.NominatimError as e:
        raise LocationError(str(e)) from e


# --- представление окружения в отчёте и на публичной странице ---


def walkability(loc: dict) -> float:
    """0–10: транспорт (до 4), повседневная инфраструктура в 500 м (до 4), парки и школы (до 2).
    Эвристика для сравнения объектов между собой, не официальный индекс."""
    near = loc.get("nearest", {})
    cn = loc.get("counts_near", {})
    cr = loc.get("counts_radius", {})

    def dist(cat: str) -> float:
        return near.get(cat, {}).get("distance_m", math.inf)

    if dist("metro") <= 500:
        transit = 4.0
    elif dist("metro") <= 1000:
        transit = 3.0
    elif dist("stop") <= 300:
        transit = 2.5
    elif dist("stop") <= 600 or dist("rail") <= 1000:
        transit = 1.5
    else:
        transit = 0.0

    daily = sum(cn.get(c, 0) for c in ("food", "shop", "bank", "pharmacy"))
    amenities = 4.0 if daily >= 20 else 3.0 if daily >= 10 else 2.0 if daily >= 5 else 1.0 if daily >= 1 else 0.0
    social = (1.0 if cr.get("park") else 0.0) + (1.0 if cr.get("school") else 0.0)
    return round(transit + amenities + social, 1)


def nearest_transit(loc: dict) -> tuple[str, dict] | None:
    near = loc.get("nearest", {})
    for cat in ("metro", "rail", "stop"):
        item = near.get(cat)
        if item and (cat != "rail" or item["distance_m"] <= 1500):
            if cat == "stop" and "metro" in near and near["metro"]["distance_m"] <= 1000:
                continue
            return cat, item
    return None


_TRANSIT_TITLE = {"metro": "Метро", "rail": "Ж/д станция", "stop": "Остановка"}


def transit_title(cat: str, item: dict) -> str:
    name = f" «{item['name']}»" if cat == "metro" and item.get("name") else ""
    return f"{_TRANSIT_TITLE[cat]}{name} · {item['distance_m']} м"


def pills(loc: dict) -> list[str]:
    cn = loc.get("counts_near", {})
    cr = loc.get("counts_radius", {})
    out: list[str] = []
    if cn.get("food"):
        out.append(f"{cn['food']} кафе")
    if cn.get("shop"):
        n = cn["shop"]
        out.append(f"{n} {fmt.plural(n, 'магазин', 'магазина', 'магазинов')}")
    if cn.get("bank"):
        n = cn["bank"]
        out.append(f"{n} {fmt.plural(n, 'банк', 'банка', 'банков')}")
    if cn.get("parking"):
        out.append("Парковка рядом")
    if cn.get("stop"):
        out.append(f"Остановки {cn['stop']}")
    if cr.get("school"):
        out.append("Школы и сады рядом")
    if cr.get("park"):
        out.append("Парк рядом")
    return out[:6]


def pins(loc: dict, lat: float, lng: float, label: str) -> list[dict]:
    """Схематичные метки для карты публичной страницы (проценты внутри блока), как в макете:
    объект в центре, вокруг до трёх заметных мест по их реальному направлению и расстоянию."""
    near = loc.get("nearest", {})
    chosen: list[tuple[str, dict]] = []
    transit = nearest_transit(loc)
    if transit:
        chosen.append((transit_title(*transit), transit[1]))
    for cat, title in (("park", "Парк"), ("parking", "Парковка"), ("school", "Школа"), ("shop", "Магазин")):
        if len(chosen) >= 3:
            break
        if cat in near:
            chosen.append((f"{title} · {near[cat]['distance_m']} м", near[cat]))
    out = [{"label": label, "left": 50.0, "top": 54.0, "good": False}]
    if not chosen:
        return out
    scale = max(item["distance_m"] for _, item in chosen) * 1.15 or 1
    for title, item in chosen:
        dy = (item["lat"] - lat) * 111_320
        dx = (item["lng"] - lng) * 111_320 * math.cos(math.radians(lat))
        left = min(92.0, max(8.0, 50 + dx / scale * 40))
        top = min(90.0, max(10.0, 54 - dy / scale * 40))
        out.append({"label": title, "left": round(left, 1), "top": round(top, 1), "good": True})
    return out
