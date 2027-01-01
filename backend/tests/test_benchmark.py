from app.models.plans import Variety
from app.models.targets import Goal
from benchmarks.run import Outcome, Row, summarize
from benchmarks.scenarios import COUNT, scenarios


def row(greedy: Outcome, optimizer: Outcome, why: str | None = None) -> Row:
    return Row(scenarios(1)[0], 10, greedy, optimizer, why)


def plan(cost: int, score: int, seconds: float = 1, **hits: bool) -> Outcome:
    return Outcome(True, seconds, cost, score, **hits)


NOTHING = Outcome(found=False, seconds=0.5)


def test_scenarios_are_the_same_every_time_and_never_repeat() -> None:
    drawn = scenarios()
    assert drawn == scenarios()
    assert len(set(drawn)) == COUNT == 200
    assert {item.goal for item in drawn} == set(Goal)
    assert {item.variety for item in drawn} == set(Variety)


def test_summary_counts_failures_and_compares_like_with_like() -> None:
    hits = {"hit_nutrition": True, "hit_protein": True}
    meals = scenarios(1)[0].meals
    found = summarize(
        [
            row(plan(200 * meals, 5, **hits), plan(150 * meals, 9, **hits, hit_variety=True)),
            row(plan(900 * meals, 7), plan(100 * meals, 7, **hits)),
            row(plan(100 * meals, 8, extra_repeats=True), plan(300 * meals, 1)),
            row(NOTHING, plan(300 * meals, 1)),
            row(NOTHING, NOTHING, "budget too small"),
        ]
    )
    assert found["solved_by_either"] == 4
    assert found["no_plan_reasons"] == {"budget too small": 1}
    assert found["greedy"]["found_a_plan"] == 3
    assert found["optimizer"]["hit_protein"] == 2
    assert (found["optimizer_scored_higher"], found["same_score"]) == (1, 1)
    assert found["greedy_scored_higher"] == 1
    assert found["greedy_scored_higher_under_the_same_repeat_limit"] == 0
    assert found["cost_per_meal_when_both_hit_nutrition"] == {
        "scenarios": 1,
        "greedy_cents": 200,
        "optimizer_cents": 150,
    }
    assert found["cost_per_meal_when_both_hit_nutrition_and_variety"]["scenarios"] == 0
