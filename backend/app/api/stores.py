from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.limits import per_caller
from app.models.stores import StoreLocation
from app.stores.base import StoreAdapter, StoreUnavailableError

router = APIRouter()


def kroger_adapter(request: Request) -> StoreAdapter:
    return request.app.state.kroger


@router.get("/stores", dependencies=[Depends(per_caller("stores", 20))])
async def stores(
    zip_code: Annotated[str, Query(alias="zip", pattern=r"^\d{5}$")],
    kroger: Annotated[StoreAdapter, Depends(kroger_adapter)],
) -> list[StoreLocation]:
    try:
        return await kroger.find_locations(zip_code)
    except StoreUnavailableError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
