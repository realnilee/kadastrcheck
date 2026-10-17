"""Оркестрация одного анализа локации — вынесена из routers/analyze.py, чтобы
переиспользоваться и одиночным эндпоинтом /api/analyze, и фоновым раннером
сравнения точек (jobs.py), без дублирования логики. Кэширование (db.get_cached/
set_cached) остаётся на стороне вызывающего кода (routers/analyze.py), а не здесь —
раннер сравнения намеренно НЕ использует кэш одиночного анализа по cache_key, чтобы
не путать семантику двух разных фич.
"""

import asyncio
import math
import time

from fastapi import HTTPException

from .. import schemas
from ..business_types import BUSINESS_TYPES, INFRA_OSM_TAGS, INFRA_OVERTURE_CATEGORIES
from . import (
    business_type_resolver,
    cadastre_client,
    llm_analysis,
    llm_provider,
    osm_client,
    overture_client,
    population,
    rent_estimator,
    scoring,
)
from .geo_utils import haversine_distance_m

# Условный буфер на депозит + первый месяц аренды при оценке стартовых расходов.
RENT_BUFFER_MONTHS = 2
# Если помещение уже с отделкой, считаем только мебель/оборудование — доля от полной
# стоимости ремонта "с нуля" (bt.fitout_cost_per_m2).
RENOVATION_READY_COST_SHARE = 0.3
# Сеточный опрос НСПД медленный (последовательные запросы с паузами) — не даём ему
# растягивать анализ до бесконечности, если что-то пошло не так.
CADASTRE_TIMEOUT_S = 45

# Жёсткий потолок на суммарное время OSM-запроса (включая его собственные ретраи —
# osm_client сам повторяет при 429/504 с паузами, в худшем случае это могло растягиваться
# на несколько минут на одну точку без какого-либо внешнего предела). При 40 точках
# подряд в автоподборе одна "плохая" точка не должна была раньше блокировать всё сравнение
# на неопределённое время — теперь ограничена, как и запрос к кадастру НСПД.
OSM_TIMEOUT_S = 90


def _place_key(p: dict) -> object:
    return p.get("id") or (p["name"], round(p["lat"], 5), round(p["lng"], 5))


def _dedupe_by_id(places: list[dict]) -> list[dict]:
    seen: set[object] = set()
    result = []
    for p in places:
        key = _place_key(p)
        if key in seen:
            continue
        seen.add(key)
        result.append(p)
    return result


def _exclude_duplicates(infra_places: list[dict], competitor_places: list[dict]) -> list[dict]:
    """Некоторые категории инфраструктуры (INFRA_OSM_TAGS/INFRA_OVERTURE_CATEGORIES в
    business_types.py) намеренно пересекаются с osm_tags/overture_categories какого-то
    конкретного типа бизнеса — например shop=supermarket одновременно и "конкурент"
    для типа "grocery", и обычная инфраструктура для всех остальных типов. Без этой
    фильтрации один и тот же физический супермаркет показывался бы на карте ДВАЖДЫ
    (как конкурент И как инфраструктура) именно для анализа продуктового магазина —
    держать списки тегов вручную непересекающимися было бы хрупко при любом новом
    типе бизнеса, поэтому фильтруем результат, а не входные списки тегов."""
    competitor_keys = {_place_key(p) for p in competitor_places}
    return [p for p in infra_places if _place_key(p) not in competitor_keys]


async def _competitor_points(
    lat: float,
    lng: float,
    radius_m: int,
    osm_tags: list[tuple[str, str]],
    overture_categories: list[str],
    *,
    fast: bool,
):
    # 2ГИС/Яндекс.Карты сознательно убраны из цепочки источников (искать по истории
    # git services/gis2_client.py и services/yandex_client.py, если понадобится
    # вернуть) — оба требуют платного доступа для автоматизированных запросов, а
    # Overture Maps (бесплатно, без ключа) на практике даёт заметно больше
    # конкурентов, чем голый OSM — см. overture_client.py. Overture пропускается в
    # быстром скрининге автоподбора — сам запрос стабильно занимает ~7с (задержка
    # на стороне Overture, не наша).
    if not fast:
        try:
            places = await overture_client.search_places(lat, lng, radius_m, overture_categories)
            if places:
                return places, "overture"
        except overture_client.OvertureError:
            pass
    try:
        places = await asyncio.wait_for(osm_client.fetch_poi_by_tags(lat, lng, radius_m, osm_tags), timeout=OSM_TIMEOUT_S)
    except (osm_client.OsmError, asyncio.TimeoutError):
        places = []
    return places, "osm_fallback"


