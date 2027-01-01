from enum import StrEnum
from typing import Annotated

from pydantic import Field

from app.models.library import StrictModel


class Sex(StrEnum):
    WOMAN = "woman"
    MAN = "man"
    UNSPECIFIED = "unspecified"


class Activity(StrEnum):
    SEDENTARY = "sedentary"
    LIGHT = "light"
    MODERATE = "moderate"
    ACTIVE = "active"
    VERY_ACTIVE = "very_active"


class Goal(StrEnum):
    CUT = "cut"
    BULK = "bulk"
    MAINTAIN = "maintain"
    HIGH_PROTEIN = "high_protein"
    HIGH_FIBER = "high_fiber"
    LOWER_SODIUM = "lower_sodium"


MealsPerDay = Annotated[int, Field(ge=1, le=6)]


class BodyStats(StrictModel):
    """Used once to compute targets. Never store or log this."""

    sex: Sex
    age: Annotated[int, Field(ge=1, le=120)]
    height_cm: Annotated[float, Field(ge=100, le=250)]
    weight_kg: Annotated[float, Field(ge=25, le=350)]
    activity: Activity


class TargetsRequest(StrictModel):
    goal: Goal
    body: BodyStats | None = None
    pregnant_or_breastfeeding: bool = False
    meals_per_day: MealsPerDay = 3
    kcal_override: Annotated[int, Field(gt=0, le=6000)] | None = None
    protein_override_g: Annotated[int, Field(gt=0, le=400)] | None = None


class NutritionTargets(StrictModel):
    kcal: int
    protein_g: int
    fiber_g: int | None = None
    sodium_mg: int | None = None


class TargetsResponse(StrictModel):
    goal: Goal
    daily: NutritionTargets | None
    per_meal: NutritionTargets | None
    notices: tuple[str, ...]
    disclaimer: str
