import time
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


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
    source: Literal["2gis", "yandex", "overture", "osm", "nspd"]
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

    # Расстояние до ближайшей транспортной точки (остановка/станция) в радиусе.
    # None, если в радиусе не нашлось ни одной — используется профилями скоринга
    # как ограничение "допустимый радиус до метро/остановки".
    nearest_transit_distance_m: Optional[float] = None


class DataQuality(BaseModel):
    competitors_source: Literal["2gis", "yandex", "overture", "osm_fallback"]
    infra_source: Literal["2gis", "yandex", "overture", "osm_fallback"]
    cadastre_available: bool = False
    warnings: list[str] = []


# --- происхождение данных (Data Provenance) ---
#
# Единая модель для "откуда это число и насколько ему можно доверять", вместо того
# чтобы разные модули сами придумывали, как это показать. Применяется к смысловым
# категориям показателей (население, конкуренты, аренда, кадастр), а не к каждому
# отдельному числовому полю — иначе пришлось бы менять форму ответа API везде, где
# эти числа используются, ради информации, которая на практике одинакова для всех
# чисел внутри одной категории (они приходят из одного и того же запроса).
class DataSourceInfo(BaseModel):
    source: str
    method: Literal["api", "calculated", "cached", "user_input", "unavailable"]
    # Оценка/эвристика (население по площади застройки, аренда по удалённости от
    # центра) vs фактическое значение из источника (конкретный объект 2ГИС, запись ЕГРН).
    is_estimated: bool
    status: Literal["ok", "partial", "stale", "unavailable", "insufficient_data"]
    fetched_at: float = Field(default_factory=lambda: time.time())
    error: Optional[str] = None


class DataProvenance(BaseModel):
    population: DataSourceInfo
    competitors: DataSourceInfo
    infra: DataSourceInfo
    rent: DataSourceInfo
    cadastre: DataSourceInfo


# --- финансовая модель запуска ---


class CostScenario(BaseModel):
    label: Literal["low", "base", "high"]
    monthly_rent: float
    security_deposit: float
    renovation_cost: float
    equipment_cost: float
    misc_cost: float
    contingency: float
    one_time_total: float
    monthly_fixed_total: float


class CostBreakdown(BaseModel):
    scenarios: list[CostScenario]
    # Что из вводных — ввёл сам пользователь, а что — допущение системы (видно прямо
    # в тексте, какое значение откуда, без отдельного парсинга на фронте).
    assumptions: list[str]


class AnalyzeResponse(BaseModel):
    metrics: Metrics
    points: list[MapPoint]
    llm_summary: str
    data_quality: DataQuality
    cached: bool = False
    # Опциональные, добавлены позже контракта — старые закэшированные ответы (без этих
    # полей) остаются валидными, Pydantic просто подставит None.
    data_provenance: Optional[DataProvenance] = None
    cost_breakdown: Optional[CostBreakdown] = None


class ScoringProfileWeights(BaseModel):
    footfall: float = Field(default=25, ge=0)
    competition: float = Field(default=25, ge=0)
    accessibility: float = Field(default=25, ge=0)
    affordability: float = Field(default=25, ge=0)


class ScoringProfileConstraints(BaseModel):
    # Все ограничения необязательны — не заданное ограничение просто не проверяется.
    max_rent_per_m2: Optional[float] = None
    max_competitors_count: Optional[int] = None
    min_population_estimate: Optional[int] = None
    max_estimated_startup_cost: Optional[float] = None
    max_nearest_transit_distance_m: Optional[float] = None


class ScoringProfileIn(BaseModel):
    name: str
    weights: ScoringProfileWeights = ScoringProfileWeights()
    constraints: ScoringProfileConstraints = ScoringProfileConstraints()


class ScoringProfile(BaseModel):
    id: int
    name: str
    weights: ScoringProfileWeights
    constraints: ScoringProfileConstraints


class ComparisonPointIn(BaseModel):
    lat: float
    lng: float
    label: str


class ComparisonCreateRequest(BaseModel):
    business_type: str
    custom_business_label: Optional[str] = None
    radius_m: int = Field(ge=100, le=3000)
    rentable_area_m2: Optional[float] = Field(default=None, gt=0)
    has_renovation: bool = False
    rent_override_per_m2: Optional[float] = None
    profile_id: Optional[int] = None
    # Поднято с 20 до 40, чтобы автоподбор по району (frontend) мог "скринить" больше
    # кандидатов, чем показывает в итоге лучших точек — см. AreaPointGenerator.tsx.
    points: list[ComparisonPointIn] = Field(min_length=1, max_length=40)
    # Если задано — двухэтапный отбор (см. jobs.py): сначала быстрый анализ всех точек
    # (без кадастра НСПД и без LLM-резюме — они не нужны для скоринга), затем полный
    # подробный анализ только у стольких лучших по баллу. None — обычный режим, как в
    # "Сравнении": все точки сразу получают полный анализ.
    screening_top_n: Optional[int] = Field(default=None, ge=1)


