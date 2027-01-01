import re
from collections.abc import Mapping

from app.db.library import Library
from app.models.library import Equipment, NutritionFacts, Recipe
from app.models.plans import PlanRequest
from app.nutrition.allergen_words import allergens_mentioned
from app.nutrition.macros import calculate_macros
from app.nutrition.tags import combined_allergens
from app.optimizer.filters import has_disliked, is_safe, skill_fits

KCAL_RANGE = range(350, 901)
LEAST_PROTEIN_G = 10
MOST_SEASONING_G = 15
MOST_PANTRY_G = {"flour": 120, "vegetable-oil": 30}
APPLIANCE_WORDS = {
    Equipment.AIR_FRYER: "air fryer",
    Equipment.MICROWAVE: "microwave",
    Equipment.OVEN: "preheat the oven",
}


def problems_with_draft(
    recipe: Recipe,
    request: PlanRequest,
    library: Library,
    nutrition: Mapping[str, NutritionFacts],
) -> list[str]:
    slugs = [item.slug for item in recipe.ingredients]
    if unknown := sorted(set(slugs) - library.ingredients.keys()):
        return [f"these ingredient IDs don't exist: {', '.join(unknown)}"]
    if len(set(slugs)) < len(slugs):
        return ["list each ingredient once"]

    found: list[str] = []
    ingredients = library.ingredients_of(recipe)
    if not is_safe(recipe, request, library):
        found.append("the ingredients don't fit the allergies or diet")
    if has_disliked(recipe, request):
        found.append("it uses a food they dislike")
    if recipe.minutes > request.max_minutes:
        found.append(f"it must take at most {request.max_minutes} minutes")
    if extra := sorted(recipe.equipment - request.equipment):
        found.append(f"this equipment isn't available: {', '.join(extra)}")
    if not skill_fits(recipe, request):
        found.append(f"it must suit a {request.skill} cook")

    text = " ".join([recipe.name, *recipe.steps, recipe.tip])
    untagged = allergens_mentioned(text) - (combined_allergens(ingredients) or frozenset())
    if untagged:
        found.append(f"the text names foods that aren't ingredients: {', '.join(sorted(untagged))}")
    for equipment, words in APPLIANCE_WORDS.items():
        if words in text.lower() and equipment not in recipe.equipment:
            found.append(f"the steps use the {words}, which isn't in the equipment list")

    hottest = max((item.safe_temp_f or 0 for item in ingredients), default=0)
    if hottest and not re.search(rf"\b{hottest}\s?°F", " ".join(recipe.steps)):
        found.append(f"the steps must say to cook to {hottest}°F")

    for item in recipe.ingredients:
        most = MOST_PANTRY_G.get(item.slug, MOST_SEASONING_G)
        if library.ingredients[item.slug].is_pantry and item.grams > most:
            found.append(f"{item.grams} g of {item.slug} per serving is too much")

    per_100g = {slug: nutrition[slug].per_100g for slug in slugs}
    macros = calculate_macros(recipe.ingredients, per_100g)
    if round(macros.kcal) not in KCAL_RANGE:
        found.append(
            f"a serving has {macros.kcal:.0f} calories, and needs "
            f"{KCAL_RANGE.start} to {KCAL_RANGE.stop - 1}"
        )
    if macros.protein_g < LEAST_PROTEIN_G:
        found.append(f"a serving needs at least {LEAST_PROTEIN_G} g of protein")
    return found
