from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property

from app.db.library import Library
from app.models.library import Allergen, Diet, Ingredient, Macros, NutritionFacts, Recipe
from app.models.plans import DailyTargets, PlanRequest, Variety
from app.models.stores import PricedProduct
from app.nutrition.macros import calculate_macros
from app.optimizer.filters import recipes_for, safe_products, with_available_products

POINTS_PER_CENT = 100
W_LIKE_CENTS = 50
W_VARIETY_CENTS = 800
W_NUTRITION_CENTS = 4000
MAX_LIKES_PER_MEAL = 3
CALORIE_TOLERANCE_PERCENT = 10
MEALS_PER_RECIPE = {Variety.MEAL_PREP: 4, Variety.BALANCED: 2, Variety.MAX: 1}

ProductKey = tuple[str, str]


def variety_target(variety: Variety, meals: int) -> int:
    return -(-meals // MEALS_PER_RECIPE[variety])


def repeat_limit(meals: int, target: int, recipes: int) -> int:
    """Twice an even share, or more when there are too few recipes to go around."""
    return max(2 * -(-meals // target), -(-meals // max(recipes, 1)))


def key_of(product: PricedProduct) -> ProductKey:
    return product.ingredient, product.product_id


@dataclass(frozen=True)
class NutrientLimit:
    """Totals for the whole plan, in tenths of a gram, milligrams or calories."""

    nutrient: str
    units_per_amount: int
    points_per_unit: int
    low: int | None = None
    high: int | None = None

    def units(self, macros: Macros) -> int:
        return round(getattr(macros, self.nutrient) * self.units_per_amount)

    def missed_by(self, total: int) -> int:
        short = self.low - total if self.low is not None else 0
        over = total - self.high if self.high is not None else 0
        return max(0, short, over)


@dataclass(frozen=True)
class Candidate:
    recipe: Recipe
    macros: Macros
    needs: Mapping[str, int]
    likes: int


@dataclass(frozen=True)
class Selection:
    meals: Mapping[str, int] = field(default_factory=dict)
    packages: Mapping[ProductKey, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Problem:
    candidates: tuple[Candidate, ...]
    products: tuple[PricedProduct, ...]
    ingredients: Mapping[str, Ingredient]
    limits: tuple[NutrientLimit, ...]
    meals: int
    budget_cents: int
    variety_target: int
    most_repeats: int
    allergies: frozenset[Allergen]
    diets: frozenset[Diet]

    @cached_property
    def candidate(self) -> dict[str, Candidate]:
        return {candidate.recipe.slug: candidate for candidate in self.candidates}

    @cached_property
    def product(self) -> dict[ProductKey, PricedProduct]:
        return {key_of(product): product for product in self.products}

    @cached_property
    def products_for(self) -> dict[str, list[PricedProduct]]:
        grouped: dict[str, list[PricedProduct]] = {}
        for product in self.products:
            grouped.setdefault(product.ingredient, []).append(product)
        return {slug: worth_considering(found) for slug, found in grouped.items()}

    def cost(self, selection: Selection) -> int:
        return sum(
            self.product[key].price_cents * count for key, count in selection.packages.items()
        )

    def grams_needed(self, meals: Mapping[str, int]) -> Counter[str]:
        needed: Counter[str] = Counter()
        for slug, count in meals.items():
            for ingredient, grams in self.candidate[slug].needs.items():
                needed[ingredient] += grams * count
        return needed

    def nutrient_total(self, limit: NutrientLimit, meals: Mapping[str, int]) -> int:
        return sum(
            limit.units(self.candidate[slug].macros) * count for slug, count in meals.items()
        )

    def score(self, selection: Selection) -> int:
        likes = sum(self.candidate[slug].likes * count for slug, count in selection.meals.items())
        missing_recipes = max(0, self.variety_target - len(selection.meals))
        cents = W_LIKE_CENTS * likes - self.cost(selection) - W_VARIETY_CENTS * missing_recipes
        nutrition = sum(
            limit.points_per_unit * limit.missed_by(self.nutrient_total(limit, selection.meals))
            for limit in self.limits
        )
        return cents * POINTS_PER_CENT - nutrition


def worth_considering(products: Sequence[PricedProduct]) -> list[PricedProduct]:
    """Drops any package that costs at least as much as a bigger one."""
    kept: list[PricedProduct] = []
    for product in sorted(products, key=lambda item: (item.price_cents, -item.usable_grams)):
        if not kept or product.usable_grams > kept[-1].usable_grams:
            kept.append(product)
    return kept


def nutrient_limits(
    targets: DailyTargets | None, meals: int, meals_per_day: int
) -> tuple[NutrientLimit, ...]:
    if targets is None:
        return ()

    def limit(nutrient: str, daily: int, scale: int, low: int | None, high: int | None) -> None:
        total = daily * scale * meals / meals_per_day
        limits.append(
            NutrientLimit(
                nutrient=nutrient,
                units_per_amount=scale,
                points_per_unit=max(1, round(W_NUTRITION_CENTS * POINTS_PER_CENT * meals / total)),
                low=None if low is None else round(total * low / 100),
                high=None if high is None else round(total * high / 100),
            )
        )

    limits: list[NutrientLimit] = []
    limit("protein_g", targets.protein_g, 10, 100, None)
    limit(
        "kcal",
        targets.kcal,
        1,
        100 - CALORIE_TOLERANCE_PERCENT,
        100 + CALORIE_TOLERANCE_PERCENT,
    )
    if targets.fiber_g:
        limit("fiber_g", targets.fiber_g, 10, 100, None)
    if targets.sodium_mg:
        limit("sodium_mg", targets.sodium_mg, 1, None, 100)
    return tuple(limits)


def build_problem(
    request: PlanRequest,
    library: Library,
    nutrition: Mapping[str, NutritionFacts],
    products: Sequence[PricedProduct],
) -> Problem:
    per_100g = {slug: facts.per_100g for slug, facts in nutrition.items()}
    recipes = with_available_products(request, recipes_for(request, library), products, library)
    candidates = tuple(
        Candidate(
            recipe=recipe,
            macros=calculate_macros(recipe.ingredients, per_100g),
            needs={
                item.slug: item.grams
                for item in recipe.ingredients
                if not library.ingredients[item.slug].is_pantry
            },
            likes=min(
                MAX_LIKES_PER_MEAL,
                sum(item.slug in request.liked for item in recipe.ingredients)
                + (recipe.cuisine in request.cuisines),
            ),
        )
        for recipe in recipes
    )
    used = {slug for candidate in candidates for slug in candidate.needs}
    target = variety_target(request.variety, request.meals)
    return Problem(
        candidates=candidates,
        products=tuple(
            product
            for product in safe_products(products, request.allergies)
            if product.ingredient in used
        ),
        ingredients=library.ingredients,
        limits=nutrient_limits(request.targets, request.meals, request.meals_per_day),
        meals=request.meals,
        budget_cents=request.budget_cents,
        variety_target=target,
        most_repeats=repeat_limit(request.meals, target, len(candidates)),
        allergies=request.allergies,
        diets=request.diets,
    )
