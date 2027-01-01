import random
from dataclasses import replace

import pytest
from factories import SMALL_LIBRARY, SMALL_NUTRITION, SMALL_PRODUCTS, make_product, make_request

from app.models.library import Allergen
from app.models.plans import Variety
from app.optimizer.checker import problems_with
from app.optimizer.exact import PlanModel, optimize
from app.optimizer.greedy import greedy
from app.optimizer.planner import find_plan
from app.optimizer.problem import Problem, Selection, build_problem, repeat_limit, variety_target


def problem(**changes: object) -> Problem:
    return build_problem(make_request(**changes), SMALL_LIBRARY, SMALL_NUTRITION, SMALL_PRODUCTS)


def targets(protein_g: int, kcal: int = 1800) -> dict[str, int]:
    return {"kcal": kcal, "protein_g": protein_g}


@pytest.mark.parametrize(
    ("variety", "meals", "expected"),
    [
        (Variety.MEAL_PREP, 10, 3),
        (Variety.BALANCED, 10, 5),
        (Variety.MAX, 10, 10),
        (Variety.BALANCED, 1, 1),
    ],
)
def test_variety_targets(variety: Variety, meals: int, expected: int) -> None:
    assert variety_target(variety, meals) == expected


@pytest.mark.parametrize("seed", range(12))
def test_every_plan_passes_the_checker(seed: int) -> None:
    rng = random.Random(seed)
    case = problem(
        meals=rng.randint(1, 14),
        budget_cents=rng.randint(300, 6000),
        variety=rng.choice(list(Variety)),
        allergies=set(rng.sample(list(Allergen), rng.randint(0, 2))),
        targets=targets(rng.randint(30, 150)),
    )
    result = find_plan(case)

    if result.selection:
        assert problems_with(case, result.selection) == []
    else:
        assert result.smallest_budget_cents > case.budget_cents


def test_solver_is_at_least_as_good_as_greedy() -> None:
    case = problem(meals=8, targets=targets(90))

    assert case.score(optimize(case, hint=greedy(case))) >= case.score(greedy(case))


def test_solver_objective_equals_the_shared_score() -> None:
    case = problem(meals=7, targets=targets(120), liked={"beef"})
    plan = PlanModel(case)
    plan.maximize_score()
    selection, is_proven = plan.solve()

    assert is_proven
    assert plan.objective == case.score(selection)


def test_smallest_budget_really_works_and_one_cent_less_does_not() -> None:
    smallest = find_plan(problem(budget_cents=1)).smallest_budget_cents

    assert find_plan(problem(budget_cents=smallest)).selection
    assert find_plan(problem(budget_cents=smallest - 1)).selection is None


def test_variety_gives_before_protein() -> None:
    case = problem(meals=4, variety=Variety.MAX, budget_cents=1300, targets=targets(135, 1500))
    selection = find_plan(case).selection

    assert selection.meals.get("beef-rice", 0) >= 2
    assert len(selection.meals) < 4


def test_liked_foods_are_preferred() -> None:
    plain = find_plan(problem(meals=4, variety=Variety.MEAL_PREP)).selection
    liked = find_plan(problem(meals=4, variety=Variety.MEAL_PREP, liked={"beans"})).selection

    assert "rice-and-beans" not in plain.meals
    assert "rice-and-beans" in liked.meals


def test_one_recipe_cannot_take_over() -> None:
    case = problem(meals=8, variety=Variety.BALANCED, targets=targets(150))

    assert max(find_plan(case).selection.meals.values()) <= case.most_repeats == 4
    assert max(greedy(case).meals.values()) <= 4


def test_repeat_limit_gives_way_before_the_budget_does() -> None:
    smallest = find_plan(problem(meals=8, budget_cents=1)).smallest_budget_cents
    case = problem(meals=8, budget_cents=smallest)

    assert problems_with(case, find_plan(case).selection) == []


def test_few_recipes_can_still_fill_every_meal() -> None:
    assert repeat_limit(meals=10, target=10, recipes=2) == 5
    assert repeat_limit(meals=10, target=5, recipes=40) == 4


def test_no_recipes_means_no_plan_and_no_budget() -> None:
    result = find_plan(problem(max_minutes=5))

    assert result.selection is None
    assert result.smallest_budget_cents is None


def test_packages_are_shared_between_recipes() -> None:
    case = problem(meals=6, variety=Variety.MEAL_PREP)
    selection = find_plan(case).selection

    assert case.cost(selection) <= 320


GOOD = Selection(
    meals={"rice-and-beans": 4}, packages={("rice", "rice-450"): 1, ("beans", "beans-450"): 1}
)


def test_checker_accepts_a_good_plan() -> None:
    assert problems_with(problem(variety=Variety.BALANCED), GOOD) == []


@pytest.mark.parametrize(
    ("broken", "changes", "message"),
    [
        (GOOD, {"budget_cents": 200}, "budget"),
        (GOOD, {"meals": 5}, "meals"),
        (replace(GOOD, packages={("rice", "rice-450"): 1}), {}, "beans"),
        (replace(GOOD, meals={"peanut-rice": 4}), {"allergies": {Allergen.PEANUTS}}, "peanut"),
        (replace(GOOD, meals={"rice-and-beans": 5, "stock-rice": -1}), {}, "stock-rice"),
        (replace(GOOD, packages={**GOOD.packages, ("rice", "nope"): 1}), {}, "nope"),
    ],
)
def test_checker_catches(broken: Selection, changes: dict[str, object], message: str) -> None:
    assert any(message in found for found in problems_with(problem(**changes), broken))


def test_checker_does_not_trust_the_filter() -> None:
    case = problem()
    unsafe = replace(case, allergies=frozenset({Allergen.PEANUTS}))
    selection = Selection(
        meals={"peanut-rice": 4},
        packages={("rice", "rice-450"): 1, ("peanut-butter", "peanut-butter-450"): 1},
    )

    assert problems_with(case, selection) == []
    assert any("peanuts" in found for found in problems_with(unsafe, selection))


def test_checker_rejects_a_product_that_declares_the_allergen() -> None:
    sesame = frozenset({Allergen.SESAME})
    case = problem()
    product = make_product("rice", 450, 100, "sesame-rice", declared_allergens=sesame)
    case = replace(case, products=(*case.products, product), allergies=sesame)
    selection = Selection(
        meals={"rice-and-beans": 4},
        packages={("rice", "sesame-rice"): 1, ("beans", "beans-450"): 1},
    )

    assert any("sesame" in found for found in problems_with(case, selection))