async def _infra_points(lat: float, lng: float, radius_m: int, *, fast: bool):
    if not fast:
        try:
            places = await overture_client.search_places(lat, lng, radius_m, INFRA_OVERTURE_CATEGORIES)
            if places:
                return places, "overture"
        except overture_client.OvertureError:
            pass
    try:
        places = await asyncio.wait_for(osm_client.fetch_poi_by_tags(lat, lng, radius_m, INFRA_OSM_TAGS), timeout=OSM_TIMEOUT_S)
    except (osm_client.OsmError, asyncio.TimeoutError):
        places = []
    return places, "osm_fallback"


async def run_analysis(req: schemas.AnalyzeRequest, *, fast: bool = False) -> schemas.AnalyzeResponse:
    """fast=True пропускает кадастр НСПД (до 45с на точку) и AI-резюме — оба не участвуют
    в расчёте scores/баллов (только структурные метрики: население/конкуренты/аренда),
    так что для этапа отбора в автоподборе по району (jobs.py) это честное ускорение,
    а не урезание данных, влияющих на ранжирование."""
    warnings: list[str] = []
    custom_label = (req.custom_business_label or "").strip()

    if custom_label:
        try:
            bt = await business_type_resolver.resolve_custom_business_type(custom_label)
        except business_type_resolver.BusinessResolverError as e:
            warnings.append(
                f"Не удалось распознать свой тип бизнеса через LLM ({e}) — "
                "использован ближайший готовый тип из списка."
            )
            bt = BUSINESS_TYPES.get(req.business_type) or next(iter(BUSINESS_TYPES.values()))
    else:
        bt = BUSINESS_TYPES.get(req.business_type)
        if not bt:
            raise HTTPException(status_code=400, detail=f"Неизвестный тип бизнеса: {req.business_type}")

    # Раньше здесь было предупреждение "ни 2ГИС, ни Яндекс не настроены — данные из OSM
    # и могут быть неполными". Убрано: теперь при отсутствии обоих ключей система сначала
    # пробует Overture Maps (бесплатно, без ключа, заметно плотнее голого OSM — см.
    # overture_client.py) и только при его сбое/отсутствии данных откатывается на OSM.
    # Реальный источник для конкретного ответа виден в data_quality/data_provenance.

    empty_area_data = {
        "buildings": [],
        "office_buildings": [],
        "office_points": [],
        "transit": [],
        "road_length_m": 0.0,
    }
    (
        area_data,
        (competitor_places, competitors_source),
        (infra_places, infra_source),
        (rent_per_m2_month, rent_source),
        cadastre_objects,
    ) = await asyncio.gather(
        _safe(
            asyncio.wait_for(osm_client.fetch_area_data(req.lat, req.lng, req.radius_m), timeout=OSM_TIMEOUT_S),
            empty_area_data,
            "застройка/офисы/транспорт/дороги из OSM",
            warnings,
        ),
        _competitor_points(req.lat, req.lng, req.radius_m, bt.osm_tags, bt.overture_categories, fast=fast),
        _infra_points(req.lat, req.lng, req.radius_m, fast=fast),
        rent_estimator.estimate_rent(req.lat, req.lng, req.rent_override_per_m2),
        asyncio.sleep(0, result=None)
        if fast
        else _safe(
            asyncio.wait_for(
                cadastre_client.fetch_cadastral_objects_in_radius(req.lat, req.lng, req.radius_m),
                timeout=CADASTRE_TIMEOUT_S,
            ),
            None,
            "кадастр НСПД — экспериментальный, может не работать не с российского IP",
            warnings,
        ),
    )
    infra_places = _exclude_duplicates(infra_places, competitor_places)
    buildings = area_data["buildings"]
    office_buildings = area_data["office_buildings"]
    office_points = area_data["office_points"]
    transit = area_data["transit"]
    road_length_m = area_data["road_length_m"]

    population_estimate, residential_buildings_count = population.estimate_population(buildings)
    office_buildings_count = len(office_buildings) + len(office_points)
    office_audience_estimate = population.estimate_office_audience(office_buildings, len(office_points))

    area_km2 = math.pi * (req.radius_m / 1000) ** 2
    competitors_count = len(competitor_places)
    competitors_density_per_km2 = competitors_count / area_km2 if area_km2 > 0 else 0.0

    nearest_transit_distance_m = None
    if transit:
        nearest_transit_distance_m = min(
            haversine_distance_m(req.lat, req.lng, t["lat"], t["lng"]) for t in transit
        )

    cadastral_objects_count = len(cadastre_objects) if cadastre_objects is not None else None
    cadastral_total_declared_area_m2 = (
        sum(o["declared_area_m2"] for o in cadastre_objects if o.get("declared_area_m2"))
        if cadastre_objects
        else (0.0 if cadastre_objects is not None else None)
    )

    typical_area_m2 = req.rentable_area_m2 or bt.typical_area_m2
    area_source = "user_provided" if req.rentable_area_m2 else "business_type_default"
    estimated_monthly_rent = rent_per_m2_month * typical_area_m2
    fitout_cost_per_m2 = (
        bt.fitout_cost_per_m2 * RENOVATION_READY_COST_SHARE if req.has_renovation else bt.fitout_cost_per_m2
    )
    estimated_startup_cost = fitout_cost_per_m2 * typical_area_m2 + estimated_monthly_rent * RENT_BUFFER_MONTHS

    scores = scoring.compute_scores(
        population_estimate=population_estimate,
        office_audience_estimate=office_audience_estimate,
        transit_stops_count=len(transit),
        competitors_density_per_km2=competitors_density_per_km2,
        road_length_m=road_length_m,
        radius_m=req.radius_m,
        rent_per_m2_month=rent_per_m2_month,
    )

    metrics = schemas.Metrics(
        population_estimate=population_estimate,
        residential_buildings_count=residential_buildings_count,
        office_buildings_count=office_buildings_count,
        office_audience_estimate=office_audience_estimate,
        competitors_count=competitors_count,
        competitors_density_per_km2=round(competitors_density_per_km2, 2),
        infra_points_count=len(infra_places),
        transit_stops_count=len(transit),
        road_length_m=round(road_length_m, 1),
        rent_per_m2_month=rent_per_m2_month,
        rent_source=rent_source,
        typical_area_m2=typical_area_m2,
        area_source=area_source,
        has_renovation=req.has_renovation,
        estimated_monthly_rent=round(estimated_monthly_rent, 0),
        estimated_startup_cost=round(estimated_startup_cost, 0),
        cadastral_objects_count=cadastral_objects_count,
        cadastral_total_declared_area_m2=(
            round(cadastral_total_declared_area_m2, 1) if cadastral_total_declared_area_m2 is not None else None
        ),
        nearest_transit_distance_m=(
            round(nearest_transit_distance_m, 1) if nearest_transit_distance_m is not None else None
        ),
        **scores,
    )

    points: list[schemas.MapPoint] = []
    for p in competitor_places:
        points.append(_to_map_point(p, req.lat, req.lng, "competitor", _normalize_source(competitors_source)))
    for p in infra_places:
        points.append(_to_map_point(p, req.lat, req.lng, "infra", _normalize_source(infra_source)))
    for p in transit:
        points.append(_to_map_point(p, req.lat, req.lng, "transport", "osm"))
    for p in office_points:
        points.append(_to_map_point(p, req.lat, req.lng, "office", "osm"))
    for p in cadastre_objects or []:
        points.append(_to_map_point(p, req.lat, req.lng, "cadastre", "nspd"))

    if competitors_source == "osm_fallback" and not fast:
        warnings.append(
            "Overture Maps не дал результата для этого места (бесплатный источник "
            "без ключа, см. data_provenance) — конкуренты и инфраструктура получены "
            "из OSM, менее полного источника для РФ."
        )

    top_competitors = sorted(
        (c for c in competitor_places if c.get("review_count")),
        key=lambda c: c["review_count"],
        reverse=True,
    )[:5]

    if fast:
        llm_summary = "AI-резюме не создавалось на этапе быстрого отбора — появится, если точка попадёт в финал."
    else:
        try:
            llm_summary = await llm_analysis.generate_summary(
                {
                    "lat": req.lat,
                    "lng": req.lng,
                    "radius_m": req.radius_m,
                    "business_label": bt.label,
                    "data_source_note": "Overture Maps" if competitors_source == "overture" else "OpenStreetMap",
                    "top_competitors": top_competitors,
                    **metrics.model_dump(),
                }
            )
        except llm_provider.LlmError as e:
            warnings.append(f"Не удалось получить AI-резюме: {e}")
            llm_summary = (
                "AI-резюме недоступно: не удалось связаться с LLM-провайдером. "
                "Численные метрики ниже рассчитаны и доступны."
            )

    data_provenance = _build_data_provenance(
        area_data=area_data,
        empty_area_data=empty_area_data,
        competitors_source=competitors_source,
        infra_source=infra_source,
        rent_source=rent_source,
        cadastre_objects=cadastre_objects,
        fast=fast,
    )
    cost_breakdown = _build_cost_breakdown(
        rent_per_m2_month=rent_per_m2_month,
        typical_area_m2=typical_area_m2,
        area_source=area_source,
        has_renovation=req.has_renovation,
        rent_override_per_m2=req.rent_override_per_m2,
        fitout_cost_per_m2=fitout_cost_per_m2,
    )

    return schemas.AnalyzeResponse(
        metrics=metrics,
        points=points,
        llm_summary=llm_summary,
        data_quality=schemas.DataQuality(
            competitors_source=competitors_source,
            infra_source=infra_source,
            cadastre_available=cadastre_objects is not None,
            warnings=warnings,
        ),
        cached=False,
        data_provenance=data_provenance,
        cost_breakdown=cost_breakdown,
    )


