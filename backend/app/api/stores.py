from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request

from app.config import Settings
from app.models.stores import StoreLocation
from app.stores.base import StoreAdapter, StoreUnavailableError
from app.stores.kroger import KrogerAdapter

REQUEST_TIMEOUT_SECONDS = 15

router = APIRouter()


@asynccontextmanager
async def store_lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
        app.state.kroger = KrogerAdapter(
            client, settings.kroger_client_id, settings.kroger_client_secret
        )
        yield


def kroger_adapter(request: Request) -> StoreAdapter:
    return request.app.state.kroger


@router.get("/stores")
async def stores(
    zip_code: Annotated[str, Query(alias="zip", pattern=r"^\d{5}$")],
    kroger: Annotated[StoreAdapter, Depends(kroger_adapter)],
) -> list[StoreLocation]:
    try:
        return await kroger.find_locations(zip_code)
    except StoreUnavailableError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
