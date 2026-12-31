from fastapi import FastAPI

from app.api import health, stores

app = FastAPI(title="Chop API", lifespan=stores.store_lifespan)
app.include_router(health.router)
app.include_router(stores.router)
