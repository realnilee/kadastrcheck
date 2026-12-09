from fastapi import APIRouter, Depends, Response

from .. import auth, db, field_config, jobs, schemas
from ..errors import ApiError
from ..services import facts as facts_svc
from ..services import formatting as fmt
from ..services import photos as photos_svc
from ..services import report as report_svc

router = APIRouter()


def to_property_object(obj: dict, leads_count: int) -> schemas.PropertyObject:
    title, short_title = facts_svc.titles(obj["type"], obj["values"])
    geocoded = (obj.get("location") or {}).get("geocoded")
    return schemas.PropertyObject(
        id=obj["id"],
        title=title,
        short_title=short_title,
        place="Черновик" if obj["status"] == "draft" and not obj["values"].get("address")
        else facts_svc.place(obj["values"], geocoded),
        price_label=facts_svc.price_label(obj["values"], obj["status"]),
        type=obj["type"],
        readiness=report_svc.readiness_score(obj),
        status=obj["status"],
        leads=None if obj["status"] == "draft" else leads_count,
        lat=obj.get("lat"),
        lng=obj.get("lng"),
        created_at=fmt.iso(obj["created_at"]),
        updated_at=fmt.iso(obj["updated_at"]),
        values=obj["values"],
        photos=photos_svc.urls(obj["id"]),
    )


def _owned(obj_id: str, user: dict) -> dict:
    obj = db.get_object(obj_id, user["id"])
    if not obj:
        # 404, а не 403: чужой объект не должен отличаться от несуществующего.
        raise ApiError(404, "not_found", "Объект не найден")
    return obj


def _validated(req: schemas.ObjectInput, status: str) -> dict:
    values = field_config.normalize_values(req.type, req.values)
    errors = field_config.validate_values(req.type, values, full=status != "draft")
    if errors:
        raise ApiError(422, "validation", "Исправьте поля, отмеченные красным", errors)
    return values


def _single(obj_id: str, user: dict) -> schemas.PropertyObject:
    obj = _owned(obj_id, user)
    return to_property_object(obj, db.lead_counts_by_object(user["id"]).get(obj_id, 0))


@router.get("/objects", response_model=list[schemas.PropertyObject])
async def list_objects(user: dict = Depends(auth.get_current_user)):
    counts = db.lead_counts_by_object(user["id"])
    return [to_property_object(o, counts.get(o["id"], 0)) for o in db.list_objects(user["id"])]


@router.post("/objects", response_model=schemas.PropertyObject, status_code=201)
async def create_object(req: schemas.ObjectInput, user: dict = Depends(auth.get_current_user)):
    status = "review" if req.status == "published" else req.status  # публикация — только через /publish
    values = _validated(req, status)
    obj_id = db.create_object(user["id"], req.type, status, values, req.step)
    if req.photos is not None:
        try:
            photos_svc.sync(obj_id, req.photos)
        except Exception:
            db.purge_object(obj_id, user["id"])  # не оставляем объект без фото, которые человек отправил
            raise
    if status != "draft":
        jobs.schedule(obj_id)
    return _single(obj_id, user)


@router.get("/objects/{obj_id}", response_model=schemas.PropertyObject)
async def get_object(obj_id: str, user: dict = Depends(auth.get_current_user)):
    return _single(obj_id, user)


@router.get("/objects/{obj_id}/form", response_model=schemas.ObjectForm)
async def get_object_form(obj_id: str, user: dict = Depends(auth.get_current_user)):
    obj = _owned(obj_id, user)
    return schemas.ObjectForm(id=obj["id"], type=obj["type"], values=obj["values"], step=obj["step"], status=obj["status"])


@router.patch("/objects/{obj_id}", response_model=schemas.PropertyObject)
async def update_object(obj_id: str, req: schemas.ObjectInput, user: dict = Depends(auth.get_current_user)):
    current = _owned(obj_id, user)
    # Правка опубликованного объекта не снимает его с публикации — для этого есть /unpublish.
    # Публикация — только через /publish: статус published в теле для неопубликованного = review.
    if current["status"] == "published":
        status = "published"
    else:
        status = "review" if req.status == "published" else req.status
    values = _validated(req, status)
    if req.photos is not None:
        photos_svc.sync(obj_id, req.photos)
    db.update_object(obj_id, user["id"], obj_type=req.type, status=status, values=values, step=req.step)
    if status != "draft":
        jobs.schedule(obj_id)
    return _single(obj_id, user)


@router.post("/objects/{obj_id}/publish", response_model=schemas.PropertyObject)
async def publish_object(obj_id: str, user: dict = Depends(auth.get_current_user)):
    obj = _owned(obj_id, user)
    errors = field_config.validate_values(obj["type"], obj["values"], full=True)
    if errors:
        raise ApiError(422, "validation", "Перед публикацией заполните карточку без ошибок", errors)
    db.set_object_status(obj_id, user["id"], "published")
    jobs.schedule(obj_id)
    return _single(obj_id, user)


@router.post("/objects/{obj_id}/unpublish", response_model=schemas.PropertyObject)
async def unpublish_object(obj_id: str, user: dict = Depends(auth.get_current_user)):
    _owned(obj_id, user)
    db.set_object_status(obj_id, user["id"], "review")
    return _single(obj_id, user)


@router.delete("/objects/{obj_id}", status_code=204)
async def delete_object(obj_id: str, user: dict = Depends(auth.get_current_user)):
    """Мягкое удаление: объект скрыт отовсюду, вернуть можно через /restore (кнопка «Отменить»)."""
    if not db.delete_object(obj_id, user["id"]):
        raise ApiError(404, "not_found", "Объект не найден")
    return Response(status_code=204)


@router.post("/objects/{obj_id}/restore", response_model=schemas.PropertyObject)
async def restore_object(obj_id: str, user: dict = Depends(auth.get_current_user)):
    if not db.restore_object(obj_id, user["id"]):
        raise ApiError(404, "not_found", "Объект не найден или уже восстановлен")
    return _single(obj_id, user)


@router.get("/objects/{obj_id}/report", response_model=schemas.Report)
async def get_report(obj_id: str, user: dict = Depends(auth.get_current_user)):
    return report_svc.build(_owned(obj_id, user))


@router.post("/objects/{obj_id}/report/regenerate", response_model=schemas.Report)
async def regenerate_report(obj_id: str, user: dict = Depends(auth.get_current_user)):
    """Кнопка «Написать другой вариант»: заново просим модель написать тексты."""
    obj = _owned(obj_id, user)
    if obj["status"] == "draft":
        raise ApiError(409, "draft", "Сохраните объект, чтобы получить тексты от ИИ")
    db.execute("UPDATE objects SET ai_input_hash = NULL WHERE id = ?", (obj_id,))
    jobs.schedule(obj_id)
    return report_svc.build(_owned(obj_id, user))
