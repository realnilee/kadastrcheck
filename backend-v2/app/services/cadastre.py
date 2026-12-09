"""Данные ЕГРН по кадастровому номеру (GET /api/cadastre/{номер}) — для автозаполнения мастера.

Порядок источников:
1. НСПД (nspd.gov.ru, неофициальный API Публичной кадастровой карты) — один точечный запрос по
   номеру вместо сеточного опроса старого backend/cadastre_client.py (как предлагал Павел в плане
   MVP). Даёт адрес, площадь, назначение, кадастровую стоимость. РАБОТАЕТ ТОЛЬКО С РОССИЙСКОГО IP:
   с VPN/зарубежного адреса соединение обрывается (проверено 2026-12, см. PROJECT_CONTEXT.md, 4.4).
   Названия полей ответа взяты по открытым инструментам (rosreestr2coord, mcp-rosreestr), поэтому
   разбор защитный: берём первое из нескольких возможных имён, лишнего не придумываем.
2. DaData findById/address — если задан DADATA_API_KEY: по кадастровому номеру даёт только адрес
   и координаты, зато работает из любой сети.
Ни один источник не ответил — честная причина в ответе; поле остаётся ручным, ничего не ломается.
"""

import logging
import re
import time

import httpx

from .. import config
from ..field_config import parse_number

log = logging.getLogger("kadastrio.cadastre")

CADASTRAL_RE = re.compile(r"^\d{2}:\d{2}:\d{6,7}:\d+$")

NSPD_SEARCH_URL = "https://nspd.gov.ru/api/geoportal/v2/search/geoportal"
NSPD_TIMEOUT_S = 7
_NSPD_HEADERS = {
    "accept": "*/*",
    "accept-language": "ru-RU,ru;q=0.9",
    "referer": "https://nspd.gov.ru/map?thematic=PKK",
    "origin": "https://nspd.gov.ru",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
}
DADATA_FIND_URL = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/findById/address"

CACHE_TTL_S = 24 * 3600
_cache: dict[str, tuple[float, dict]] = {}

NSPD_UNAVAILABLE = (
    "Росреестр (НСПД) недоступен с этого подключения: он отвечает только российским адресам. "
    "Выключите VPN на компьютере с сервером или введите данные вручную."
)

# Возможные имена полей в ответе НСПД: первое непустое значение побеждает.
_FIELDS = {
    "address": ("readable_address", "address", "location"),
    "area_m2": ("build_record_area", "land_record_area", "area", "specified_area", "declared_area",
                "area_value", "land_record_area_value"),
    "purpose": ("purpose", "params_purpose", "permitted_use_established_by_document", "land_record_permitted_use"),
    "object_type": ("build_record_type_value", "params_type", "object_type", "land_record_type"),
    "land_category": ("land_record_category_type", "land_category"),
    "cadastral_cost": ("cost_value", "cadastral_cost"),
    "floors": ("floors", "params_floors"),
    "year_built": ("year_built", "params_year_built"),
    "status": ("status",),
}


class CadastreUnavailable(Exception):
    pass


def _first(options: dict, keys: tuple[str, ...]):
    for k in keys:
        v = options.get(k)
        if v not in (None, "", "-"):
            return v
    return None


def parse_nspd(data: dict, number: str) -> dict | None:
    """Ответ поиска НСПД → наши поля. Отдельной функцией, чтобы проверять без сети."""
    features = ((data or {}).get("data") or {}).get("features") or []
    # Поиск по номеру может вернуть и сам объект, и связанные (участок под зданием) — берём совпавший
    chosen = None
    for f in features:
        props = f.get("properties") or {}
        opts = props.get("options") or {}
        if (opts.get("cad_num") or props.get("descr") or props.get("label")) == number:
            chosen = f
            break
    if chosen is None and features:
        chosen = features[0]
    if chosen is None:
        return None
    props = chosen.get("properties") or {}
    opts = props.get("options") or {}
    out = {key: _first(opts, names) for key, names in _FIELDS.items()}
    out["area_m2"] = parse_number(out["area_m2"]) if out["area_m2"] is not None else None
    out["cadastral_cost"] = parse_number(out["cadastral_cost"]) if out["cadastral_cost"] is not None else None
    out["category"] = props.get("categoryName")
    out["cadastral"] = opts.get("cad_num") or props.get("descr") or number
    return out


async def _nspd(number: str) -> dict | None:
    try:
        async with httpx.AsyncClient(timeout=NSPD_TIMEOUT_S) as client:
            resp = await client.get(
                NSPD_SEARCH_URL, params={"thematicSearchId": 1, "query": number}, headers=_NSPD_HEADERS
            )
    except httpx.HTTPError as e:
        raise CadastreUnavailable(type(e).__name__) from e
    if resp.status_code in (403, 429) or resp.status_code >= 500:
        raise CadastreUnavailable(f"статус {resp.status_code}")
    if resp.status_code == 404:
        return None
    try:
        return parse_nspd(resp.json(), number)
    except ValueError as e:
        raise CadastreUnavailable("ответ не JSON") from e


async def _dadata(number: str) -> dict | None:
    async with httpx.AsyncClient(timeout=4) as client:
        resp = await client.post(
            DADATA_FIND_URL,
            json={"query": number},
            headers={"Authorization": f"Token {config.DADATA_API_KEY}", "Accept": "application/json"},
        )
    if resp.status_code != 200:
        raise CadastreUnavailable(f"DaData: статус {resp.status_code}")
    suggestions = resp.json().get("suggestions") or []
    if not suggestions:
        return None
    s = suggestions[0]
    d = s.get("data") or {}
    return {
        "address": s.get("value"),
        "lat": float(d["geo_lat"]) if d.get("geo_lat") else None,
        "lng": float(d["geo_lon"]) if d.get("geo_lon") else None,
        "cadastral": number,
    }


async def lookup(number: str) -> dict:
    """{"found": bool, "source": str|None, "data": {...}|None, "message": str|None}"""
    number = number.strip()
    hit = _cache.get(number)
    if hit and time.monotonic() - hit[0] < CACHE_TTL_S:
        return hit[1]

    reasons: list[str] = []
    result: dict | None = None
    if config.CADASTRE_NSPD:
        try:
            data = await _nspd(number)
            result = {"found": data is not None, "source": "НСПД (Росреестр)", "data": data,
                      "message": None if data else "В ЕГРН объект с таким номером не найден. Проверьте номер."}
        except CadastreUnavailable as e:
            log.info("НСПД недоступен: %s", e)
            reasons.append(NSPD_UNAVAILABLE)
    if (result is None or not result["found"]) and config.DADATA_API_KEY:
        try:
            data = await _dadata(number)
            if data:
                result = {"found": True, "source": "DaData (только адрес)", "data": data,
                          "message": "Площадь и назначение доступны только из Росреестра." if reasons else None}
        except (httpx.HTTPError, CadastreUnavailable, ValueError) as e:
            log.info("DaData по кадастровому номеру не ответил: %s", e)
    if result is None:
        result = {"found": False, "source": None, "data": None,
                  "message": " ".join(reasons) or "Сервисы кадастровых данных не настроены."}
    # Неудачи из-за сети не кэшируем: после выключения VPN запрос должен сработать сразу
    if result["found"] or result["source"]:
        _cache[number] = (time.monotonic(), result)
    return result


def reset() -> None:
    _cache.clear()
