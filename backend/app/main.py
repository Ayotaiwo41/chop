from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, health, ingredients, plans, stores, targets
from app.config import Settings
from app.lifespan import lifespan

app = FastAPI(title="Chop API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[Settings().allowed_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
for module in (health, ingredients, stores, targets, ai, plans):
    app.include_router(module.router)
