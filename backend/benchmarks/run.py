"""Compares greedy with the optimizer. Runs one scenario at a time so the times are fair."""

import argparse
import asyncio
import csv
import json
import platform
import statistics
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path

from app.db.library import read_library, read_nutrition
from app.models.stores import StoreName
from app.optimizer.checker import require_valid
from app.optimizer.exact import TIME_LIMIT_SECONDS, WORKERS, cheapest_selection, optimize
from app.optimizer.filters import ingredients_to_price, recipes_for
from app.optimizer.greedy import greedy
from app.optimizer.problem import Problem, Selection, build_problem
from app.stores.estimated import EstimatedAdapter
from benchmarks.scenarios import COUNT, SEED, Scenario, scenarios

RESULTS = Path(__file__).parent / "results.json"
ROWS = Path(__file__).parent / "scenarios.csv"
LIBRARY = read_library()
NUTRITION = read_nutrition()


@dataclass(frozen=True)
class Outcome:
    found: bool
    seconds: float
    cost_cents: int | None = None
    score: int | None = None
    hit_nutrition: bool = False
    hit_protein: bool = False
    hit_variety: bool = False
    extra_repeats: bool = False


@dataclass(frozen=True)
class Row:
    scenario: Scenario
    recipes_allowed: int
    greedy: Outcome
    optimizer: Outcome
    why_no_plan: str | None = None


def problem_for(scenario: Scenario) -> Problem:
    request = scenario.request()
    slugs = ingredients_to_price(recipes_for(request, LIBRARY), LIBRARY)
    products = asyncio.run(
        EstimatedAdapter(StoreName.ALDI).get_prices("", [LIBRARY.ingredients[s] for s in slugs])
    )
    return build_problem(request, LIBRARY, NUTRITION, products)


def outcome(
    problem: Problem, selection: Selection | None, seconds: float, extra_repeats: bool
) -> Outcome:
    if selection is None:
        return Outcome(found=False, seconds=seconds)
    require_valid(problem, selection)
    missed = {
        limit.nutrient: limit.missed_by(problem.nutrient_total(limit, selection.meals))
        for limit in problem.limits
    }
    return Outcome(
        found=True,
        seconds=seconds,
        cost_cents=problem.cost(selection),
        score=problem.score(selection),
        hit_nutrition=not any(missed.values()),
        hit_protein=not missed["protein_g"],
        hit_variety=len(selection.meals) >= problem.variety_target,
        extra_repeats=extra_repeats,
    )


def why_no_plan(problem: Problem) -> str:
    """Separates requests that can't be filled from ones both methods missed."""
    if not problem.candidates:
        return "no recipe fits"
    cheapest = cheapest_selection(problem)
    if cheapest.selection is None:
        return "unknown"
    if problem.cost(cheapest.selection) <= problem.budget_cents:
        return "missed by both"
    return "budget too small" if cheapest.is_proven else "unknown"


def with_second_try(
    problem: Problem, solve: Callable[[Problem], Selection | None]
) -> tuple[Selection | None, bool]:
    """Like the app: if nothing fits, try again with no limit on repeating a recipe."""
    if selection := solve(problem):
        return selection, False
    selection = solve(replace(problem, most_repeats=problem.meals))
    return selection, selection is not None


def timed(problem: Problem, solve: Callable[[Problem], Selection | None]) -> Outcome:
    if not problem.candidates:
        return Outcome(found=False, seconds=0)
    started = time.perf_counter()
    selection, extra_repeats = with_second_try(problem, solve)
    return outcome(problem, selection, time.perf_counter() - started, extra_repeats)


def compare(scenario: Scenario) -> Row:
    problem = problem_for(scenario)
    quick = timed(problem, greedy)
    best = timed(problem, lambda attempt: optimize(attempt, hint=greedy(attempt)))
    return Row(
        scenario=scenario,
        recipes_allowed=len(problem.candidates),
        greedy=quick,
        optimizer=best,
        why_no_plan=None if quick.found or best.found else why_no_plan(problem),
    )


def percentile_95(values: Sequence[float]) -> float:
    return statistics.quantiles(values, n=20, method="inclusive")[-1]


