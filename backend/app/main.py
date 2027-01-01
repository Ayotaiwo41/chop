from fastapi import FastAPI

from app.api import ai, health, plans, stores, targets
from app.lifespan import lifespan

app = FastAPI(title="Chop API", lifespan=lifespan)
for module in (health, stores, targets, ai, plans):
    app.include_router(module.router)
