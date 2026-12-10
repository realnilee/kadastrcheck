"""ИИ-менеджер в кабинете (экран «Мои объекты»): вопросы собственника по всем его объектам."""

from fastapi import APIRouter, Depends

from .. import auth, db, schemas
from ..errors import ApiError
from ..services import assistant as assistant_svc
from ..services import ratelimit

router = APIRouter()


@router.get("/assistant", response_model=schemas.AssistantConfig)
async def assistant_config(user: dict = Depends(auth.get_current_user)):
    return schemas.AssistantConfig(greeting=assistant_svc.GREETING, quick=assistant_svc.QUICK)


@router.post("/assistant", response_model=schemas.ChatResponse)
async def assistant_ask(req: schemas.ChatRequest, user: dict = Depends(auth.get_current_user)):
    if not ratelimit.allow(f"assistant:{user['id']}", 30, 10 * 60):
        raise ApiError(429, "too_many_requests", "Слишком много вопросов подряд. Попробуйте через несколько минут.")
    answer, answered_by = await assistant_svc.answer(db.list_objects(user["id"]), db.list_leads(user["id"]), req.message)
    return schemas.ChatResponse(answer=answer, answered_by=answered_by)
