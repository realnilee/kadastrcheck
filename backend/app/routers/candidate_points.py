from fastapi import APIRouter, Depends

from .. import auth, schemas
from ..services import candidate_points

router = APIRouter()


@router.post("/candidate-points", response_model=schemas.CandidatePointsResponse)
async def get_candidate_points(
    req: schemas.CandidatePointsRequest, _user: dict = Depends(auth.get_current_user)
) -> schemas.CandidatePointsResponse:
    return await candidate_points.find_candidate_points(req.area, req.max_points)
