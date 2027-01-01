from collections.abc import Mapping
from dataclasses import replace

from app.optimizer.problem import NutrientLimit, Problem, ProductKey, Selection, key_of


def simple_packages(problem: Problem, meals: Mapping[str, int]) -> dict[ProductKey, int]:
    """Covers each ingredient with one product, bought as many times as needed."""
    packages: dict[ProductKey, int] = {}
    for slug, grams in problem.grams_needed(meals).items():
        count, product = min(
            ((-(-grams // item.usable_grams), item) for item in problem.products_for[slug]),
            key=lambda option: option[0] * option[1].price_cents,
        )
        packages[key_of(product)] = count
    return packages


def scaled(limit: NutrientLimit, done: int, meals: int) -> NutrientLimit:
    return replace(
        limit,
        low=None if limit.low is None else limit.low * done // meals,
        high=None if limit.high is None else limit.high * done // meals,
    )


def greedy(problem: Problem) -> Selection | None:
    """Adds the meal that helps the score most, one at a time, and never looks back."""
    chosen = Selection()
    for done in range(1, problem.meals + 1):
        so_far = replace(
            problem,
            limits=tuple(scaled(limit, done, problem.meals) for limit in problem.limits),
        )
        options: list[Selection] = []
        for slug in problem.candidate:
            if slug not in chosen.meals and len(chosen.meals) >= problem.variety_target:
                continue
            if chosen.meals.get(slug, 0) >= problem.most_repeats:
                continue
            meals = {**chosen.meals, slug: chosen.meals.get(slug, 0) + 1}
            option = Selection(meals, simple_packages(problem, meals))
            if problem.cost(option) <= problem.budget_cents:
                options.append(option)
        if not options:
            return None
        chosen = max(options, key=so_far.score)
    return chosen
