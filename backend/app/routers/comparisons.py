import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException

from .. import auth, db, jobs, schemas
from ..jobs import run_comparison_job
from ..services import scoring

router = APIRouter()

# Один пользователь — одна активная фоновая джоба. Без этого ничто не мешает запустить
# сколько угодно сравнений подряд, каждое до 40 точек и каждая точка — реальный расход
# на внешние API (2ГИС) и, при LLM_PROVIDER=anthropic, платные LLM-запросы.
MAX_ACTIVE_COMPARISONS_PER_USER = 1


@router.post("/comparisons", response_model=schemas.ComparisonStatus)
async def create_comparison(
    req: schemas.ComparisonCreateRequest, user: dict = Depends(auth.get_current_user)
) -> schemas.ComparisonStatus:
    if req.profile_id is not None and not db.get_scoring_profile(req.profile_id, user["id"]):
        raise HTTPException(status_code=404, detail="Профиль скоринга не найден")

    if db.count_active_comparisons(user["id"]) >= MAX_ACTIVE_COMPARISONS_PER_USER:
        raise HTTPException(
            status_code=409,
            detail="У вас уже есть активное сравнение — дождитесь его завершения или отмените.",
        )

    comparison_id = db.create_comparison(
        user_id=user["id"],
        profile_id=req.profile_id,
        business_type=req.business_type,
        custom_business_label=req.custom_business_label,
        radius_m=req.radius_m,
        rentable_area_m2=req.rentable_area_m2,
        has_renovation=req.has_renovation,
        rent_override_per_m2=req.rent_override_per_m2,
        points=[p.model_dump() for p in req.points],
        screening_top_n=req.screening_top_n,
    )
    # Без очереди задач — для 5-10 точек реального сценария сравнения фоновой таск
    # внутри процесса достаточен, см. jobs.py. Регистрируем таск, чтобы его можно
    # было отменить (см. cancel_comparison ниже).
    task = asyncio.create_task(run_comparison_job(comparison_id))
    jobs.register_task(comparison_id, task)
    return await get_comparison_status(comparison_id, user)


@router.post("/comparisons/{comparison_id}/cancel", response_model=schemas.ComparisonStatus)
async def cancel_comparison(
    comparison_id: int, user: dict = Depends(auth.get_current_user)
) -> schemas.ComparisonStatus:
    comparison = db.get_comparison(comparison_id, user["id"])
    if not comparison:
        raise HTTPException(status_code=404, detail="Сравнение не найдено")
    jobs.cancel_task(comparison_id)
    return await get_comparison_status(comparison_id, user)


@router.get("/comparisons/{comparison_id}", response_model=schemas.ComparisonStatus)
async def get_comparison_status(
    comparison_id: int, user: dict = Depends(auth.get_current_user)
) -> schemas.ComparisonStatus:
    comparison = db.get_comparison(comparison_id, user["id"])
    if not comparison:
        raise HTTPException(status_code=404, detail="Сравнение не найдено")

    profile = db.get_scoring_profile(comparison["profile_id"], user["id"]) if comparison["profile_id"] else None

    points_out: list[schemas.ComparisonPointStatus] = []
    for p in db.get_comparison_points(comparison_id):
        result = None
        overall_score = None
        violations: list[str] = []
        score_contributions = None
        data_gaps: list[str] = []
        if p["result_json"]:
            result = schemas.AnalyzeResponse(**json.loads(p["result_json"]))
            if profile:
                evaluation = scoring.evaluate_against_profile(result.metrics, profile)
                overall_score = evaluation.overall_score
                violations = evaluation.violations
                score_contributions = evaluation.contributions
                data_gaps = evaluation.data_gaps
        points_out.append(
            schemas.ComparisonPointStatus(
                id=p["id"],
                lat=p["lat"],
                lng=p["lng"],
                label=p["label"],
                status=p["status"],
                result=result,
                error_message=p["error_message"],
                overall_score=overall_score,
                violations=violations,
                score_contributions=score_contributions,
                data_gaps=data_gaps,
                is_finalist=bool(p["is_finalist"]),
            )
        )

    return schemas.ComparisonStatus(
        id=comparison["id"],
        status=comparison["status"],
        profile_id=comparison["profile_id"],
        radius_m=comparison["radius_m"],
        screening_top_n=comparison["screening_top_n"],
        points=points_out,
        summary=comparison["summary"],
        error_message=comparison["error_message"],
    )


@router.get("/comparisons", response_model=list[schemas.ComparisonSummary])
async def list_comparisons(user: dict = Depends(auth.get_current_user)) -> list[schemas.ComparisonSummary]:
    out = []
    for c in db.list_comparisons(user["id"]):
        points = db.get_comparison_points(c["id"])
        out.append(
            schemas.ComparisonSummary(
                id=c["id"],
                status=c["status"],
                business_type=c["business_type"],
                custom_business_label=c["custom_business_label"],
                created_at=c["created_at"],
                point_count=len(points),
            )
        )
    return out
