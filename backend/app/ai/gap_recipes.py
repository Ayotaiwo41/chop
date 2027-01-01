import asyncio
import logging
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Annotated

from pydantic import BaseModel, Field

from app.ai.client import AIUnavailableError, Conversation, GeminiClient, Json, Tool, Usage
from app.db.library import Library
from app.models.library import (
    Equipment,
    Ingredient,
    MealType,
    NutritionFacts,
    Recipe,
    RecipeGroup,
    RecipeIngredient,
    Skill,
)
from app.models.plans import PlanRequest
from app.nutrition.recipe_checks import KCAL_RANGE, LEAST_PROTEIN_G, problems_with_draft
from app.stores.estimated import read_public_prices

logger = logging.getLogger(__name__)
FEWEST_LIBRARY_RECIPES = 15
MOST_DRAFTS = 5
TIMEOUT_SECONDS = 30
REMEMBERED_REQUESTS = 200

INSTRUCTIONS = f"""You write simple, realistic recipes for a grocery budgeting app.
- Use only ingredient IDs you are given. Never name any other food, not even as a topping.
- Grams are per serving: raw meat, dry rice and grains, drained cans.
- A serving has {KCAL_RANGE.start} to {KCAL_RANGE.stop - 1} calories and at least
  {LEAST_PROTEIN_G} g of protein. Call get_nutrition once, with every ID you plan to use.
- Seasonings are 1 to 5 g per serving. Salt is at most 2 g.
- When an ingredient has a safe temperature, a step must say it, like "Cook to 165°F".
- List every appliance the steps use in equipment.
- Steps are short and complete. The tip is one friendly sentence."""


class Draft(BaseModel):
    name: Annotated[str, Field(min_length=3, max_length=60)]
    cuisine: Annotated[str, Field(min_length=3, max_length=30)]
    meal_type: MealType
    minutes: Annotated[int, Field(ge=1, le=240)]
    equipment: frozenset[Equipment]
    skill: Skill
    servings: Annotated[int, Field(ge=1, le=12)]
    ingredients: Annotated[tuple[RecipeIngredient, ...], Field(min_length=2, max_length=15)]
    steps: Annotated[
        tuple[Annotated[str, Field(max_length=500)], ...], Field(min_length=1, max_length=10)
    ]
    tip: Annotated[str, Field(max_length=200)]


class Drafts(BaseModel):
    recipes: Annotated[list[Draft], Field(max_length=MOST_DRAFTS)]


@dataclass(frozen=True)
class Attempt:
    recipe: Recipe
    problems: tuple[str, ...]


def allowed_ingredients(request: PlanRequest, library: Library) -> list[Ingredient]:
    return [
        item
        for item in library.ingredients.values()
        if item.slug not in request.disliked
        and request.diets <= item.diets
        and (
            not request.allergies
            or (item.allergens is not None and not item.allergens & request.allergies)
        )
    ]


def answer_schema() -> Json:
    """Google rejects this schema when it also lists every ID, so code checks the IDs."""

    def choice(values: Sequence[str]) -> Json:
        return {"type": "string", "enum": list(values)}

    def whole(low: int, high: int) -> Json:
        return {"type": "integer", "minimum": low, "maximum": high}

    recipe: Json = {
        "name": {"type": "string"},
        "cuisine": {"type": "string"},
        "meal_type": choice([*MealType]),
        "minutes": whole(1, 240),
        "equipment": {"type": "array", "items": choice([*Equipment])},
        "skill": choice([*Skill]),
        "servings": whole(1, 12),
        "ingredients": {
            "type": "array",
            "minItems": 2,
            "maxItems": 15,
            "items": {
                "type": "object",
                "properties": {
                    "slug": {"type": "string", "description": "An allowed ingredient ID"},
                    "grams": whole(1, 500),
                },
                "required": ["slug", "grams"],
            },
        },
        "steps": {"type": "array", "minItems": 1, "maxItems": 10, "items": {"type": "string"}},
        "tip": {"type": "string"},
    }
    return {
        "type": "object",
        "properties": {
            "recipes": {
                "type": "array",
                "maxItems": MOST_DRAFTS,
                "items": {"type": "object", "properties": recipe, "required": list(recipe)},
            }
        },
        "required": ["recipes"],
    }


