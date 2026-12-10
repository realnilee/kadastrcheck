"""Модели запросов и ответов. Поля в camelCase, как в API_CONTRACT.md и frontend-v2/lib/types.ts.
Всё, что добавлено сверх контракта v0.1, необязательное: фронтенд, который о новых полях не
знает, продолжает работать."""

from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

PropertyType = Literal["private", "commercial", "investment"]
ObjectStatus = Literal["published", "review", "draft"]
LeadRole = Literal["Покупатель", "Инвестор", "Агент"]
LeadStatus = Literal["new", "work", "closed"]
LeadSource = Literal["page", "telegram", "social", "link"]
AiStatus = Literal["none", "pending", "ready", "failed"]
FieldValue = str | bool | int | float


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


# --- пользователь и вход ---


class CurrentUser(ApiModel):
    name: str
    first_name: str
    initials: str
    role: str
    plan: str
    email: str | None = None


class LoginRequest(ApiModel):
    email: str
    password: str


class RegisterRequest(ApiModel):
    # display_name — так поле называется во frontend-v2/lib/api-client.ts (по образцу старого backend/)
    name: str = Field(min_length=2, max_length=60, validation_alias=AliasChoices("name", "displayName", "display_name"))
    email: str
    password: str = Field(min_length=8, max_length=128)
    role: Literal["собственник", "агент"] = "собственник"


# --- объекты ---


class PropertyObject(ApiModel):
    id: str
    title: str
    short_title: str
    place: str
    price_label: str
    type: PropertyType
    readiness: int
    status: ObjectStatus
    leads: int | None
    # сверх v0.1
    lat: float | None = None
    lng: float | None = None
    created_at: str | None = None
    updated_at: str | None = None
    # нужны мастеру для правки и фронтенду для страницы объекта
    values: dict[str, FieldValue] = Field(default_factory=dict)
    photos: list[str] = Field(default_factory=list)  # абсолютные ссылки на миниатюры


class ObjectInput(ApiModel):
    """Тело POST /api/objects и PATCH /api/objects/{id}: то, что хранит мастер."""

    type: PropertyType
    values: dict[str, FieldValue] = Field(default_factory=dict)
    step: int = Field(default=0, ge=0, le=10)
    # published допускается при правке опубликованного объекта; новый объект публикуется через /publish
    status: ObjectStatus = "draft"
    # None — фото не меняются. Иначе полный список по порядку: ссылки на уже загруженные
    # (из PropertyObject.photos) и новые миниатюры как data:image/jpeg;base64,...
    photos: list[str] | None = Field(default=None, max_length=12)


class ObjectForm(ApiModel):
    """Ответ GET /api/objects/{id}/form: данные для продолжения черновика в мастере."""

    id: str
    type: PropertyType
    values: dict[str, FieldValue]
    step: int
    status: ObjectStatus


# --- дашборд ---


class LeadSourceShare(ApiModel):
    label: str
    share: int
    color: str


class LeadsByDay(ApiModel):
    labels: list[str]
    values: list[int]
    hot_index: int


class Dashboard(ApiModel):
    objects_in_work: int
    objects_delta: str
    leads_week: int
    leads_delta: str
    avg_readiness: int
    gaps_count: int
    views: int
    views_delta: str
    leads_by_day: LeadsByDay
    sources: list[LeadSourceShare]
    sources_total: int
    new_leads: int


# --- отчёт ---


class ReportPoint(ApiModel):
    title: str
    text: str
    source: str | None = None


class ReportPitfall(ReportPoint):
    severity: Literal["bad", "warn"]
    badge: str
    how: str | None = None
    legal_checked: bool | None = None


class ReportImprovement(ApiModel):
    points: int
    title: str
    text: str


class ReportText(ApiModel):
    key: str
    label: str
    body: str


class ReportScoreItem(ApiModel):
    label: str
    got: int
    max: int


class ReportLocation(ApiModel):
    walkability: str
    float_title: str
    float_sub: str
    pills: list[str]


class Report(ApiModel):
    object_id: str
    summary: str
    advantages: list[ReportPoint]
    pitfalls: list[ReportPitfall]
    improvements: list[ReportImprovement]
    texts: list[ReportText]
    score_breakdown: list[ReportScoreItem]
    location: ReportLocation
    # сверх v0.1
    readiness: int | None = None
    ai_status: AiStatus | None = None
    location_status: str | None = None
    disclaimer: str | None = None
    generated_at: str | None = None


