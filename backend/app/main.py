from fastapi import FastAPI

from app.api import health, plans, stores, targets

app = FastAPI(title="Chop API", lifespan=stores.store_lifespan)
app.include_router(health.router)
app.include_router(stores.router)
app.include_router(targets.router)
app.include_router(plans.router)
