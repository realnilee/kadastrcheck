"""Помощь при вводе в мастере: подсказки адреса, данные ЕГРН по кадастровому номеру,
предварительный балл. Только для вошедших владельцев (внешние сервисы платные/лимитированные)."""

from fastapi import APIRouter, Depends, Query

from .. import auth, field_config, schemas
from ..errors import ApiError
from ..services import address_suggest, cadastre, ratelimit, readiness

router = APIRouter()


@router.get("/address/suggest", response_model=list[schemas.AddressSuggestion])
async def suggest_address(q: str = Query(min_length=3, max_length=200), user: dict = Depends(auth.get_current_user)):
    # Набор текста даёт запрос на каждую паузу; 60 в минуту — с запасом для человека, но не для скрипта
    if not ratelimit.allow(f"suggest:{user['id']}", 60, 60):
        raise ApiError(429, "too_many_requests", "Слишком много запросов подсказок, подождите минуту")
    try:
        found = await address_suggest.suggest(q.strip())
    except address_suggest.SuggestUnavailable:
        raise ApiError(503, "suggest_unavailable", "Подсказки адреса сейчас недоступны — введите адрес полностью: город, улица, дом")
    return [schemas.AddressSuggestion(**s) for s in found]


@router.get("/cadastre/{number}", response_model=schemas.CadastreLookup)
async def cadastre_lookup(number: str, user: dict = Depends(auth.get_current_user)):
    if not cadastre.CADASTRAL_RE.match(number.strip()):
        raise ApiError(422, "validation", "Формат кадастрового номера: 77:01:0001001:1234", {"cadastral": "Неверный формат"})
    if not ratelimit.allow(f"cadastre:{user['id']}", 20, 60):
        raise ApiError(429, "too_many_requests", "Слишком много запросов в Росреестр, подождите минуту")
    return schemas.CadastreLookup(**await cadastre.lookup(number.strip()))


@router.post("/objects/preview", response_model=schemas.PreviewOut)
async def preview_score(req: schemas.PreviewInput, _user: dict = Depends(auth.get_current_user)):
    values = field_config.normalize_values(req.type, req.values)
    if req.photos_count and not values.get("photos"):
        values["photos"] = str(req.photos_count)
    ev = readiness.evaluate(req.type, values, None, "pending")  # окружение ещё не считалось — нейтрально
    return schemas.PreviewOut(
        readiness=ev.score,
        breakdown=[schemas.ReportScoreItem(label=l, got=g, max=m) for l, g, m in ev.breakdown],
        tips=[schemas.ReportImprovement(points=i.points, title=i.title, text=i.text) for i in ev.improvements[:4]],
        pitfalls=len(ev.pitfalls),
        blocking=sum(1 for p in ev.pitfalls if p.severity == "bad"),
    )
