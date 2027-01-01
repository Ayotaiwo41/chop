from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class Allergen(StrEnum):
    MILK = "milk"
    EGGS = "eggs"
    FISH = "fish"
    SHELLFISH = "shellfish"
    TREE_NUTS = "tree_nuts"
    PEANUTS = "peanuts"
    WHEAT = "wheat"
    SOY = "soy"
    SESAME = "sesame"


class Diet(StrEnum):
    VEGAN = "vegan"
    VEGETARIAN = "vegetarian"
    PESCATARIAN = "pescatarian"
    GLUTEN_FREE = "gluten_free"
    HALAL = "halal"
    KOSHER = "kosher"


class Tab(StrEnum):
    MEAT = "meat"
    SEAFOOD = "seafood"
    DAIRY_EGGS = "dairy_eggs"
    BEANS_SOY = "beans_soy"
    GRAINS = "grains"
    VEGETABLES = "vegetables"
    FRUIT = "fruit"
    SAUCES_EXTRAS = "sauces_extras"
    PANTRY = "pantry"


class Equipment(StrEnum):
    MICROWAVE = "microwave"
    STOVETOP = "stovetop"
    OVEN = "oven"
    AIR_FRYER = "air_fryer"


class Skill(StrEnum):
    BEGINNER = "beginner"
    COMFORTABLE = "comfortable"
    CONFIDENT = "confident"


class MealType(StrEnum):
    BREAKFAST = "breakfast"
    MAIN = "main"


class RecipeGroup(StrEnum):
    NIGERIAN = "nigerian"
    HIGH_FIBER = "high_fiber"
    CURRIES = "curries"
    BURGERS = "burgers"
    PIZZAS = "pizzas"
    BOWLS = "bowls"
    QUICK = "quick"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Amount = Annotated[float, Field(ge=0)]


class Macros(StrictModel):
    kcal: Amount
    protein_g: Amount
    carbs_g: Amount
    fat_g: Amount
    fiber_g: Amount
    sodium_mg: Amount


class NutritionFacts(StrictModel):
    fdc_id: int
    fdc_description: str
    per_100g: Macros


class Ingredient(StrictModel):
    id: int
    slug: str
    name: str
    tab: Tab
    allergens: frozenset[Allergen] | None
    diets: frozenset[Diet]
    is_pantry: bool
    safe_temp_f: int | None
    usda_name: str
    search_term: str
    must_include: tuple[str, ...]
    must_exclude: tuple[str, ...]
    substitute: str | None
    usable_percent: Annotated[int, Field(ge=1, le=100)] = 100
    grams_each: Annotated[int, Field(gt=0)] | None = None
    grams_per_ml: Annotated[float, Field(gt=0)] | None = None
    aisles: tuple[str, ...] = ()
    min_package_grams: Annotated[int, Field(ge=1)] = 1


class RecipeIngredient(StrictModel):
    slug: str
    grams: Annotated[int, Field(ge=1, le=500)]


class Recipe(StrictModel):
    id: int
    slug: str
    name: str
    group: RecipeGroup
    cuisine: str
    meal_type: MealType
    minutes: Annotated[int, Field(ge=1, le=240)]
    equipment: frozenset[Equipment]
    skill: Skill
    servings: Annotated[int, Field(ge=1, le=12)]
    ingredients: tuple[RecipeIngredient, ...]
    steps: Annotated[tuple[str, ...], Field(min_length=1)]
    tip: str
    photo_url: str | None = None
    photo_credit: str | None = None
    is_ai_draft: bool = False
