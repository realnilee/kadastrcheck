"""Фоновая обработка объекта после сохранения (не черновика): адрес → координаты →
окружение из OSM → тексты модели. Без очереди задач, asyncio.create_task внутри процесса —
как jobs.py в старом backend/, этого хватает на масштаб MVP.

Две вещи, которые в старом проекте уже стреляли и здесь сделаны сразу:
- одна задача на объект: повторное сохранение во время обработки не запускает вторую
  параллельную, а ставит пометку «пересчитать после текущей»;
- статусы 'pending', оставшиеся от прерванного перезапуска (uvicorn --reload), при старте
  сбрасываются и задачи запускаются заново — иначе отчёт вечно «формировался» бы.
"""

import asyncio
import logging

from . import config, db
from .field_config import parse_number
from .services import ai_texts, llm_provider
from .services import location as loc_svc

log = logging.getLogger("kadastrio.jobs")

_running: dict[str, asyncio.Task] = {}
_rerun: set[str] = set()


def schedule(obj_id: str) -> None:
    if not config.BACKGROUND_JOBS:
        return
    task = _running.get(obj_id)
    if task and not task.done():
        _rerun.add(obj_id)
        return
    task = asyncio.create_task(_run(obj_id))
    _running[obj_id] = task

    def _done(_t: asyncio.Task) -> None:
        _running.pop(obj_id, None)
        if obj_id in _rerun:
            _rerun.discard(obj_id)
            schedule(obj_id)

    task.add_done_callback(_done)


async def _run(obj_id: str) -> None:
    try:
        await process(obj_id)
    except asyncio.CancelledError:
        raise
    except Exception:
        log.exception("Обработка объекта %s упала", obj_id)
        obj = db.get_object_any_owner(obj_id)
        if obj and obj["location_status"] == "pending":
            db.set_location_status(obj_id, "failed")
        if obj and obj["ai_status"] == "pending":
            db.set_ai_status(obj_id, "failed")


async def update_location(obj: dict, *, force: bool = False) -> None:
    address = (obj["values"].get("address") or "").strip()
    if not address:
        return
    up_to_date = obj["location_for_address"] == address and obj["location_status"] in ("ok", "not_found")
    if up_to_date and not force:
        return
    db.set_location_status(obj["id"], "pending")
    try:
        geo = _picked_coordinates(obj["values"], address) or await loc_svc.geocode(address)
    except loc_svc.LocationError as e:
        log.warning("Геокодинг %s не удался: %s", obj["id"], e)
        db.save_location(obj["id"], status="failed", address=address, lat=None, lng=None,
                         geocoded_address=None, location=None)
        return
    if geo is None:
        db.save_location(obj["id"], status="not_found", address=address, lat=None, lng=None,
                         geocoded_address=None, location=None)
        return
    try:
        surroundings = await loc_svc.fetch_surroundings(geo["lat"], geo["lng"], config.LOCATION_RADIUS_M)
    except loc_svc.LocationError as e:
        log.warning("Окружение %s не получено: %s", obj["id"], e)
        db.save_location(obj["id"], status="failed", address=address, lat=geo["lat"], lng=geo["lng"],
                         geocoded_address=geo["display_name"], location=None)
        return
    surroundings["geocoded"] = {
        "display_name": geo["display_name"], "address": geo["address"], "exact": geo.get("exact", True),
    }
    db.save_location(obj["id"], status="ok", address=address, lat=geo["lat"], lng=geo["lng"],
                     geocoded_address=geo["display_name"], location=surroundings)


def _picked_coordinates(values: dict, address: str) -> dict | None:
    """Адрес выбран из подсказки — координаты уже точные, геокодер (и его ошибки) не нужен."""
    lat, lng = parse_number(values.get("lat")), parse_number(values.get("lng"))
    if lat is None or lng is None:
        return None
    return {"lat": lat, "lng": lng, "display_name": address, "address": {}, "exact": True}


async def update_ai(obj: dict, *, force: bool = False) -> None:
    location = obj["location"] if obj["location_status"] == "ok" else None
    h = ai_texts.input_hash(obj["type"], obj["values"], location)
    if not force and obj["ai_input_hash"] == h and obj["ai_status"] == "ready":
        return
    db.set_ai_status(obj["id"], "pending")
    try:
        result = await ai_texts.generate(obj["type"], obj["values"], location)
    except (llm_provider.LlmError, ValueError) as e:
        log.warning("Тексты ИИ для %s не получены: %s", obj["id"], e)
        db.save_ai(obj["id"], status="failed", ai={"error": str(e)}, input_hash=h)
        return
    db.save_ai(obj["id"], status="ready", ai=result, input_hash=h)


async def process(obj_id: str, *, force_ai: bool = False) -> None:
    obj = db.get_object_any_owner(obj_id)
    if not obj or obj["status"] == "draft":
        return
    await update_location(obj)
    obj = db.get_object_any_owner(obj_id)
    if obj:
        await update_ai(obj, force=force_ai)


def recover_after_restart() -> None:
    for obj_id in db.objects_with_stuck_jobs():
        obj = db.get_object_any_owner(obj_id)
        if not obj:
            continue
        if obj["location_status"] == "pending":
            db.set_location_status(obj_id, "none")
        if obj["ai_status"] == "pending":
            db.set_ai_status(obj_id, "none")
        schedule(obj_id)
