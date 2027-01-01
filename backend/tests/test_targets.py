import pytest
from pydantic import ValidationError

from app.models.targets import Activity, BodyStats, Goal, Sex, TargetsRequest
from app.nutrition.targets import calculate_targets


def body(**changes: object) -> BodyStats:
    stats = {
        "sex": Sex.MAN,
        "age": 30,
        "height_cm": 180,
        "weight_kg": 80,
        "activity": Activity.MODERATE,
    }
    return BodyStats.model_validate(stats | changes)


def request(**changes: object) -> TargetsRequest:
    return TargetsRequest.model_validate({"goal": Goal.MAINTAIN, "body": body()} | changes)


@pytest.mark.parametrize(
    ("sex", "expected"), [(Sex.MAN, 2759), (Sex.WOMAN, 2502), (Sex.UNSPECIFIED, 2630)]
)
def test_maintenance_matches_a_hand_calculation(sex: Sex, expected: int) -> None:
    assert calculate_targets(request(body=body(sex=sex))).daily.kcal == expected


@pytest.mark.parametrize(
    ("goal", "kcal", "protein"),
    [(Goal.CUT, 2345, 144), (Goal.MAINTAIN, 2759, 96), (Goal.BULK, 3035, 128)],
)
def test_goals_change_calories_and_protein(goal: Goal, kcal: int, protein: int) -> None:
    daily = calculate_targets(request(goal=goal)).daily

    assert (daily.kcal, daily.protein_g) == (kcal, protein)


@pytest.mark.parametrize(
    ("sex", "floor"), [(Sex.WOMAN, 1200), (Sex.MAN, 1500), (Sex.UNSPECIFIED, 1500)]
)
@pytest.mark.parametrize("override", [None, 800])
def test_calorie_floor_applies_to_formula_and_override(
    sex: Sex, floor: int, override: int | None
) -> None:
    small = body(sex=sex, age=80, height_cm=150, weight_kg=45, activity=Activity.SEDENTARY)
    result = calculate_targets(request(goal=Goal.CUT, body=small, kcal_override=override))

    assert result.daily.kcal == floor
    assert any("lowest" in notice for notice in result.notices)


def test_floor_applies_without_body_stats() -> None:
    assert calculate_targets(request(body=None, kcal_override=900)).daily.kcal == 1500


@pytest.mark.parametrize("override", [None, 1300])
def test_underweight_never_goes_below_maintenance(override: int | None) -> None:
    thin = body(height_cm=180, weight_kg=55)
    maintenance = calculate_targets(request(body=thin)).daily.kcal
    result = calculate_targets(request(goal=Goal.CUT, body=thin, kcal_override=override))

    assert result.goal is Goal.MAINTAIN
    assert result.daily.kcal == maintenance


@pytest.mark.parametrize("changes", [{"body": body(age=17)}, {"pregnant_or_breastfeeding": True}])
def test_calculator_is_skipped_when_it_is_not_safe(changes: dict[str, object]) -> None:
    result = calculate_targets(request(goal=Goal.CUT, kcal_override=1500, **changes))

    assert result.daily is None
    assert result.per_meal is None
    assert result.goal is Goal.MAINTAIN
    assert result.notices


def test_fiber_and_sodium_goals_add_a_target() -> None:
    fiber = calculate_targets(request(goal=Goal.HIGH_FIBER)).daily
    sodium = calculate_targets(request(goal=Goal.LOWER_SODIUM)).daily

    assert fiber.fiber_g == 39
    assert sodium.sodium_mg == 2300


def test_meal_target_is_the_day_divided_by_meals() -> None:
    result = calculate_targets(request(meals_per_day=4))

    assert result.per_meal.kcal == round(result.daily.kcal / 4)


def test_disclaimer_is_always_there() -> None:
    assert calculate_targets(request()).disclaimer == "Estimates, not medical advice"


def test_impossible_stats_are_rejected() -> None:
    with pytest.raises(ValidationError):
        body(weight_kg=0)
