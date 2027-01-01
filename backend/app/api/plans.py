import asyncio
import logging
from dataclasses import replace
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request

from app.ai.client import AIUnavailableError
from app.ai.gap_recipes import GapRecipes, needs_gap_recipes
from app.api.ai import gap_recipes
from app.api.library import library, nutrition
from app.api.limits import daily_plans, per_caller
from app.api.stores import kroger_adapter
from app.config import Settings
from app.db.library import Library
from app.db.plans import PlanStore
from app.models.library import Equipment, Recipe, Skill
from app.models.plans import PlanMethod, PlanRequest, PlanResponse, SavedPlan
from app.models.stores import PricedProduct, StoreName
from app.optimizer.checker import require_valid
from app.optimizer.exact import cheapest_selection
from app.optimizer.filters import ingredients_to_price, recipes_for
from app.optimizer.planner import find_plan
from app.optimizer.present import present
from app.optimizer.problem import build_problem
from app.stores.base import StoreAdapter, StoreUnavailableError
from app.stores.estimated import EstimatedAdapter

logger = logging.getLogger(__name__)
router = APIRouter()

NOTHING_FITS = "No recipes fit those choices. Try more time, more equipment or fewer limits."
CHANGED_PLAN = "This plan can't be rebuilt, because a recipe or ingredient is no longer available."


def plan_store() -> PlanStore:
    return PlanStore(Settings().database_url)


def adapter_for(store: StoreName, request: Request) -> StoreAdapter:
    return kroger_adapter(request) if store is StoreName.KROGER else EstimatedAdapter(store)


async def prices_for(
    adapter: StoreAdapter, request: PlanRequest, recipes: Library
) -> list[PricedProduct]:
    slugs = ingredients_to_price(recipes_for(request, recipes), recipes)
    try:
        return await adapter.get_prices(
            request.location_id or "", [recipes.ingredients[slug] for slug in slugs]
        )
    except StoreUnavailableError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


def require_known_foods(request: PlanRequest) -> None:
    unknown = (request.liked | request.disliked) - library().ingredients.keys()
    unknown |= request.cuisines - {recipe.cuisine for recipe in library().recipes}
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown: {', '.join(sorted(unknown))}")


def try_to_save(
    store: PlanStore, request: PlanRequest, recipes: dict[str, int], drafts: list[Recipe]
) -> UUID | None:
    saved = SavedPlan(
        store=request.store,
        location_id=request.location_id,
        budget_cents=request.budget_cents,
        meals=request.meals,
        variety=request.variety,
        diets=request.diets,
        allergies=request.allergies,
        recipes=recipes,
        gap_recipes=tuple(item for item in drafts if item.slug in recipes),
    )
    try:
        return store.save(saved)
    except psycopg.Error as error:
        logger.warning("Plan not saved: %s", type(error).__name__)
        return None


async def drafts_for(request: PlanRequest, maker: GapRecipes | None) -> list[Recipe]:
    if (
        maker is None
        or not request.adult_confirmed
        or not needs_gap_recipes(recipes_for(request, library()))
    ):
        return []
    try:
        return await maker.create(request)
    except AIUnavailableError as error:
        logger.warning("Planning without AI recipes: %s", error)
        return []


@router.post("/plans", dependencies=[Depends(per_caller("plan", 10)), Depends(daily_plans)])
async def create_plan(
    request: PlanRequest,
    http_request: Request,
    store: Annotated[PlanStore, Depends(plan_store)],
    maker: Annotated[GapRecipes | None, Depends(gap_recipes)],
) -> PlanResponse:
    require_known_foods(request)
    adapter = adapter_for(request.store, http_request)
    drafts = await drafts_for(request, maker)
    recipes = replace(library(), recipes=[*library().recipes, *drafts])
    products = await prices_for(adapter, request, recipes)
    problem = build_problem(request, recipes, nutrition(), products)
    result = await asyncio.to_thread(find_plan, problem)

    if result.selection is None or result.method is None:
        smallest = result.smallest_budget_cents
        return PlanResponse(
            plan=None,
            smallest_budget_cents=smallest,
            message=f"The smallest budget that works is ${smallest / 100:.2f}."
            if smallest
            else NOTHING_FITS,
        )

    plan_id = await asyncio.to_thread(
        try_to_save, store, request, dict(result.selection.meals), drafts
    )
    return PlanResponse(
        plan=present(
            problem,
            result.selection,
            store=adapter,
            method=result.method,
            plan_id=plan_id,
            budget_cents=request.budget_cents,
        )
    )


@router.get(
    "/plans/{plan_id}",
    dependencies=[Depends(per_caller("open-plan", 20)), Depends(daily_plans)],
)
async def shared_plan(
    plan_id: UUID,
    http_request: Request,
    store: Annotated[PlanStore, Depends(plan_store)],
) -> PlanResponse:
    try:
        saved = await asyncio.to_thread(store.load, plan_id)
    except psycopg.Error as error:
        raise HTTPException(status_code=503, detail="Saved plans aren't available.") from error
    if saved is None:
        raise HTTPException(status_code=404, detail="That plan doesn't exist.")

    request = PlanRequest(
        **saved.model_dump(exclude={"recipes", "gap_recipes"}),
        equipment=frozenset(Equipment),
        skill=list(Skill)[-1],
    )
    full = library()
    chosen = Library(
        full.ingredients,
        [item for item in [*full.recipes, *saved.gap_recipes] if item.slug in saved.recipes],
    )
    adapter = adapter_for(saved.store, http_request)
    products = await prices_for(adapter, request, chosen)
    problem = build_problem(request, chosen, nutrition(), products)
    if (
        sum(saved.recipes.values()) != saved.meals
        or problem.candidate.keys() != saved.recipes.keys()
    ):
        raise HTTPException(status_code=409, detail=CHANGED_PLAN)
    selection = (await asyncio.to_thread(cheapest_selection, problem, saved.recipes)).selection
    if selection is None:
        raise HTTPException(status_code=409, detail=CHANGED_PLAN)

    over = problem.cost(selection) - saved.budget_cents
    require_valid(
        replace(problem, budget_cents=max(saved.budget_cents, problem.cost(selection))), selection
    )
    return PlanResponse(
        plan=present(
            problem,
            selection,
            store=adapter,
            method=PlanMethod.SAVED,
            plan_id=plan_id,
            budget_cents=saved.budget_cents,
            extra_notices=(f"Prices changed. This is now ${over / 100:.2f} over the budget.",)
            if over > 0
            else (),
        )
    )
