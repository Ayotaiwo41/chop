from collections.abc import Mapping
from dataclasses import dataclass, replace

from ortools.sat.python import cp_model

from app.optimizer.problem import (
    POINTS_PER_CENT,
    W_LIKE_CENTS,
    W_VARIETY_CENTS,
    Problem,
    ProductKey,
    Selection,
    key_of,
)

TIME_LIMIT_SECONDS = 3.0
WORKERS = 4


@dataclass(frozen=True)
class CheapestResult:
    selection: Selection | None
    is_proven: bool


class PlanModel:
    def __init__(self, problem: Problem) -> None:
        self.problem = problem
        self.model = cp_model.CpModel()
        model, meals = self.model, problem.meals

        most = min(meals, problem.most_repeats)
        self.meals = {slug: model.new_int_var(0, most, slug) for slug in problem.candidate}
        self.used = {slug: model.new_bool_var(f"use {slug}") for slug in problem.candidate}
        self.packages: dict[ProductKey, cp_model.IntVar] = {}
        self.objective: int | None = None

        model.add(sum(self.meals.values()) == meals)
        model.add(sum(self.used.values()) <= problem.variety_target)
        for slug, count in self.meals.items():
            model.add(count >= self.used[slug])
            model.add(count <= meals * self.used[slug])

        for ingredient, products in problem.products_for.items():
            uses = {
                slug: candidate.needs[ingredient]
                for slug, candidate in problem.candidate.items()
                if ingredient in candidate.needs
            }
            most = meals * max(uses.values())
            for product in products:
                self.packages[key_of(product)] = model.new_int_var(
                    0, -(-most // product.usable_grams), f"buy {product.product_id}"
                )
            bought = sum(
                product.usable_grams * self.packages[key_of(product)] for product in products
            )
            model.add(bought >= sum(grams * self.meals[slug] for slug, grams in uses.items()))

        self.cost = sum(
            problem.product[key].price_cents * count for key, count in self.packages.items()
        )

    def maximize_score(self) -> None:
        problem, model = self.problem, self.model
        model.add(self.cost <= problem.budget_cents)

        missing_recipes = model.new_int_var(0, problem.variety_target, "missing recipes")
        model.add(missing_recipes >= problem.variety_target - sum(self.used.values()))

        nutrition = []
        for limit in problem.limits:
            units = {
                slug: limit.units(candidate.macros) for slug, candidate in problem.candidate.items()
            }
            total = sum(units[slug] * count for slug, count in self.meals.items())
            worst = max(limit.low or 0, problem.meals * max(units.values()))
            missed = model.new_int_var(0, worst, f"missed {limit.nutrient}")
            if limit.low is not None:
                model.add(missed >= limit.low - total)
            if limit.high is not None:
                model.add(missed >= total - limit.high)
            nutrition.append(limit.points_per_unit * missed)

        likes = sum(problem.candidate[slug].likes * count for slug, count in self.meals.items())
        cents = W_LIKE_CENTS * likes - self.cost - W_VARIETY_CENTS * missing_recipes
        model.maximize(POINTS_PER_CENT * cents - sum(nutrition))

    def start_from(self, selection: Selection) -> None:
        for slug, count in self.meals.items():
            self.model.add_hint(count, selection.meals.get(slug, 0))
            self.model.add_hint(self.used[slug], slug in selection.meals)
        for key, count in self.packages.items():
            self.model.add_hint(count, selection.packages.get(key, 0))

    def solve(self) -> tuple[Selection | None, bool]:
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = TIME_LIMIT_SECONDS
        solver.parameters.num_workers = WORKERS
        status = solver.solve(self.model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None, status == cp_model.INFEASIBLE
        self.objective = round(solver.objective_value)
        return (
            Selection(
                meals={s: solver.value(v) for s, v in self.meals.items() if solver.value(v)},
                packages={k: solver.value(v) for k, v in self.packages.items() if solver.value(v)},
            ),
            status == cp_model.OPTIMAL,
        )


def optimize(problem: Problem, hint: Selection | None) -> Selection | None:
    plan = PlanModel(problem)
    plan.maximize_score()
    if hint:
        plan.start_from(hint)
    return plan.solve()[0]


def cheapest_selection(
    problem: Problem, fixed_meals: Mapping[str, int] | None = None
) -> CheapestResult:
    """Ignores the budget and every preference, and finds the lowest possible cost."""
    plan = PlanModel(replace(problem, most_repeats=problem.meals))
    for slug, count in (fixed_meals or {}).items():
        plan.model.add(plan.meals[slug] == count)
    plan.model.minimize(plan.cost)
    selection, is_proven = plan.solve()
    return CheapestResult(selection, is_proven)
