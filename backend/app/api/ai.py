from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.ai.client import GeminiClient
from app.ai.gap_recipes import GapRecipes
from app.ai.preferences import read_preferences
from app.api.library import library
from app.api.limits import per_caller
from app.models.preferences import Preferences, PreferencesRequest

router = APIRouter()


def gemini(request: Request) -> GeminiClient | None:
    return getattr(request.app.state, "gemini", None)


def gap_recipes(request: Request) -> GapRecipes | None:
    return getattr(request.app.state, "gap_recipes", None)


@router.post("/preferences/parse", dependencies=[Depends(per_caller("note", 10))])
async def parse_preferences(
    request: PreferencesRequest, client: Annotated[GeminiClient | None, Depends(gemini)]
) -> Preferences:
    return await read_preferences(
        request.text, library(), client if request.adult_confirmed else None
    )
