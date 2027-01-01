import logging
from collections.abc import Iterable, Sequence

from app.db.library import Library
from app.models.library import Allergen, Recipe, RecipeIngredient, Skill
from app.models.plans import PlanRequest
from app.models.stores import PricedProduct
from app.nutrition.tags import combined_allergens, combined_diets

logger = logging.getLogger(__name__)
SKILL_ORDER = list(Skill)


def is_safe(recipe: Recipe, request: PlanRequest, library: Library) -> bool:
    ingredients = library.ingredients_of(recipe)
    allergens = combined_allergens(ingredients)
    if request.allergies and (allergens is None or allergens & request.allergies):
        return False
    return request.diets <= combined_diets(ingredients)


def has_disliked(recipe: Recipe, request: PlanRequest) -> bool:
    return any(item.slug in request.disliked for item in recipe.ingredients)


def skill_fits(recipe: Recipe, request: PlanRequest) -> bool:
    return SKILL_ORDER.index(recipe.skill) <= SKILL_ORDER.index(request.skill)


def recipes_for(request: PlanRequest, library: Library) -> list[Recipe]:
    return [
        recipe
        for recipe in library.recipes
        if is_safe(recipe, request, library)
        and not has_disliked(recipe, request)
        and recipe.minutes <= request.max_minutes
        and recipe.equipment <= request.equipment
        and skill_fits(recipe, request)
    ]


def ingredients_to_price(recipes: Iterable[Recipe], library: Library) -> list[str]:
    slugs: set[str] = set()
    for recipe in recipes:
        for ingredient in library.ingredients_of(recipe):
            if not ingredient.is_pantry:
                slugs |= {ingredient.slug, ingredient.substitute or ingredient.slug}
    return sorted(slugs)


def safe_products(
    products: Iterable[PricedProduct], allergies: frozenset[Allergen]
) -> list[PricedProduct]:
    return [
        product
        for product in products
        if not (product.declared_allergens or frozenset()) & allergies
    ]


def swap_missing(recipe: Recipe, stocked: set[str], library: Library) -> Recipe | None:
    grams: dict[str, int] = {}
    for item in recipe.ingredients:
        ingredient = library.ingredients[item.slug]
        slug = item.slug
        if not ingredient.is_pantry and slug not in stocked:
            if ingredient.substitute not in stocked:
                logger.info("Dropped %s: no priced product for %s", recipe.slug, slug)
                return None
            slug = ingredient.substitute
        grams[slug] = grams.get(slug, 0) + item.grams
    items = tuple(RecipeIngredient(slug=slug, grams=amount) for slug, amount in grams.items())
    return recipe.model_copy(update={"ingredients": items})


def with_available_products(
    request: PlanRequest,
    recipes: Iterable[Recipe],
    products: Sequence[PricedProduct],
    library: Library,
) -> list[Recipe]:
    stocked = {product.ingredient for product in safe_products(products, request.allergies)}
    swapped = (swap_missing(recipe, stocked, library) for recipe in recipes)
    return [
        recipe
        for recipe in swapped
        if recipe and is_safe(recipe, request, library) and not has_disliked(recipe, request)
    ]
