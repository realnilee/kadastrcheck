"""Оценка ставки аренды. В открытом доступе в РФ нет бесплатного API с реальными
ставками аренды (ЦИАН/Авито закрыты для автоматического сбора), поэтому используется
комбинация: точечная справочная таблица по районам для нескольких крупнейших городов
(где есть) + оценка по удалённости от центра БЛИЖАЙШЕГО зарегистрированного города
(работает для ЛЮБОЙ точки, включая города-спутники вроде Красногорска или
Зеленоградска — для них отдельного списка нет, оценка естественно получается ниже,
чем в центре ближайшего крупного города, просто за счёт расстояния) + возможность
ручного ввода пользователем, который перекрывает всё остальное.

Регистр городов (app/data/rent_reference.json) сейчас покрывает Москву, Петербург
и крупнейшие города-миллионники/около-миллионники РФ. Для города, которого нет в
регистре (и рядом с которым в радиусе MAX_CITY_INFLUENCE_RADIUS_KM нет ни одного
зарегистрированного города), используется единственный плоский other_city_default.
"""

import json

from .. import config
from . import nominatim_client
from .geo_utils import haversine_distance_m

with open(config.RENT_REFERENCE_PATH, encoding="utf-8") as f:
    _REFERENCE = json.load(f)

# Города дальше этого расстояния от ближайшего зарегистрированного центра считаются
# вне зоны его влияния — используется plain other_city_default, а не экстраполяция
# кривой затухания в бесконечность (которая на большом расстоянии даёт бессмысленно
# низкие числа).
MAX_CITY_INFLUENCE_RADIUS_KM = 80.0

# Относительное затухание цены с расстоянием от центра (доля от center_rent) —
# одна кривая на все города, калибровалась изначально на Москве (0км=100%,
# 3км=~72%, ... 45км=~12%) и переиспользуется для всех остальных городов,
# масштabируясь под их собственный center_rent. Это приближение, не точная
# статистика — форма затухания в разных городах отличается, но для MVP общая
# форма разумна (цены везде падают по мере удаления от центра).
_DECAY_CURVE: list[tuple[float, float]] = [
    (0, 1.0),
    (3, 0.722),
    (6, 0.5),
    (10, 0.356),
    (15, 0.267),
    (20, 0.211),
    (30, 0.156),
    (45, 0.122),
]


def _decay_fraction(distance_km: float) -> float:
    points = _DECAY_CURVE
    if distance_km <= points[0][0]:
        return points[0][1]
    if distance_km >= points[-1][0]:
        return points[-1][1]
    for (d1, f1), (d2, f2) in zip(points, points[1:]):
        if d1 <= distance_km <= d2:
            t = (distance_km - d1) / (d2 - d1)
            return f1 + t * (f2 - f1)
    return points[-1][1]


def _normalize(name: str) -> str:
    return name.strip().lower()


_CITY_LOOKUP = {_normalize(name): (name, profile) for name, profile in _REFERENCE["cities"].items()}


async def _reverse_geocode_district(lat: float, lng: float) -> tuple[str | None, str | None]:
    """Возвращает (район/город из адреса, город) через Nominatim, проксируется через
    общий клиент (nominatim_client) — та же общая на все запросы очередь, что и у
    геокодинга в routers/geocoding.py, иначе автоподбор по району (до 40 точек
    последовательно, каждая со своим вызовом estimate_rent) легко превысил бы лимит
    Nominatim в 1 запрос/сек сам по себе, без какого-либо участия фронтенда."""
    try:
        data = await nominatim_client.reverse(lat, lng, zoom=14, addressdetails=True)
    except nominatim_client.NominatimError:
        return None, None
    address = data.get("address", {})
    district = (
        address.get("suburb")
        or address.get("city_district")
        or address.get("borough")
        or address.get("neighbourhood")
    )
    city = address.get("city") or address.get("town")
    return district, city


def _find_nearest_city(lat: float, lng: float) -> tuple[str, dict, float] | None:
    """Ближайший зарегистрированный город по РАССТОЯНИЮ, а не по совпадению названия —
    именно это даёт осмысленную оценку для городов-спутников без отдельного списка."""
    best: tuple[str, dict, float] | None = None
    for name, profile in _REFERENCE["cities"].items():
        center_lat, center_lng = profile["center"]
        distance_km = haversine_distance_m(lat, lng, center_lat, center_lng) / 1000
        if best is None or distance_km < best[2]:
            best = (name, profile, distance_km)
    return best


async def estimate_rent(lat: float, lng: float, rent_override: float | None) -> tuple[float, str]:
    if rent_override is not None:
        return rent_override, "user_override"

    district, city = await _reverse_geocode_district(lat, lng)

    # Точное совпадение города по названию -> пробуем точный район в его таблице
    # (точнее, чем формула, когда есть реальное совпадение).
    if city:
        match = _CITY_LOOKUP.get(_normalize(city))
        if match and district:
            _, profile = match
            for entry in profile.get("districts", []):
                if entry["district_keyword"].lower() in district.lower():
                    return float(entry["rent_per_m2_month"]), "reference_table"

    # Иначе — ближайший зарегистрированный город по расстоянию (может быть тот же
    # город без совпавшего района, либо соседний крупный город для спутника).
    nearest = _find_nearest_city(lat, lng)
    if nearest:
        _, profile, distance_km = nearest
        if distance_km <= MAX_CITY_INFLUENCE_RADIUS_KM:
            # Одна и та же относительная кривая затухания применяется к городам с
            # очень разным center_rent — для небольших городов на периферии это
            # давало абсурдно низкие числа (ниже плоского "неизвестный город"
            # дефолта). Город рядом с крупным центром не должен оцениваться хуже,
            # чем точка вообще вне зоны влияния любого зарегистрированного города.
            rent = max(profile["center_rent"] * _decay_fraction(distance_km), _REFERENCE["other_city_default"])
            return round(rent, -2), "distance_estimate"

    return float(_REFERENCE["other_city_default"]), "citywide_default"
