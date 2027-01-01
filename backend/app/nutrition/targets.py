import math

from app.models.targets import (
    BodyStats,
    Goal,
    NutritionTargets,
    Sex,
    TargetsRequest,
    TargetsResponse,
)
from app.nutrition import defaults


def maintenance_kcal(body: BodyStats) -> float:
    resting = (
        10 * body.weight_kg
        + 6.25 * body.height_cm
        - 5 * body.age
        + defaults.RESTING_OFFSET[body.sex]
    )
    return resting * defaults.ACTIVITY_FACTOR[body.activity]


def is_underweight(body: BodyStats) -> bool:
    return body.weight_kg / (body.height_cm / 100) ** 2 < defaults.UNDERWEIGHT_BMI


def per_meal(daily: NutritionTargets, meals_per_day: int) -> NutritionTargets:
    return NutritionTargets(
        **{
            name: None if value is None else round(value / meals_per_day)
            for name, value in daily.model_dump().items()
        }
    )


def calculate_targets(request: TargetsRequest) -> TargetsResponse:
    body = request.body
    goal = request.goal

    if request.pregnant_or_breastfeeding:
        return skipped(goal, "Ask a doctor or dietitian what to aim for during this time.")
    if body and body.age < defaults.ADULT_AGE:
        return skipped(goal, "The calculator is only for ages 18 and up.")

    notices: list[str] = []
    maintenance = maintenance_kcal(body) if body else defaults.TYPICAL_KCAL
    weight = body.weight_kg if body else defaults.TYPICAL_WEIGHT_KG
    floor = defaults.CALORIE_FLOOR[body.sex if body else Sex.UNSPECIFIED]

    if body is None:
        notices.append(f"Based on a typical {defaults.TYPICAL_KCAL:,}-calorie day.")
    elif is_underweight(body):
        floor = max(floor, round(maintenance))
        if goal is Goal.CUT:
            goal = Goal.MAINTAIN
            notices.append("Your BMI is under 18.5, so Chop uses maintenance instead of a cut.")

    wanted = request.kcal_override or round(maintenance * defaults.CALORIE_FACTOR.get(goal, 1))
    if wanted < floor:
        notices.append(f"Raised to {floor:,} calories a day, the lowest Chop will plan for you.")
    kcal = max(wanted, floor)

    daily = NutritionTargets(
        kcal=kcal,
        protein_g=request.protein_override_g or round(weight * defaults.PROTEIN_G_PER_KG[goal]),
        fiber_g=math.ceil(kcal * defaults.FIBER_G_PER_1000_KCAL / 1000)
        if goal is Goal.HIGH_FIBER
        else None,
        sodium_mg=defaults.LOWER_SODIUM_MG if goal is Goal.LOWER_SODIUM else None,
    )
    return TargetsResponse(
        goal=goal,
        daily=daily,
        per_meal=per_meal(daily, request.meals_per_day),
        notices=tuple(notices),
        disclaimer=defaults.DISCLAIMER,
    )


def skipped(goal: Goal, notice: str) -> TargetsResponse:
    return TargetsResponse(
        goal=Goal.MAINTAIN if goal is Goal.CUT else goal,
        daily=None,
        per_meal=None,
        notices=(notice,),
        disclaimer=defaults.DISCLAIMER,
    )
