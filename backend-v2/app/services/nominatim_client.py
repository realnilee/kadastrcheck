"""Геокодинг адреса через Nominatim (OSM). Скопировано из backend/app/services/nominatim_client.py
с тем же главным правилом: ОДНА общая очередь на все запросы процесса, не чаще 1 запроса в
1.1 секунды — это требование политики Nominatim, превышение грозит блокировкой по IP."""

import asyncio
import re
import time

import httpx

NOMINATIM_BASE = "https://nominatim.openstreetmap.org"
_HEADERS = {"User-Agent": "kadastrio/0.1 (real-estate listing assistant)"}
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


# Nominatim плохо понимает русские сокращения: «Московский пр., 171» не находится,
# а «Московский проспект, 171» — находится. Раскрываем их во втором варианте запроса.
_ABBREVIATIONS = [
    (r"(?<!\w)ул\.\s*", "улица "), (r"(?<!\w)пр-т\.?\s*", "проспект "), (r"(?<!\w)просп\.\s*", "проспект "),
    (r"(?<!\w)пр\.\s*", "проспект "), (r"(?<!\w)пер\.\s*", "переулок "), (r"(?<!\w)ш\.\s*", "шоссе "),
    (r"(?<!\w)наб\.\s*", "набережная "), (r"(?<!\w)б-р\s*", "бульвар "), (r"(?<!\w)пл\.\s*", "площадь "),
    (r"(?<!\w)обл\.\s*", "область "), (r"(?<!\w)г\.\s*", ""), (r"(?<!\w)д\.\s*", ""), (r"(?<!\w)пос\.\s*", ""),
]


def address_variants(address: str) -> list[str]:
    expanded = address
    for pattern, repl in _ABBREVIATIONS:
        expanded = re.sub(pattern, repl, expanded, flags=re.IGNORECASE)
    expanded = re.sub(r"\s+,", ",", " ".join(expanded.split()))
    variants = [address]
    if expanded != address:
        variants.append(expanded)
    return variants


# Слова-типы улиц, которые не участвуют в сравнении названий: «Тверская улица» == «ул. Тверская».
_STREET_TYPES = {
    "улица", "ул", "проспект", "пр", "пр-т", "просп", "переулок", "пер", "шоссе", "ш", "бульвар", "б-р",
    "набережная", "наб", "площадь", "пл", "проезд", "тупик", "аллея", "линия", "микрорайон", "мкр",
}
_HOUSE = re.compile(r"^(?:д\.?\s*)?(\d+[а-яa-z]?(?:\s*(?:к|корп|стр|с)\.?\s*\d+)?)$", re.IGNORECASE)


def _core(name: str) -> str:
    words = re.findall(r"[0-9a-zа-яё-]+", name.lower().replace("ё", "е"))
    return " ".join(w for w in words if w not in _STREET_TYPES)


def parse_address(address: str) -> dict | None:
    """«Москва, ул. Тверская, 18» -> {"city": "Москва", "street": "ул. Тверская", "house": "18"}.
    None, если адрес не в виде «город, улица, дом» (тогда только свободный поиск)."""
    parts = [p.strip() for p in address.split(",") if p.strip()]
    if len(parts) < 3:
        return None
    m = _HOUSE.match(parts[-1])
    if not m:
        return None
    return {"city": re.sub(r"^г\.\s*", "", parts[0]), "street": ", ".join(parts[1:-1]), "house": m.group(1)}


def _score(candidate: dict, parsed: dict | None) -> int:
    """2 — совпала улица, +1 — совпал номер дома. Без разбора адреса — 0."""
    if not parsed:
        return 0
    addr = candidate.get("address", {})
    road = addr.get("road") or addr.get("pedestrian") or addr.get("square") or ""
    score = 0
    if road and _core(road) == _core(parsed["street"]):
        score += 2
    house = (addr.get("house_number") or "").lower().replace(" ", "")
    if house and house == parsed["house"].lower().replace(" ", ""):
        score += 1
    return score


def _to_result(c: dict, exact: bool) -> dict:
    return {
        "lat": float(c["lat"]),
        "lng": float(c["lon"]),
        "display_name": c.get("display_name", ""),
        "address": c.get("address", {}),
        "exact": exact,
    }


async def geocode(address: str) -> dict | None:
    """Лучшее совпадение по России: {"lat", "lng", "display_name", "address", "exact"} или None.

    Свободный поиск Nominatim нечёткий: на «Москва, ул. Тверская, 18» он возвращал
    «1-я Тверская-Ямская, 18» — на публичной странице оказывались бы чужое метро и расстояния.
    Поэтому сначала структурированный запрос (город/улица/дом), затем свободный, и из
    нескольких кандидатов выбирается тот, у которого совпадают улица и дом. exact=False —
    совпадение приблизительное (улица или дом не совпали): координаты есть, но их стоит проверить."""
    parsed = parse_address(address)
    best: tuple[int, dict] | None = None
    queries: list[dict] = []
    if parsed:
        street = address_variants(parsed["street"])[-1]
        queries.append({"street": f"{parsed['house']} {street}", "city": parsed["city"]})
    queries += [{"q": v} for v in address_variants(address)]
    for query in queries:
        for c in await _search(query):
            s = _score(c, parsed)
            if best is None or s > best[0]:
                best = (s, c)
            if s == 3:
                return _to_result(c, exact=True)
    if best is None:
        return None
    return _to_result(best[1], exact=parsed is None or best[0] == 3)


async def _search(query: dict) -> list[dict]:
    await _throttle()
    params = {
        **query,
        "format": "jsonv2",
        "limit": 5,
        "countrycodes": "ru",
        "addressdetails": 1,
        "accept-language": "ru",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(f"{NOMINATIM_BASE}/search", params=params, headers=_HEADERS)
    except httpx.HTTPError as e:
        raise NominatimError(f"Nominatim недоступен: {e}") from e
    if resp.status_code != 200:
        raise NominatimError(f"Nominatim вернул статус {resp.status_code}")
    data = resp.json()
    return data if isinstance(data, list) else []
