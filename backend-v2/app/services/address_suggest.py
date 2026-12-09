"""Подсказки адреса при вводе (GET /api/address/suggest).

Nominatim для этого использовать нельзя: его правила прямо запрещают автодополнение
(https://operations.osmfoundation.org/policies/nominatim/ — «Auto-complete search … must not»).
Поэтому:
1. DaData (suggestions.dadata.ru) — если задан DADATA_API_KEY. Российский сервис, понимает
   «тверская 7 мск», отдаёт координаты и часто кадастровый номер дома/квартиры. Бесплатно
   до 10 000 запросов в сутки после регистрации на dadata.ru.
2. Photon (photon.komoot.io) — без ключа, по данным OpenStreetMap, сделан для поиска при вводе.
   Бывает медленным (в проверке 2026-12 из-за VPN — до 30 с), поэтому короткий таймаут и
   «предохранитель»: после сбоя Photon на минуту не спрашиваем, чтобы поле не подвисало.
Ответы кэшируются: одинаковые запросы при наборе не уходят наружу повторно.
"""

import logging
import re
import time

import httpx

from .. import config

log = logging.getLogger("kadastrio.address")

DADATA_SUGGEST_URL = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/suggest/address"
PHOTON_URL = "https://photon.komoot.io/api/"
_HEADERS = {"User-Agent": "kadastrio/0.1 (real-estate listing assistant)"}

DADATA_TIMEOUT_S = 3
PHOTON_TIMEOUT_S = 4
PHOTON_COOLDOWN_S = 60
CACHE_TTL_S = 3600
CACHE_MAX = 1000

_cache: dict[str, tuple[float, list[dict]]] = {}


class SuggestUnavailable(Exception):
    """Сервис подсказок не ответил — это не то же самое, что «ничего не нашлось»."""
_photon_down_until = 0.0


def provider() -> str:
    return "dadata" if config.DADATA_API_KEY else "photon"


def _norm(q: str) -> str:
    return " ".join(re.sub(r"[^\w\s,./-]", " ", q.lower().replace("ё", "е")).split())


def _from_dadata(s: dict) -> dict:
    d = s.get("data") or {}
    lat, lng = d.get("geo_lat"), d.get("geo_lon")
    return {
        "value": s.get("value") or "",
        "lat": float(lat) if lat else None,
        "lng": float(lng) if lng else None,
        # дом найден точно — тогда координаты здания, а не центра улицы или города
        "exact": bool(d.get("house")) and d.get("qc_geo") in ("0", 0, None),
        "cadastral": d.get("flat_cadnum") or d.get("house_cadnum") or None,
        "source": "DaData",
    }


async def _dadata(q: str, limit: int) -> list[dict]:
    async with httpx.AsyncClient(timeout=DADATA_TIMEOUT_S) as client:
        resp = await client.post(
            DADATA_SUGGEST_URL,
            json={"query": q, "count": limit},
            headers={"Authorization": f"Token {config.DADATA_API_KEY}", "Accept": "application/json"},
        )
    if resp.status_code != 200:
        raise RuntimeError(f"DaData вернул статус {resp.status_code}")
    return [_from_dadata(s) for s in resp.json().get("suggestions", [])]


def _photon_value(p: dict) -> str:
    street = p.get("street") or (p.get("name") if p.get("osm_key") in ("highway", "place") else None)
    parts = [p.get("city") or p.get("town") or p.get("village") or p.get("state")]
    if street:
        parts.append(street)
    if p.get("housenumber"):
        parts.append(p["housenumber"])
    elif p.get("name") and p.get("name") != street and p.get("name") not in parts:
        parts.append(p["name"])
    return ", ".join(x for x in parts if x)


def _from_photon(f: dict) -> dict | None:
    p = f.get("properties") or {}
    if p.get("countrycode") not in (None, "RU"):
        return None
    coords = (f.get("geometry") or {}).get("coordinates") or [None, None]
    value = _photon_value(p)
    if not value:
        return None
    return {
        "value": value,
        "lat": coords[1],
        "lng": coords[0],
        "exact": bool(p.get("housenumber")),
        "cadastral": None,
        "source": "OpenStreetMap",
    }


async def _photon(q: str, limit: int) -> list[dict]:
    global _photon_down_until
    if time.monotonic() < _photon_down_until:
        raise SuggestUnavailable("Photon временно выключен после сбоя")
    try:
        async with httpx.AsyncClient(timeout=PHOTON_TIMEOUT_S) as client:
            # Смещение к центру России и запас в лимите: зарубежные совпадения отбрасываем
            resp = await client.get(
                PHOTON_URL,
                params={"q": q, "limit": limit * 2, "lat": 55.75, "lon": 37.62},
                headers=_HEADERS,
            )
        resp.raise_for_status()
    except (httpx.HTTPError, ValueError) as e:
        _photon_down_until = time.monotonic() + PHOTON_COOLDOWN_S
        log.warning("Photon не ответил (%s), подсказки адреса на минуту выключены", type(e).__name__)
        raise SuggestUnavailable(type(e).__name__) from e
    out: list[dict] = []
    seen: set[str] = set()
    for f in resp.json().get("features", []):
        item = _from_photon(f)
        if item and item["value"] not in seen:
            seen.add(item["value"])
            out.append(item)
    return out[:limit]


async def suggest(q: str, limit: int = 6) -> list[dict]:
    key = f"{provider()}:{_norm(q)}:{limit}"
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
        return hit[1]
    if config.DADATA_API_KEY:
        try:
            result = await _dadata(q, limit)
        except (httpx.HTTPError, RuntimeError, ValueError) as e:
            log.warning("DaData не ответил (%s), пробую Photon", e)
            result = await _photon(q, limit)
    else:
        result = await _photon(q, limit)
    if len(_cache) >= CACHE_MAX:
        _cache.clear()
    _cache[key] = (time.monotonic(), result)
    return result


def reset() -> None:
    global _photon_down_until
    _cache.clear()
    _photon_down_until = 0.0