class ScoreEvaluation(BaseModel):
    overall_score: float
    # Сколько очков из overall_score внёс каждый критерий — чтобы было видно НЕ ТОЛЬКО
    # итоговое число, но и почему одна точка выше другой (вклад = score_критерия * его
    # вес / сумма весов). Сумма значений равна overall_score.
    contributions: dict[str, float]
    violations: list[str] = []
    # Ограничения, которые физически невозможно проверить из-за нехватки данных (а не
    # "прошли проверку") — например, нет ни одной транспортной точки в радиусе, чтобы
    # сравнить с лимитом расстояния до транспорта. Не путать с violations.
    data_gaps: list[str] = []


class ComparisonPointStatus(BaseModel):
    id: int
    lat: float
    lng: float
    label: str
    status: Literal["queued", "running", "done", "error"]
    result: Optional[AnalyzeResponse] = None
    error_message: Optional[str] = None
    overall_score: Optional[float] = None
    violations: list[str] = []
    # Разбивка вклада критериев и пропуски данных — заполняется только когда задан
    # профиль скоринга (как и overall_score/violations). Добавлено позже контракта,
    # опционально, старые клиенты могут его просто игнорировать.
    score_contributions: Optional[dict[str, float]] = None
    data_gaps: list[str] = []
    # true, если эта точка прошла в фазу 2 двухэтапного отбора (подробный анализ с
    # кадастром/AI-резюме), а не осталась только с быстрым результатом фазы 1.
    is_finalist: bool = False


class ComparisonStatus(BaseModel):
    id: int
    # "detailing" — промежуточный этап двухфазного отбора: быстрый анализ всех точек уже
    # завершён, сейчас дорабатываются подробно только финалисты (см. screening_top_n).
    # "error"/"cancelled" — джоба упала с необработанным исключением или отменена
    # пользователем (см. jobs.py, POST /comparisons/{id}/cancel) — раньше такое просто
    # зависало в "running" навсегда без какого-либо способа это заметить или починить.
    status: Literal["queued", "running", "detailing", "done", "error", "cancelled"]
    profile_id: Optional[int] = None
    radius_m: int
    screening_top_n: Optional[int] = None
    points: list[ComparisonPointStatus]
    # Сводная рекомендация по всем точкам сразу — заполняется один раз, когда все точки
    # готовы (см. jobs.py). None, пока сравнение не завершено.
    summary: Optional[str] = None
    error_message: Optional[str] = None


class LatLngIn(BaseModel):
    lat: float
    lng: float


class AreaBoundaryIn(BaseModel):
    """Зона поиска для подбора кандидатов по реальным зданиям (см. services/candidate_points.py)
    — та же форма, что фронтенд уже использует для AreaBoundary (lib/types.ts), просто как
    входная модель запроса."""

    type: Literal["polygon", "circle"]
    rings: Optional[list[list[LatLngIn]]] = None
    center: Optional[LatLngIn] = None
    radius_m: Optional[float] = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _check_shape(self):
        if self.type == "polygon" and not self.rings:
            raise ValueError("Для type='polygon' нужно указать rings")
        if self.type == "circle" and (self.center is None or self.radius_m is None):
            raise ValueError("Для type='circle' нужно указать center и radius_m")
        return self


class CandidatePointsRequest(BaseModel):
    area: AreaBoundaryIn
    max_points: int = Field(ge=1, le=200)


class CandidatePointOut(BaseModel):
    lat: float
    lng: float


class CandidatePointsResponse(BaseModel):
    points: list[CandidatePointOut]
    # "osm_buildings" — реальные точки, снятые с контуров зданий OpenStreetMap.
    # "area_too_large"/"no_buildings_found" — честно не нашли на чём снять точки
    # (см. note), фронтенд в этом случае сам достраивает равномерную сетку
    # (lib/geo.ts generateGridPoints), а не получает подменённые данные молча.
    source: Literal["osm_buildings", "area_too_large", "no_buildings_found"]
    building_count: int
    note: Optional[str] = None


class ComparisonSummary(BaseModel):
    id: int
    status: Literal["queued", "running", "detailing", "done", "error", "cancelled"]
    business_type: str
    custom_business_label: Optional[str] = None
    created_at: float
    point_count: int