# --- публичная страница, заявки, чат ---


class Chip(ApiModel):
    label: str
    tone: Literal["info", "ok", "acc", "warn"]


class Fact(ApiModel):
    value: str
    label: str


class MapPin(ApiModel):
    label: str
    left: float
    top: float
    good: bool


class ChatQuick(ApiModel):
    question: str
    answer: str


class ChatConfig(ApiModel):
    greeting: str
    quick: list[ChatQuick]


class PublicListing(ApiModel):
    object_id: str
    chips: list[Chip]
    headline: str
    address: str
    facts: list[Fact]
    about: str
    advantages: list[str]
    must_know: list[str]
    price: int
    price_label: str
    price_per_unit: str
    pins: list[MapPin]
    chat: ChatConfig
    # сверх v0.1
    lat: float | None = None
    lng: float | None = None
    disclaimer: str | None = None
    photos: list[str] = Field(default_factory=list)


class LeadInput(ApiModel):
    name: str = Field(max_length=80)
    contact: str = Field(max_length=64)
    role: LeadRole
    consent: bool = False
    source: LeadSource = "page"
    # Ловушка для ботов: настоящая форма это поле не показывает и не заполняет.
    website: str | None = None


class LeadCreated(ApiModel):
    id: str
    status: LeadStatus


class LeadRow(ApiModel):
    id: str
    name: str
    contact: str
    role: LeadRole
    object_id: str
    when_label: str
    status: LeadStatus
    # сверх v0.1 (вопрос 6 и 7 из контракта): время в ISO и источник заявки
    created_at: str
    source: LeadSource


class LeadStatusUpdate(ApiModel):
    status: LeadStatus


class ChatQuestion(ApiModel):
    text: str
    count: int


class ChatRequest(ApiModel):
    message: str = Field(min_length=1, max_length=500)


class ChatResponse(ApiModel):
    answer: str
    # quick — готовый ответ по данным объекта, llm — ответ модели, fallback — «уточню у собственника»
    answered_by: Literal["quick", "llm", "fallback"]


class AssistantConfig(ApiModel):
    """ИИ-менеджер в кабинете: приветствие и готовые вопросы (ответы на них — из отчётов, без LLM)."""
    greeting: str
    quick: list[str]


# --- telegram ---


class TelegramStatus(ApiModel):
    bot_configured: bool
    connected: bool
    bot_username: str | None = None
    tg_username: str | None = None
    linked_at: str | None = None


class TelegramLink(ApiModel):
    url: str
    expires_in_sec: int


# --- мастер ---


class FieldDefOut(ApiModel):
    key: str
    label: str
    kind: Literal["text", "textarea", "select", "checkbox", "hidden"]
    step: Literal["basic", "legal", "docs"]
    types: list[PropertyType] | None = None
    options: list[str] | None = None
    required: bool = False
    weight: int
    group: str


# --- адреса, кадастр, предварительный балл ---


class AddressSuggestion(ApiModel):
    value: str
    lat: float | None = None
    lng: float | None = None
    exact: bool = False  # найден дом, а не улица или город
    cadastral: str | None = None
    source: str


class CadastreData(ApiModel):
    cadastral: str | None = None
    address: str | None = None
    area_m2: float | None = None
    purpose: str | None = None
    object_type: str | None = None
    category: str | None = None
    land_category: str | None = None
    cadastral_cost: float | None = None
    floors: str | None = None
    year_built: str | None = None
    status: str | None = None
    lat: float | None = None
    lng: float | None = None


class CadastreLookup(ApiModel):
    found: bool
    source: str | None = None
    data: CadastreData | None = None
    message: str | None = None


class PreviewInput(ApiModel):
    type: PropertyType
    values: dict[str, FieldValue] = Field(default_factory=dict)
    photos_count: int = Field(default=0, ge=0, le=50)


class PreviewOut(ApiModel):
    """Балл по тем же правилам, что в отчёте, — для боковой панели мастера."""

    readiness: int
    breakdown: list[ReportScoreItem]
    tips: list[ReportImprovement]
    pitfalls: int
    blocking: int
