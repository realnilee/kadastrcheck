import time

from fastapi import APIRouter, Depends, Query

from .. import auth, db, schemas
from ..errors import ApiError
from ..services import dashboard as dashboard_svc
from ..services import formatting as fmt

router = APIRouter()


def to_lead_row(lead: dict, now: float) -> schemas.LeadRow:
    return schemas.LeadRow(
        id=lead["id"],
        name=lead["name"],
        contact=lead["contact"],
        role=lead["role"],
        object_id=lead["object_id"],
        when_label=fmt.when_label(lead["created_at"], now),
        status=lead["status"],
        created_at=fmt.iso(lead["created_at"]),
        source=lead["source"],
    )


@router.get("/leads", response_model=list[schemas.LeadRow])
async def list_leads(user: dict = Depends(auth.get_current_user)):
    now = time.time()
    return [to_lead_row(l, now) for l in db.list_leads(user["id"])]


@router.patch("/leads/{lead_id}", response_model=schemas.LeadRow)
async def update_lead(lead_id: str, req: schemas.LeadStatusUpdate, user: dict = Depends(auth.get_current_user)):
    lead = db.update_lead_status(lead_id, user["id"], req.status)
    if not lead:
        raise ApiError(404, "not_found", "Заявка не найдена")
    return to_lead_row(lead, time.time())


@router.get("/leads/questions", response_model=list[schemas.ChatQuestion])
async def chat_questions(user: dict = Depends(auth.get_current_user)):
    return [schemas.ChatQuestion(text=r["text"], count=r["n"]) for r in db.top_chat_questions(user["id"])]


@router.get("/dashboard", response_model=schemas.Dashboard)
async def dashboard(
    period: str = Query("7d", pattern="^(7d|30d|3m)$"), user: dict = Depends(auth.get_current_user)
):
    return dashboard_svc.build(user["id"], period)
