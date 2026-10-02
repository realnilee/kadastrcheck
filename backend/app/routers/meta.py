from fastapi import APIRouter

from ..business_types import BUSINESS_TYPES

router = APIRouter()


@router.get("/business-types")
async def list_business_types():
    return [{"key": bt.key, "label": bt.label} for bt in BUSINESS_TYPES.values()]
