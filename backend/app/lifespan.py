from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from app.ai.client import DailyCap, GeminiClient
from app.ai.gap_recipes import GapRecipes
from app.api.library import library, nutrition
from app.config import Settings
from app.stores.kroger import KrogerAdapter

KROGER_TIMEOUT_SECONDS = 15
GEMINI_TIMEOUT_SECONDS = 25


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    async with (
        httpx.AsyncClient(timeout=KROGER_TIMEOUT_SECONDS) as kroger_http,
        httpx.AsyncClient(timeout=GEMINI_TIMEOUT_SECONDS) as gemini_http,
    ):
        app.state.kroger = KrogerAdapter(
            kroger_http, settings.kroger_client_id, settings.kroger_client_secret
        )
        if settings.gemini_api_key.get_secret_value():
            app.state.gemini = GeminiClient(
                gemini_http,
                settings.gemini_api_key,
                settings.gemini_model,
                DailyCap(settings.gemini_daily_calls),
            )
            app.state.gap_recipes = GapRecipes(app.state.gemini, library(), nutrition())
        yield
