from fastapi import APIRouter, Depends

from .. import auth, db, schemas
from ..services import analysis_service

router = APIRouter()


@router.post("/analyze", response_model=schemas.AnalyzeResponse)
async def analyze(
    req: schemas.AnalyzeRequest, _user: dict = Depends(auth.get_current_user)
) -> schemas.AnalyzeResponse:
    cache_key = db.make_cache_key(
        req.lat,
        req.lng,
        req.radius_m,
        (req.custom_business_label or "").strip() or req.business_type,
        req.rent_override_per_m2,
        req.rentable_area_m2,
        req.has_renovation,
    )
    cached = db.get_cached(cache_key)
    if cached:
        cached["cached"] = True
        return schemas.AnalyzeResponse(**cached)

    response = await analysis_service.run_analysis(req)
    db.set_cached(cache_key, response.model_dump())
    return response