def _build_data_provenance(
    *,
    area_data: dict,
    empty_area_data: dict,
    competitors_source: str,
    infra_source: str,
    rent_source: str,
    cadastre_objects: list | None,
    fast: bool,
) -> schemas.DataProvenance:
    """Откуда взялось каждое смысловое число в ответе и насколько ему можно доверять.
    На уровне категорий (не отдельных полей) — см. комментарий у DataProvenance в schemas.py."""
    now = time.time()
    population_ok = area_data is not empty_area_data  # _safe() возвращает тот же объект при сбое
    population = schemas.DataSourceInfo(
        source="OpenStreetMap (застройка в радиусе)",
        method="calculated",
        is_estimated=True,
        status="ok" if population_ok else "unavailable",
        fetched_at=now,
        error=None if population_ok else "Не удалось получить данные о застройке из OSM (Overpass)",
    )

    def _places_provenance(source: str, provider_name: str) -> schemas.DataSourceInfo:
        # "2gis"/"yandex" тут не встречаются у новых ответов (оба источника убраны
        # из цепочки — см. _competitor_points/_infra_points), но остаются валидными
        # значениями в schemas.py ради старых закэшированных ответов/сравнений.
        if source == "overture":
            return schemas.DataSourceInfo(
                source="Overture Maps Places (открытый датасет, Meta/Microsoft/Foursquare)",
                method="api",
                is_estimated=False,
                status="ok",
                fetched_at=now,
            )
        return schemas.DataSourceInfo(
            source=f"OpenStreetMap — резервный источник ({provider_name})",
            method="api",
            is_estimated=True,
            status="partial",
            fetched_at=now,
            error="Overture Maps не дал данных для этого места — покрытие организаций в OSM для РФ обычно менее полное.",
        )

    competitors = _places_provenance(competitors_source, "конкуренты")
    infra = _places_provenance(infra_source, "инфраструктура")

    rent_provenance_map: dict[str, tuple[str, bool, str]] = {
        "user_override": ("Введено пользователем", False, "ok"),
        "reference_table": ("Справочник по районам (ориентировочный, не биржевые данные)", True, "ok"),
        "distance_estimate": ("Модель затухания от центра ближайшего города", True, "partial"),
        "citywide_default": ("Средняя по городу (город вне справочника)", True, "insufficient_data"),
    }
    rent_name, rent_is_estimated, rent_status = rent_provenance_map.get(
        rent_source, (rent_source, True, "partial")
    )
    rent = schemas.DataSourceInfo(
        source=rent_name,
        method="user_input" if rent_source == "user_override" else "calculated",
        is_estimated=rent_is_estimated,
        status=rent_status,
        fetched_at=now,
    )

    if fast:
        cadastre = schemas.DataSourceInfo(
            source="НСПД (nspd.gov.ru)",
            method="unavailable",
            is_estimated=False,
            status="unavailable",
            fetched_at=now,
            error="Пропущено на этапе быстрого отбора — не влияет на балл, запрашивается только для финалистов.",
        )
    elif cadastre_objects is None:
        cadastre = schemas.DataSourceInfo(
            source="НСПД (nspd.gov.ru)",
            method="unavailable",
            is_estimated=False,
            status="unavailable",
            fetched_at=now,
            error="НСПД не ответил или недоступен с текущего IP (источник экспериментальный, работает не всегда).",
        )
    else:
        cadastre = schemas.DataSourceInfo(
            source="НСПД (nspd.gov.ru) — данные ЕГРН",
            method="api",
            is_estimated=False,
            status="ok",
            fetched_at=now,
        )

    return schemas.DataProvenance(
        population=population, competitors=competitors, infra=infra, rent=rent, cadastre=cadastre
    )