def summarize(rows: Sequence[Row]) -> dict[str, object]:
    def method(pick: Callable[[Row], Outcome]) -> dict[str, object]:
        outcomes = [pick(row) for row in rows]
        seconds = [item.seconds for item in outcomes]
        return {
            "found_a_plan": sum(item.found for item in outcomes),
            "hit_every_nutrition_target": sum(item.hit_nutrition for item in outcomes),
            "hit_protein": sum(item.hit_protein for item in outcomes),
            "hit_variety": sum(item.hit_variety for item in outcomes),
            "needed_extra_repeats": sum(item.extra_repeats for item in outcomes),
            "median_ms": round(statistics.median(seconds) * 1000),
            "p95_ms": round(percentile_95(seconds) * 1000),
        }

    def cost_per_meal(chosen: Sequence[Row]) -> dict[str, object]:
        def average(pick: Callable[[Row], Outcome]) -> float | None:
            cents = [(pick(row).cost_cents or 0) / row.scenario.meals for row in chosen]
            return round(statistics.mean(cents), 1) if cents else None

        return {
            "scenarios": len(chosen),
            "greedy_cents": average(lambda row: row.greedy),
            "optimizer_cents": average(lambda row: row.optimizer),
        }

    both = [row for row in rows if row.greedy.found and row.optimizer.found]
    same_nutrition = [r for r in both if r.greedy.hit_nutrition and r.optimizer.hit_nutrition]
    same_everything = [
        r for r in same_nutrition if r.greedy.hit_variety and r.optimizer.hit_variety
    ]
    reasons = [row.why_no_plan for row in rows if row.why_no_plan]
    return {
        "scenarios": len(rows),
        "solved_by_either": sum(row.greedy.found or row.optimizer.found for row in rows),
        "no_plan_reasons": {reason: reasons.count(reason) for reason in sorted(set(reasons))},
        "greedy": method(lambda row: row.greedy),
        "optimizer": method(lambda row: row.optimizer),
        "both_found_a_plan": len(both),
        "optimizer_scored_higher": sum(r.optimizer.score > r.greedy.score for r in both),
        "same_score": sum(r.optimizer.score == r.greedy.score for r in both),
        "greedy_scored_higher": sum(r.optimizer.score < r.greedy.score for r in both),
        "greedy_scored_higher_under_the_same_repeat_limit": sum(
            r.optimizer.score < r.greedy.score
            for r in both
            if r.greedy.extra_repeats == r.optimizer.extra_repeats
        ),
        "cost_per_meal_when_both_hit_nutrition": cost_per_meal(same_nutrition),
        "cost_per_meal_when_both_hit_nutrition_and_variety": cost_per_meal(same_everything),
    }


def save_rows(rows: Sequence[Row]) -> None:
    def flat(row: Row) -> dict[str, object]:
        columns = {**asdict(row.scenario), "recipes_allowed": row.recipes_allowed}
        for name, item in (("greedy", row.greedy), ("optimizer", row.optimizer)):
            columns |= {f"{name}_{key}": value for key, value in asdict(item).items()}
            columns[f"{name}_seconds"] = round(item.seconds, 4)
        return columns | {"why_no_plan": row.why_no_plan}

    with ROWS.open("w", newline="") as file:
        writer = csv.DictWriter(file, flat(rows[0]).keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(map(flat, rows))


def main(only: int | None, save: bool) -> None:
    rows = [compare(scenario) for scenario in scenarios(only or COUNT)]
    results = {
        "date": date.today().isoformat(),
        "command": "uv run python -m benchmarks.run --save",
        "computer": f"{platform.system()} {platform.machine()}, {WORKERS} solver threads",
        "time_limit_seconds": TIME_LIMIT_SECONDS,
        "prices": "public US government averages",
        "recipes_in_library": len(LIBRARY.recipes),
        "seed": SEED,
        **summarize(rows),
    }
    print(json.dumps(results, indent=2))
    if save:
        RESULTS.write_text(json.dumps(results, indent=2) + "\n")
        save_rows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=int, help="run just the first few scenarios")
    parser.add_argument("--save", action="store_true", help="write results.json and scenarios.csv")
    arguments = parser.parse_args()
    if arguments.save and arguments.only:
        parser.error("--save needs every scenario")
    main(arguments.only, arguments.save)
