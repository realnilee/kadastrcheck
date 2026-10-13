"""Оркестрация одного анализа локации — вынесена из routers/analyze.py, чтобы
переиспользоваться и одиночным эндпоинтом /api/analyze, и фоновым раннером
сравнения точек (jobs.py), без дублирования логики. Кэширование (db.get_cached/
set_cached) остаётся на стороне вызывающего кода (routers/analyze.py), а не здесь —
раннер сравнения намеренно НЕ использует кэш одиночного анализа по cache_key, чтобы
не путать семантику двух разных фич.
"""

import asyncio
import math

from fastapi import HTTPException

from .. import config, schemas
from ..business_types import BUSINESS_TYPES, INFRA_OSM_TAGS, INFRA_QUERIES
from . import (
    business_type_resolver,
    cadastre_client,
    gis2_client,
    llm_analysis,
    llm_provider,
    osm_client,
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

# Лимит результатов на один поисковый термин 2ГИС — несколько терминов на тип бизнеса
# (см. business_types.py) всё равно дают хорошее покрытие в сумме, а это ограничивает
# худший случай по числу запросов/страниц на один анализ.
GIS2_PER_QUERY_LIMIT = 30


def _dedupe_by_id(places: list[dict]) -> list[dict]:
    seen: set[object] = set()
    result = []
    for p in places:
        key = p.get("id") or (p["name"], round(p["lat"], 5), round(p["lng"], 5))
        if key in seen:
            continue
        seen.add(key)
        result.append(p)
    return result


async def _competitor_points(lat: float, lng: float, radius_m: int, queries: list[str], osm_tags: list[tuple[str, str]]):
    if config.GIS2_API_KEY:
        try:
            batches = await asyncio.gather(
                *(gis2_client.search_places(lat, lng, radius_m, q, limit=GIS2_PER_QUERY_LIMIT) for q in queries)
            )
            places = _dedupe_by_id([p for batch in batches for p in batch])
            return places, "2gis"
        except gis2_client.Gis2Error:
            pass
    try:
        places = await osm_client.fetch_poi_by_tags(lat, lng, radius_m, osm_tags)
    except osm_client.OsmError:
        places = []
    return places, "osm_fallback"


async def _infra_points(lat: float, lng: float, radius_m: int):
    if config.GIS2_API_KEY:
        try:
            batches = await asyncio.gather(
                *(gis2_client.search_places(lat, lng, radius_m, q, limit=20) for q in INFRA_QUERIES)
            )
            places = _dedupe_by_id([p for batch in batches for p in batch])
            return places, "2gis"
        except gis2_client.Gis2Error:
            pass
    try:
        places = await osm_client.fetch_poi_by_tags(lat, lng, radius_m, INFRA_OSM_TAGS)
    except osm_client.OsmError:
        places = []
    return places, "osm_fallback"


async def run_analysis(req: schemas.AnalyzeRequest) -> schemas.AnalyzeResponse:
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

    if not config.GIS2_API_KEY:
        warnings.append("Ключ 2ГИС не задан — точки организаций взяты из OSM и могут быть неполными для РФ.")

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
            osm_client.fetch_area_data(req.lat, req.lng, req.radius_m),
            empty_area_data,
            "застройка/офисы/транспорт/дороги из OSM",
            warnings,
        ),
        _competitor_points(req.lat, req.lng, req.radius_m, bt.gis2_queries, bt.osm_tags),
        _infra_points(req.lat, req.lng, req.radius_m),
        rent_estimator.estimate_rent(req.lat, req.lng, req.rent_override_per_m2),
        _safe(
            asyncio.wait_for(
                cadastre_client.fetch_cadastral_objects_in_radius(req.lat, req.lng, req.radius_m),
                timeout=CADASTRE_TIMEOUT_S,
            ),
            None,
            "кадастр НСПД — экспериментальный, может не работать не с российского IP",
            warnings,
        ),
    )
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

    if competitors_source == "osm_fallback" and config.GIS2_API_KEY:
        warnings.append(
            "Ключ 2ГИС подключён, но не вернул данные для этого места — вероятно, ключ "
            "выдан не на российский регион (бывает с пробными ключами). Конкуренты и "
            "инфраструктура получены из OSM — это не ошибка с твоей стороны, просто "
            "менее полный источник для РФ."
        )

    top_competitors = sorted(
        (c for c in competitor_places if c.get("review_count")),
        key=lambda c: c["review_count"],
        reverse=True,
    )[:5]

    llm_summary = ""
    try:
        llm_summary = await llm_analysis.generate_summary(
            {
                "lat": req.lat,
                "lng": req.lng,
                "radius_m": req.radius_m,
                "business_label": bt.label,
                "data_source_note": "2ГИС" if competitors_source == "2gis" else "OpenStreetMap (без ключа 2ГИС)",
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
    )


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
