import random
from dataclasses import dataclass
from itertools import product

from app.models.library import Allergen, Diet, Equipment, Skill
from app.models.plans import DailyTargets, PlanRequest, Variety
from app.models.stores import StoreName
from app.models.targets import Goal, TargetsRequest
from app.nutrition.targets import calculate_targets

SEED = 2027
COUNT = 200
MEALS_PER_DAY = 3

BUDGETS_CENTS = (2000, 3500, 5000, 7500, 10000)
MEALS = (5, 7, 10, 14, 21)
FOOD_RULES: dict[str, dict[str, set[Diet] | set[Allergen]]] = {
    "none": {},
    "vegetarian": {"diets": {Diet.VEGETARIAN}},
    "halal": {"diets": {Diet.HALAL}},
    "no milk": {"allergies": {Allergen.MILK}},
    "no peanuts or tree nuts": {"allergies": {Allergen.PEANUTS, Allergen.TREE_NUTS}},
}
KITCHENS = {
    "full": set(Equipment),
    "stovetop and microwave": {Equipment.STOVETOP, Equipment.MICROWAVE},
}


@dataclass(frozen=True)
class Scenario:
    budget_cents: int
    meals: int
    goal: Goal
    variety: Variety
    food_rule: str
    kitchen: str

    def request(self) -> PlanRequest:
        targets = calculate_targets(TargetsRequest(goal=self.goal, meals_per_day=MEALS_PER_DAY))
        assert targets.daily
        return PlanRequest(
            store=StoreName.ALDI,
            budget_cents=self.budget_cents,
            meals=self.meals,
            meals_per_day=MEALS_PER_DAY,
            variety=self.variety,
            targets=DailyTargets(**targets.daily.model_dump()),
            equipment=KITCHENS[self.kitchen],
            skill=Skill.CONFIDENT,
            **FOOD_RULES[self.food_rule],
        )


def scenarios(count: int = COUNT) -> list[Scenario]:
    every_mix = product(BUDGETS_CENTS, MEALS, Goal, Variety, FOOD_RULES, KITCHENS)
    drawn = random.Random(SEED).sample(list(every_mix), COUNT)
    return [Scenario(*mix) for mix in drawn[:count]]
