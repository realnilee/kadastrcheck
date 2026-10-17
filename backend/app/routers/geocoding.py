from fastapi import APIRouter, Depends, HTTPException

from .. import auth
from ..services import nominatim_client

router = APIRouter()


@router.get("/geocode/search")
async def geocode_search(q: str, _user: dict = Depends(auth.get_current_user)) -> list[dict]:
    if not q.strip():
        raise HTTPException(status_code=400, detail="Пустой запрос")
    try:
        return await nominatim_client.search(q.strip(), limit=5)
    except nominatim_client.NominatimError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/geocode/area")
async def geocode_area(q: str, _user: dict = Depends(auth.get_current_user)) -> dict:
    if not q.strip():
        raise HTTPException(status_code=400, detail="Пустой запрос")
    try:
        results = await nominatim_client.search_with_geojson(q.strip())
    except nominatim_client.NominatimError as e:
        raise HTTPException(status_code=502, detail=str(e))
    if not results:
        raise HTTPException(status_code=404, detail="Ничего не найдено по этому запросу")
    return results[0]


@router.get("/geocode/reverse")
async def geocode_reverse(lat: float, lng: float, _user: dict = Depends(auth.get_current_user)) -> dict:
    try:
        return await nominatim_client.reverse(lat, lng)
    except nominatim_client.NominatimError as e:
        raise HTTPException(status_code=502, detail=str(e))
