from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.models.library import Allergen, Diet, Equipment, Macros, Recipe, Skill, StrictModel
from app.models.stores import StoreName
from app.models.targets import MealsPerDay
from app.nutrition.defaults import LOWEST_CALORIE_FLOOR


class Variety(StrEnum):
    MEAL_PREP = "meal_prep"
    BALANCED = "balanced"
    MAX = "max"


class PlanMethod(StrEnum):
    OPTIMIZER = "optimizer"
    GREEDY = "greedy"
    SAVED = "saved"


class DailyTargets(StrictModel):
    kcal: Annotated[int, Field(ge=LOWEST_CALORIE_FLOOR, le=6000)]
    protein_g: Annotated[int, Field(gt=0, le=700)]
    fiber_g: Annotated[int, Field(gt=0, le=150)] | None = None
    sodium_mg: Annotated[int, Field(gt=0, le=10000)] | None = None


class PlanRequest(StrictModel):
    store: StoreName
    location_id: Annotated[str, Field(pattern=r"^[A-Za-z0-9]{1,20}$")] | None = None
    budget_cents: Annotated[int, Field(gt=0, le=100_000)]
    meals: Annotated[int, Field(ge=1, le=42)]
    variety: Variety = Variety.BALANCED
    meals_per_day: MealsPerDay = 3
    targets: DailyTargets | None = None
    liked: frozenset[str] = frozenset()
    disliked: frozenset[str] = frozenset()
    cuisines: frozenset[str] = frozenset()
    diets: frozenset[Diet] = frozenset()
    allergies: frozenset[Allergen] = frozenset()
    max_minutes: Annotated[int, Field(ge=1, le=240)] = 240
    equipment: frozenset[Equipment]
    skill: Skill
    adult_confirmed: bool = False

    @model_validator(mode="after")
    def kroger_needs_a_location(self) -> Self:
        if self.store is StoreName.KROGER and not self.location_id:
            raise ValueError("Pick a Kroger store first.")
        return self


class PlannedRecipe(StrictModel):
    recipe: Recipe
    meals: int
    macros_per_meal: Macros


class Package(StrictModel):
    product_id: str
    name: str
    size: str
    count: int
    price_cents: int
    regular_price_cents: int
    sold_by_weight: bool
    has_allergen_data: bool
    price_source: str | None


class ShoppingItem(StrictModel):
    ingredient: str
    name: str
    packages: tuple[Package, ...]
    total_cents: int
    needed_grams: int
    leftover_grams: int


class PantryItem(StrictModel):
    ingredient: str
    name: str
    grams: int


class Plan(StrictModel):
    id: UUID | None
    store: StoreName
    store_website: str
    price_label: str
    method: PlanMethod
    meals: int
    budget_cents: int
    total_cents: int
    cost_per_meal_cents: int
    recipes: tuple[PlannedRecipe, ...]
    shopping_list: tuple[ShoppingItem, ...]
    pantry: tuple[PantryItem, ...]
    average_macros: Macros
    missed: tuple[str, ...]
    notices: tuple[str, ...]


class PlanResponse(StrictModel):
    plan: Plan | None
    smallest_budget_cents: int | None = None
    message: str | None = None


class SavedPlan(StrictModel):
    store: StoreName
    location_id: str | None
    budget_cents: int
    meals: int
    variety: Variety
    diets: frozenset[Diet]
    allergies: frozenset[Allergen]
    recipes: dict[str, int]
    gap_recipes: tuple[Recipe, ...] = ()
