from typing import Literal, Optional

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    lat: float
    lng: float
    radius_m: int = Field(ge=100, le=3000)
    business_type: str
    custom_business_label: Optional[str] = None
    rent_override_per_m2: Optional[float] = None
    rentable_area_m2: Optional[float] = Field(default=None, gt=0)
    has_renovation: bool = False


class MapPoint(BaseModel):
    lat: float
    lng: float
    name: str
    category: Literal["competitor", "infra", "transport", "office", "cadastre"]
    source: Literal["2gis", "osm", "nspd"]
    distance_m: Optional[float] = None
    # Рейтинг 2ГИС (0-5) и число отзывов — только для source="2gis". Это НЕ финансовые
    # показатели (выручка/прибыль заведений недоступны ни в одном открытом API).
    rating: Optional[float] = None
    review_count: Optional[int] = None


class Metrics(BaseModel):
    population_estimate: int
    residential_buildings_count: int
    office_buildings_count: int
    office_audience_estimate: int
    competitors_count: int
    competitors_density_per_km2: float
    infra_points_count: int
    transit_stops_count: int
    road_length_m: float
    rent_per_m2_month: float
    rent_source: Literal["reference_table", "user_override", "distance_estimate", "citywide_default"]
    typical_area_m2: float
    area_source: Literal["user_provided", "business_type_default"]
    has_renovation: bool
    estimated_monthly_rent: float
    estimated_startup_cost: float

    footfall_score: int
    competition_score: int
    accessibility_score: int
    affordability_score: int

    # Реальные данные ЕГРН с nspd.gov.ru (экспериментально, см. cadastre_client.py).
    # None, если запрос к НСПД не делался/не удался — отличать от 0 найденных объектов.
    cadastral_objects_count: Optional[int] = None
    cadastral_total_declared_area_m2: Optional[float] = None


class DataQuality(BaseModel):
    competitors_source: Literal["2gis", "osm_fallback"]
    infra_source: Literal["2gis", "osm_fallback"]
    cadastre_available: bool = False
    warnings: list[str] = []


class AnalyzeResponse(BaseModel):
    metrics: Metrics
    points: list[MapPoint]
    llm_summary: str
    data_quality: DataQuality
    cached: bool = False
