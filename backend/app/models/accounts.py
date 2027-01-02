from datetime import datetime
from uuid import UUID

from app.models.library import StrictModel
from app.models.plans import PlannedRecipe
from app.models.stores import StoreName


class SavedPlanSummary(StrictModel):
    """No prices, because Kroger's can't be saved. Opening the plan looks them up."""

    id: UUID
    saved_at: datetime
    store: StoreName
    budget_cents: int
    meals: int
    recipes: tuple[str, ...]


class SavedThings(StrictModel):
    plans: tuple[SavedPlanSummary, ...]
    favorites: tuple[PlannedRecipe, ...]
