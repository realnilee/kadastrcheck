from fastapi import APIRouter, Depends, HTTPException

from .. import auth, db, schemas

router = APIRouter()


def _to_schema(row: dict) -> schemas.ScoringProfile:
    return schemas.ScoringProfile(
        id=row["id"],
        name=row["name"],
        weights=schemas.ScoringProfileWeights(
            footfall=row["weight_footfall"],
            competition=row["weight_competition"],
            accessibility=row["weight_accessibility"],
            affordability=row["weight_affordability"],
        ),
        constraints=schemas.ScoringProfileConstraints(
            max_rent_per_m2=row["max_rent_per_m2"],
            max_competitors_count=row["max_competitors_count"],
            min_population_estimate=row["min_population_estimate"],
            max_estimated_startup_cost=row["max_estimated_startup_cost"],
            max_nearest_transit_distance_m=row["max_nearest_transit_distance_m"],
        ),
    )


@router.get("/scoring-profiles", response_model=list[schemas.ScoringProfile])
async def list_profiles(user: dict = Depends(auth.get_current_user)):
    return [_to_schema(r) for r in db.list_scoring_profiles(user["id"])]


@router.post("/scoring-profiles", response_model=schemas.ScoringProfile)
async def create_profile(req: schemas.ScoringProfileIn, user: dict = Depends(auth.get_current_user)):
    profile_id = db.create_scoring_profile(
        user["id"], req.name, req.weights.model_dump(), req.constraints.model_dump()
    )
    return _to_schema(db.get_scoring_profile(profile_id, user["id"]))


@router.put("/scoring-profiles/{profile_id}", response_model=schemas.ScoringProfile)
async def update_profile(
    profile_id: int, req: schemas.ScoringProfileIn, user: dict = Depends(auth.get_current_user)
):
    updated = db.update_scoring_profile(
        profile_id, user["id"], req.name, req.weights.model_dump(), req.constraints.model_dump()
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Профиль не найден")
    return _to_schema(db.get_scoring_profile(profile_id, user["id"]))


@router.delete("/scoring-profiles/{profile_id}")
async def delete_profile(profile_id: int, user: dict = Depends(auth.get_current_user)):
    deleted = db.delete_scoring_profile(profile_id, user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Профиль не найден")
    return {"status": "ok"}
