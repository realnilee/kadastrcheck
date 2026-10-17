"""Клиент Nominatim (nominatim.openstreetmap.org) — бесплатный, без ключа, но с жёсткой
политикой использования: максимум 1 запрос/сек суммарно и обязательный содержательный
User-Agent (см. https://operations.osmfoundation.org/policies/nominatim/).

Раньше эти запросы шли прямо из браузера (lib/geo.ts, AddressSearch.tsx) — там лимит в
1 запрос/сек физически невозможно соблюсти честно: сервис общий на всех пользователей
продукта одновременно (несколько открытых вкладок, несколько человек сразу), а Nominatim
видит все запросы с разных браузеров как независимые — ни один из них не знает про
остальные. Превышение лимита рискует блокировкой по IP, которая была бы проблемой не
того, кто её вызвал, а вообще всех (у браузера может быть один NAT/прокси с другими
пользователями продукта). Проксируем через бэкенд, где легко держать ОДНУ общую на все
запросы очередь (см. _throttle) — тот же принцип, что уже применён к Overpass
(osm_client._SEMAPHORE).
"""

import asyncio
import time

import httpx

NOMINATIM_BASE = "https://nominatim.openstreetmap.org"
_HEADERS = {"User-Agent": "kadastrcheck/1.0 (geo-analytics self-serve product)"}

_MIN_INTERVAL_S = 1.1
_lock = asyncio.Lock()
_next_allowed_at = 0.0


class NominatimError(Exception):
    pass


async def _throttle() -> None:
    global _next_allowed_at
    async with _lock:
        now = time.monotonic()
        wait = _next_allowed_at - now
        if wait > 0:
            await asyncio.sleep(wait)
            now = time.monotonic()
        _next_allowed_at = now + _MIN_INTERVAL_S


async def _get(path: str, params: dict) -> dict | list:
    await _throttle()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{NOMINATIM_BASE}{path}", params=params, headers=_HEADERS)
    except httpx.HTTPError as e:
        raise NominatimError(f"Nominatim недоступен: {e}") from e
    if resp.status_code != 200:
        raise NominatimError(f"Nominatim вернул статус {resp.status_code}")
    return resp.json()


async def search(query: str, limit: int = 5) -> list[dict]:
    data = await _get("/search", {"q": query, "format": "json", "limit": limit, "accept-language": "ru"})
    return data if isinstance(data, list) else []


async def search_with_geojson(query: str) -> list[dict]:
    data = await _get(
        "/search",
        {"q": query, "format": "jsonv2", "polygon_geojson": 1, "limit": 1, "accept-language": "ru"},
    )
    return data if isinstance(data, list) else []


async def reverse(lat: float, lng: float, *, zoom: int | None = None, addressdetails: bool = False) -> dict:
    params = {"lat": lat, "lon": lng, "format": "jsonv2", "accept-language": "ru"}
    if zoom is not None:
        params["zoom"] = zoom
    if addressdetails:
        params["addressdetails"] = 1
    data = await _get("/reverse", params)
    return data if isinstance(data, dict) else {}
