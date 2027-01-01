from app.nutrition.tags import combined_allergens, combined_diets
from app.optimizer.problem import Problem, Selection


class BrokenPlanError(Exception):
    pass


def problems_with(problem: Problem, selection: Selection) -> list[str]:
    unknown = [slug for slug in selection.meals if slug not in problem.candidate]
    unknown += [f"{key[1]}" for key in selection.packages if key not in problem.product]
    if unknown:
        return [f"{name} isn't an option" for name in unknown]

    found: list[str] = []
    counts = {**selection.meals, **{key[1]: n for key, n in selection.packages.items()}}
    found += [f"{name} has a count of {count}" for name, count in counts.items() if count < 1]

    if sum(selection.meals.values()) != problem.meals:
        found.append(f"{sum(selection.meals.values())} meals instead of {problem.meals}")
    if problem.cost(selection) > problem.budget_cents:
        found.append(f"over budget by {problem.cost(selection) - problem.budget_cents} cents")
    if len(selection.meals) > problem.variety_target:
        found.append("more recipes than the variety level allows")

    bought: dict[str, int] = {}
    for key, count in selection.packages.items():
        product = problem.product[key]
        bought[key[0]] = bought.get(key[0], 0) + product.usable_grams * count
        for allergen in problem.allergies & (product.declared_allergens or frozenset()):
            found.append(f"{product.name} declares {allergen}")

    needed: dict[str, int] = {}
    for slug, count in selection.meals.items():
        recipe = problem.candidate[slug].recipe
        ingredients = [problem.ingredients[item.slug] for item in recipe.ingredients]
        allergens = combined_allergens(ingredients)
        if problem.allergies and allergens is None:
            found.append(f"{slug} has unknown allergens")
        found += [f"{slug} contains {name}" for name in problem.allergies & (allergens or set())]
        if not problem.diets <= combined_diets(ingredients):
            found.append(f"{slug} doesn't fit the diet")
        for item in recipe.ingredients:
            if not problem.ingredients[item.slug].is_pantry:
                needed[item.slug] = needed.get(item.slug, 0) + item.grams * count

    found += [
        f"not enough {slug}: {bought.get(slug, 0)} g of {grams} g"
        for slug, grams in needed.items()
        if bought.get(slug, 0) < grams
    ]
    return found


def require_valid(problem: Problem, selection: Selection) -> None:
    if found := problems_with(problem, selection):
        raise BrokenPlanError("; ".join(found))