def make_tools(
    allowed: Sequence[Ingredient], nutrition: Mapping[str, NutritionFacts]
) -> dict[str, Tool]:
    by_slug = {item.slug: item for item in allowed}

    def list_of(name: str) -> Json:
        return {
            "type": "object",
            "properties": {name: {"type": "array", "items": {"type": "string"}}},
            "required": [name],
        }

    def search_ingredients(words: list[str]) -> list[Json]:
        lowered = [word.lower().rstrip("s") for word in words]
        return [
            {"id": item.slug, "name": item.name, "safe_temp_f": item.safe_temp_f}
            for item in allowed
            if any(word in f"{item.slug} {item.name} {item.tab}".lower() for word in lowered)
        ]

    def get_nutrition(ids: list[str]) -> Json:
        return {
            slug: nutrition[slug].per_100g.model_dump(include={"kcal", "protein_g", "fiber_g"})
            for slug in ids
            if slug in by_slug
        }

    def get_price(ids: list[str]) -> Json:
        prices = read_public_prices()
        return {
            slug: f"${prices[slug].price_cents / 100:.2f} for {prices[slug].package} (estimated)"
            for slug in ids
            if slug in by_slug and slug in prices
        }

    return {
        "search_ingredients": Tool(
            "Find allowed ingredients by words such as 'chicken', 'beans' or 'vegetables'.",
            list_of("words"),
            search_ingredients,
        ),
        "get_nutrition": Tool(
            "Calories, protein and fiber per 100 g. Ask for many IDs at once.",
            list_of("ids"),
            get_nutrition,
        ),
        "get_price": Tool(
            "Typical US price of one package. Ask for many IDs at once.",
            list_of("ids"),
            get_price,
        ),
    }


def prompt_for(request: PlanRequest, allowed: Sequence[Ingredient]) -> str:
    cuisines = (
        f"They enjoy {', '.join(sorted(request.cuisines))} food. " if request.cuisines else ""
    )
    return (
        f"Write {MOST_DRAFTS} different recipes. Each takes at most {request.max_minutes} minutes, "
        f"suits a {request.skill} cook and uses only: {', '.join(sorted(request.equipment))}. "
        f"{cuisines}Keep them cheap by sharing ingredients between recipes.\n"
        f"Allowed ingredient IDs: {', '.join(item.slug for item in allowed)}"
    )


def to_recipe(draft: Draft, number: int) -> Recipe:
    name = re.sub(r"[^a-z0-9]+", "-", draft.name.lower()).strip("-")
    return Recipe(
        id=-number,
        slug=f"ai-{name or number}",
        group=RecipeGroup.QUICK,
        is_ai_draft=True,
        **draft.model_dump(),
    )


class GapRecipes:
    def __init__(
        self,
        client: GeminiClient,
        library: Library,
        nutrition: Mapping[str, NutritionFacts],
        timeout_seconds: float = TIMEOUT_SECONDS,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._client = client
        self._library = library
        self._nutrition = nutrition
        self._remembered: dict[tuple[object, ...], list[Recipe]] = {}

    async def create(self, request: PlanRequest) -> list[Recipe]:
        key = (
            request.allergies,
            request.diets,
            request.disliked,
            request.cuisines,
            request.equipment,
            request.max_minutes,
            request.skill,
        )
        if key not in self._remembered:
            attempts = (await self.attempt(request, Usage()))[-1]
            if len(self._remembered) >= REMEMBERED_REQUESTS:
                self._remembered.pop(next(iter(self._remembered)))
            self._remembered[key] = [item.recipe for item in attempts if not item.problems]
        return self._remembered[key]

    async def attempt(self, request: PlanRequest, usage: Usage) -> list[list[Attempt]]:
        """Returns Gemini's first answer and the final one, with every problem code found."""
        allowed = allowed_ingredients(request, self._library)
        conversation = Conversation(
            self._client,
            INSTRUCTIONS,
            Drafts,
            answer_schema(),
            make_tools(allowed, self._nutrition),
            usage=usage,
        )
        try:
            async with asyncio.timeout(self._timeout_seconds):
                answer = await conversation.ask(prompt_for(request, allowed))
                first = self._check(answer, request)
                broken = [item for item in first if item.problems]
                if first and (not broken or not conversation.retries):
                    return [first]
                conversation.retries = 0
                try:
                    fixed = self._check(await conversation.ask(self._feedback(broken)), request)
                except (AIUnavailableError, TimeoutError):
                    if len(broken) == len(first):
                        raise
                    return [first]
        except TimeoutError as error:
            raise AIUnavailableError("Gemini took too long.") from error
        return [first, self._merge(first, fixed)]

    def _check(self, answer: Drafts, request: PlanRequest) -> list[Attempt]:
        recipes = [to_recipe(draft, number) for number, draft in enumerate(answer.recipes, 1)]
        return [
            Attempt(
                recipe,
                tuple(problems_with_draft(recipe, request, self._library, self._nutrition)),
            )
            for recipe in recipes
        ]

    @staticmethod
    def _feedback(broken: Sequence[Attempt]) -> str:
        if not broken:
            return "That list was empty. Write the recipes."
        lines = [f"{item.recipe.name}: {'; '.join(item.problems)}" for item in broken]
        return "Fix these recipes and return only the fixed ones.\n" + "\n".join(lines)

    @staticmethod
    def _merge(first: Sequence[Attempt], fixed: Sequence[Attempt]) -> list[Attempt]:
        merged: dict[str, Attempt] = {}
        for item in [*(a for a in first if not a.problems), *fixed]:
            merged.setdefault(item.recipe.slug, item)
        return [
            Attempt(item.recipe.model_copy(update={"id": -number}), item.problems)
            for number, item in enumerate(merged.values(), 1)
        ][:MOST_DRAFTS]


def needs_gap_recipes(recipes: Sequence[Recipe]) -> bool:
    return len(recipes) < FEWEST_LIBRARY_RECIPES