# Доли на статьи, для которых нет отдельного измеренного источника (нет данных, из
# которых можно было бы вывести именно долю ремонта vs оборудования или размер резерва
# "от чего-то") — честно помечены как допущение в CostBreakdown.assumptions, а не
# выдаются за измеренную величину.
_MISC_COST_SHARE = {"low": 0.03, "base": 0.05, "high": 0.08}
_CONTINGENCY_SHARE = {"low": 0.05, "base": 0.10, "high": 0.15}
_RENOVATION_MULTIPLIER = {"low": 0.8, "base": 1.0, "high": 1.3}


def _build_cost_breakdown(
    *,
    rent_per_m2_month: float,
    typical_area_m2: float,
    area_source: str,
    has_renovation: bool,
    rent_override_per_m2: float | None,
    fitout_cost_per_m2: float,
) -> schemas.CostBreakdown:
    monthly_rent = rent_per_m2_month * typical_area_m2
    # Депозит + первый месяц аренды — тот же смысл, что раньше был в RENT_BUFFER_MONTHS.
    security_deposit = monthly_rent * RENT_BUFFER_MONTHS

    scenarios = []
    for label in ("low", "base", "high"):
        renovation_cost = fitout_cost_per_m2 * typical_area_m2 * _RENOVATION_MULTIPLIER[label]
        # Оборудование не выделяем отдельной суммой — нет источника данных, из которого
        # можно честно вывести долю "ремонт vs оборудование" (см. bt.fitout_cost_per_m2
        # в business_types.py — это одна комбинированная оценка, не две раздельные).
        equipment_cost = 0.0
        misc_cost = (security_deposit + renovation_cost) * _MISC_COST_SHARE[label]
        contingency = (security_deposit + renovation_cost + misc_cost) * _CONTINGENCY_SHARE[label]
        one_time_total = security_deposit + renovation_cost + equipment_cost + misc_cost + contingency
        scenarios.append(
            schemas.CostScenario(
                label=label,
                monthly_rent=round(monthly_rent, 0),
                security_deposit=round(security_deposit, 0),
                renovation_cost=round(renovation_cost, 0),
                equipment_cost=round(equipment_cost, 0),
                misc_cost=round(misc_cost, 0),
                contingency=round(contingency, 0),
                one_time_total=round(one_time_total, 0),
                monthly_fixed_total=round(monthly_rent, 0),
            )
        )

    assumptions = [
        f"Аренда {'введена пользователем вручную' if rent_override_per_m2 is not None else 'оценена системой (не биржевые данные, см. происхождение данных)'}: {rent_per_m2_month:.0f} ₽/м²/мес, одинакова для всех трёх сценариев.",
        f"Площадь помещения {'введена пользователем' if area_source == 'user_provided' else 'взята как типичная для выбранного типа бизнеса'}: {typical_area_m2:.0f} м².",
        f"Ремонт/оборудование {'уменьшены (помещение уже с отделкой)' if has_renovation else 'по полной стоимости отделки с нуля'} — оценка по справочнику типов бизнеса, не коммерческое предложение подрядчика.",
        "Прочие расходы и резерв на непредвиденное — доля от суммы выше (3-8% и 5-15% по сценариям), это допущение для ориентира, а не измеренная величина.",
        "Ежемесячные постоянные расходы ниже включают только аренду — коммунальные платежи, зарплата и налоги не оцениваются (нет источника данных для них).",
    ]

    return schemas.CostBreakdown(scenarios=scenarios, assumptions=assumptions)


async def _safe(coro, default, label: str, warnings: list[str]):
    try:
        return await coro
    except Exception as e:
        warnings.append(f"Не удалось получить данные ({label}): {e}")
        return default


def _normalize_source(source: str) -> str:
    return "osm" if source == "osm_fallback" else source


def _to_map_point(p: dict, origin_lat: float, origin_lng: float, category: str, source: str) -> schemas.MapPoint:
    dist = haversine_distance_m(origin_lat, origin_lng, p["lat"], p["lng"])
    return schemas.MapPoint(
        lat=p["lat"],
        lng=p["lng"],
        name=p.get("name", ""),
        category=category,
        source=source,
        distance_m=round(dist, 1),
        rating=p.get("rating"),
        review_count=p.get("review_count"),
    )
