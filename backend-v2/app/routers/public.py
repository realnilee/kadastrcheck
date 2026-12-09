"""Эндпоинты без входа: публичная страница объекта, заявка покупателя и чат."""

import asyncio
import re

from fastapi import APIRouter, Request, Response

from .. import db, schemas
from ..errors import ApiError
from ..services import chat as chat_svc
from ..services import facts as facts_svc
from ..services import listing as listing_svc
from ..services import photos as photos_svc
from ..services import ratelimit, telegram

router = APIRouter()

_LETTER = "A-Za-zА-Яа-яЁё"
_NAME_CHARS = re.compile(rf"^[{_LETTER}\s.'’\-«»\"0-9]+$")
_TELEGRAM = re.compile(r"^@[A-Za-z][A-Za-z0-9_]{4,31}$")


def _client(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _published(obj_id: str) -> dict:
    obj = db.get_object_any_owner(obj_id)
    if not obj or obj["status"] not in listing_svc.PUBLIC_STATUSES:
        raise ApiError(404, "not_found", "Объявление не найдено или снято с публикации")
    return obj


def normalize_contact(raw: str) -> str | None:
    """Телефон РФ → «+7 (900) 000-00-00», ник Telegram → «@username»; иначе None.
    Те же правила, что rules.contact во frontend-v2/lib/validators.ts."""
    s = raw.strip()
    if s.startswith("@") or (s[:1].isalpha() and s[:1].isascii()):
        handle = "@" + s.lstrip("@")
        return handle if _TELEGRAM.match(handle) else None
    digits = re.sub(r"\D", "", s)
    if len(digits) == 11 and digits[0] in "78":
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    if len(digits) != 11 or digits[0] != "7":
        return None
    p = digits[1:]
    return f"+7 ({p[:3]}) {p[3:6]}-{p[6:8]}-{p[8:]}"


def validate_name(raw: str) -> str | None:
    name = " ".join(raw.split())
    letters = re.findall(f"[{_LETTER}]", name)
    if len(letters) < 2 or not _NAME_CHARS.match(name):
        return None
    return name


@router.get("/public/objects/{obj_id}", response_model=schemas.PublicListing)
async def get_listing(obj_id: str):
    listing = listing_svc.build(_published(obj_id))
    listing.photos = photos_svc.urls(obj_id)
    return listing


@router.get("/photos/{photo_id}")
async def get_photo(photo_id: str):
    photo = db.get_photo(photo_id)
    if not photo:
        raise ApiError(404, "not_found", "Фото не найдено")
    return Response(content=photo["data"], media_type=photo["mime"], headers={"Cache-Control": "public, max-age=86400"})


@router.post("/public/objects/{obj_id}/view", status_code=204)
async def track_view(obj_id: str, request: Request):
    """Счётчик просмотров для дашборда. Вызывается фронтендом один раз при открытии страницы
    (не из серверного рендера: тот может запрашивать данные несколько раз)."""
    _published(obj_id)
    # Один посетитель считается не чаще раза в 30 минут на объект.
    if ratelimit.allow(f"view:{_client(request)}:{obj_id}", 1, 30 * 60):
        db.add_view(obj_id)
    return Response(status_code=204)


@router.post("/public/objects/{obj_id}/leads", response_model=schemas.LeadCreated, status_code=201)
async def create_lead(obj_id: str, req: schemas.LeadInput, request: Request):
    obj = _published(obj_id)
    if not req.consent:
        # 152-ФЗ: без согласия на обработку персональных данных заявку не принимаем.
        raise ApiError(400, "consent_required", "Нужно согласие на обработку персональных данных")
    if req.website:
        # Заполнено скрытое поле — это бот. Отвечаем как обычно, но ничего не сохраняем.
        return schemas.LeadCreated(id="l-ignored", status="new")
    if not ratelimit.allow(f"lead:{_client(request)}", 5, 10 * 60):
        raise ApiError(429, "too_many_requests", "Слишком много заявок подряд, попробуйте через несколько минут")

    errors = {}
    name = validate_name(req.name)
    contact = normalize_contact(req.contact)
    if not name:
        errors["name"] = "Укажите имя буквами"
    if not contact:
        errors["contact"] = "Телефон +7 (900) 000-00-00 или ник Telegram @username"
    if errors:
        raise ApiError(422, "validation", "Проверьте поля заявки", errors)

    lead = db.create_lead(obj_id, name=name, contact=contact, role=req.role, source=req.source)
    _, short_title = facts_svc.titles(obj["type"], obj["values"])
    asyncio.create_task(telegram.notify_lead(obj_id, short_title, lead))
    return schemas.LeadCreated(id=lead["id"], status=lead["status"])


@router.post("/public/objects/{obj_id}/chat", response_model=schemas.ChatResponse)
async def chat(obj_id: str, req: schemas.ChatRequest, request: Request):
    obj = _published(obj_id)
    if not ratelimit.allow(f"chat:{_client(request)}:{obj_id}", 20, 10 * 60):
        raise ApiError(429, "too_many_requests", "Слишком много вопросов подряд. Оставьте контакт — собственник ответит лично.")
    answer, answered_by = await chat_svc.answer(obj, req.message)
    question = chat_svc.strip_personal_data(req.message.strip())
    db.add_chat_message(obj_id, question[:300], chat_svc.normalize(question)[:300], answered_by)
    return schemas.ChatResponse(answer=answer, answered_by=answered_by)
