"""Фото объекта. Фронтенд уменьшает снимки в браузере (frontend-v2/lib/photos.ts, до 640 px)
и присылает их как data URL; здесь они проверяются и хранятся в SQLite, а наружу отдаются по
неугадываемой ссылке GET /api/photos/{id} — её можно ставить прямо в <img src>.

Для MVP этого достаточно (12 миниатюр на объект по ~100 КБ). При росте — вынести в файловое
или объектное хранилище, интерфейс (список ссылок в PropertyObject.photos) не изменится."""

import base64
import binascii
import re

from .. import config, db
from ..errors import ApiError

MAX_PHOTOS = 12
MAX_BYTES = 800_000
_DATA_URL = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)$")
_OWN_URL = re.compile(r"/api/photos/([A-Za-z0-9-]+)$")
_MAGIC = {
    "image/jpeg": lambda b: b[:3] == b"\xff\xd8\xff",
    "image/png": lambda b: b[:8] == b"\x89PNG\r\n\x1a\n",
    "image/webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP",
}


def url(photo_id: str) -> str:
    return f"{config.API_PUBLIC_URL}/api/photos/{photo_id}"


def urls(object_id: str) -> list[str]:
    return [url(p["id"]) for p in db.list_photos(object_id)]


def _decode(item: str, index: int) -> tuple[str, bytes]:
    m = _DATA_URL.match(item.strip())
    if not m:
        raise ApiError(422, "validation", "Фото должно быть картинкой JPEG, PNG или WebP", {"photos": f"Фото №{index + 1}: неверный формат"})
    mime = m.group(1)
    try:
        data = base64.b64decode(m.group(2), validate=False)
    except (binascii.Error, ValueError):
        raise ApiError(422, "validation", "Фото повреждено", {"photos": f"Фото №{index + 1}: не удалось прочитать"})
    if len(data) > MAX_BYTES:
        raise ApiError(422, "validation", "Фото слишком большое", {"photos": f"Фото №{index + 1}: больше {MAX_BYTES // 1000} КБ"})
    if not _MAGIC[mime](data):
        raise ApiError(422, "validation", "Файл не похож на картинку", {"photos": f"Фото №{index + 1}: это не {mime}"})
    return mime, data


def sync(object_id: str, items: list[str]) -> None:
    """items — итоговый список: ссылки на уже загруженные фото этого объекта и новые data URL."""
    if len(items) > MAX_PHOTOS:
        raise ApiError(422, "validation", f"Не больше {MAX_PHOTOS} фото", {"photos": f"Не больше {MAX_PHOTOS} фото"})
    existing = {p["id"] for p in db.list_photos(object_id)}
    keep: list[str] = []
    new: list[tuple[str, bytes]] = []
    for i, item in enumerate(items):
        own = _OWN_URL.search(item.strip())
        if own and not item.startswith("data:"):
            if own.group(1) in existing and own.group(1) not in keep:
                keep.append(own.group(1))
            continue  # чужая или несуществующая ссылка — молча пропускаем
        new.append(_decode(item, i))
    db.replace_photos(object_id, keep, new)
