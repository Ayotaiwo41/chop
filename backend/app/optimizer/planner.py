from dataclasses import dataclass, replace

from app.models.plans import PlanMethod
from app.optimizer.checker import require_valid
from app.optimizer.exact import cheapest_selection, optimize
from app.optimizer.greedy import greedy
from app.optimizer.problem import Problem, Selection


@dataclass(frozen=True)
class PlanResult:
    selection: Selection | None = None
    method: PlanMethod | None = None
    smallest_budget_cents: int | None = None


def both_ways(problem: Problem) -> dict[PlanMethod, Selection]:
    quick = greedy(problem)
    found = {PlanMethod.OPTIMIZER: optimize(problem, hint=quick), PlanMethod.GREEDY: quick}
    return {method: selection for method, selection in found.items() if selection}


def find_plan(problem: Problem) -> PlanResult:
    if not problem.candidates:
        return PlanResult()

    plans = both_ways(problem) or both_ways(replace(problem, most_repeats=problem.meals))
    if not plans:
        cheapest = cheapest_selection(problem).selection
        if cheapest is None:
            return PlanResult()
        if problem.cost(cheapest) > problem.budget_cents:
            return PlanResult(smallest_budget_cents=problem.cost(cheapest))
        plans[PlanMethod.OPTIMIZER] = cheapest

    for selection in plans.values():
        require_valid(problem, selection)
    method = max(plans, key=lambda name: problem.score(plans[name]))
    return PlanResult(plans[method], method)
