from uuid import UUID

from app.models.library import Macros
from app.models.plans import Package, PantryItem, Plan, PlanMethod, PlannedRecipe, ShoppingItem
from app.optimizer.problem import Problem, Selection
from app.stores.base import StoreAdapter

LABEL_WARNING = "Check the package label. Chop can't see every ingredient or cross-contact warning."
CERTIFICATION_NOTICE = "Halal and kosher are matched on ingredients only, not on certification."
AI_NOTICE = "Recipes marked as AI drafts passed our checks, but nobody has cooked them yet."
WEIGHT_NOTICE = "Items sold by weight are priced per package here. The scale decides at checkout."
NUTRIENT_NAMES = {
    "protein_g": ("Protein", "g"),
    "kcal": ("Calories", "calories"),
    "fiber_g": ("Fiber", "g"),
    "sodium_mg": ("Sodium", "mg"),
}


def average_macros(problem: Problem, selection: Selection) -> Macros:
    return Macros(
        **{
            name: sum(
                getattr(problem.candidate[slug].macros, name) * count
                for slug, count in selection.meals.items()
            )
            / problem.meals
            for name in Macros.model_fields
        }
    )


def missed_goals(problem: Problem, selection: Selection) -> tuple[str, ...]:
    missed: list[str] = []
    if len(selection.meals) < problem.variety_target:
        used = len(selection.meals)
        missed.append(
            f"{used} recipe{'' if used == 1 else 's'} instead of {problem.variety_target}"
        )
    if max(selection.meals.values()) > problem.most_repeats:
        missed.append("One recipe repeats a lot, to stay under budget")
    for limit in problem.limits:
        per_meal = limit.units_per_amount * problem.meals
        total = problem.nutrient_total(limit, selection.meals)
        is_short = limit.low is not None and total < limit.low
        bound = limit.low if is_short else limit.high
        if not limit.missed_by(total) or round(total / per_meal) == round(bound / per_meal):
            continue
        name, unit = NUTRIENT_NAMES[limit.nutrient]
        verb = "average" if name == "Calories" else "averages"
        missed.append(
            f"{name} {verb} {total / per_meal:,.0f} {unit} a meal, "
            f"{'under' if is_short else 'over'} the {bound / per_meal:,.0f} {unit} "
            f"{'minimum' if is_short else 'maximum'}"
        )
    return tuple(missed)


def shopping_list(problem: Problem, selection: Selection) -> tuple[ShoppingItem, ...]:
    items: list[ShoppingItem] = []
    for slug, needed in problem.grams_needed(selection.meals).items():
        bought = [
            (problem.product[key], count)
            for key, count in selection.packages.items()
            if key[0] == slug
        ]
        items.append(
            ShoppingItem(
                ingredient=slug,
                name=problem.ingredients[slug].name,
                packages=tuple(
                    Package(
                        product_id=product.product_id,
                        name=product.name,
                        size=product.size,
                        count=count,
                        price_cents=product.price_cents,
                        regular_price_cents=product.regular_price_cents,
                        sold_by_weight=product.sold_by_weight,
                        has_allergen_data=product.declared_allergens is not None,
                        price_source=product.price_source,
                    )
                    for product, count in bought
                ),
                total_cents=sum(product.price_cents * count for product, count in bought),
                needed_grams=needed,
                leftover_grams=sum(product.usable_grams * count for product, count in bought)
                - needed,
            )
        )
    return tuple(items)


def pantry_list(problem: Problem, selection: Selection) -> tuple[PantryItem, ...]:
    grams: dict[str, int] = {}
    for slug, count in selection.meals.items():
        for item in problem.candidate[slug].recipe.ingredients:
            if problem.ingredients[item.slug].is_pantry:
                grams[item.slug] = grams.get(item.slug, 0) + item.grams * count
    return tuple(
        PantryItem(ingredient=slug, name=problem.ingredients[slug].name, grams=amount)
        for slug, amount in grams.items()
    )


def present(
    problem: Problem,
    selection: Selection,
    *,
    store: StoreAdapter,
    method: PlanMethod,
    plan_id: UUID | None,
    budget_cents: int,
    extra_notices: tuple[str, ...] = (),
) -> Plan:
    total = problem.cost(selection)
    items = shopping_list(problem, selection)
    notices = list(extra_notices)
    if problem.allergies:
        notices.append(LABEL_WARNING)
    if problem.diets & {"halal", "kosher"}:
        notices.append(CERTIFICATION_NOTICE)
    if any(problem.candidate[slug].recipe.is_ai_draft for slug in selection.meals):
        notices.append(AI_NOTICE)
    if any(package.sold_by_weight for item in items for package in item.packages):
        notices.append(WEIGHT_NOTICE)

    return Plan(
        id=plan_id,
        store=store.store,
        store_website=store.website,
        price_label="estimated, before tax" if store.is_estimate else "before tax",
        method=method,
        meals=problem.meals,
        budget_cents=budget_cents,
        total_cents=total,
        cost_per_meal_cents=-(-total // problem.meals),
        recipes=tuple(
            PlannedRecipe(
                recipe=problem.candidate[slug].recipe,
                meals=count,
                macros_per_meal=problem.candidate[slug].macros,
            )
            for slug, count in selection.meals.items()
        ),
        shopping_list=items,
        pantry=pantry_list(problem, selection),
        average_macros=average_macros(problem, selection),
        missed=missed_goals(problem, selection),
        notices=tuple(notices),
    )
