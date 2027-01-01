import logging
from collections.abc import Callable
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import current_user
from app.api.library import library, nutrition
from app.api.limits import per_caller
from app.config import Settings
from app.db.accounts import AccountStore
from app.models.accounts import SavedThings
from app.models.plans import PlannedRecipe
from app.nutrition.macros import calculate_macros

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/me", dependencies=[Depends(per_caller("account", 120))])

User = Annotated[UUID, Depends(current_user)]


def account_store() -> AccountStore:
    return AccountStore(Settings().database_url)


Store = Annotated[AccountStore, Depends(account_store)]


def run[Result](action: Callable[[], Result]) -> Result:
    try:
        return action()
    except psycopg.errors.ForeignKeyViolation as error:
        raise HTTPException(401, detail="That account was deleted. Sign in again.") from error
    except psycopg.Error as error:
        logger.warning("Account request failed: %s", type(error).__name__)
        raise HTTPException(503, detail="Saved things aren't available right now.") from error


def as_card(slug: str) -> PlannedRecipe | None:
    recipe = next((item for item in library().recipes if item.slug == slug), None)
    if recipe is None:
        return None
    per_100g = {name: facts.per_100g for name, facts in nutrition().items()}
    return PlannedRecipe(
        recipe=recipe, meals=1, macros_per_meal=calculate_macros(recipe.ingredients, per_100g)
    )


@router.get("/saved")
def saved(user: User, store: Store) -> SavedThings:
    cards = [as_card(slug) for slug in run(lambda: store.favorites(user))]
    return SavedThings(
        plans=tuple(run(lambda: store.plans(user))),
        favorites=tuple(card for card in cards if card),
    )


@router.put("/plans/{plan_id}", status_code=204)
def save_plan(plan_id: UUID, user: User, store: Store) -> None:
    if not run(lambda: store.save_plan(user, plan_id)):
        raise HTTPException(404, detail="That plan doesn't exist.")


@router.delete("/plans/{plan_id}", status_code=204)
def forget_plan(plan_id: UUID, user: User, store: Store) -> None:
    run(lambda: store.forget_plan(user, plan_id))


@router.put("/recipes/{slug}", status_code=204)
def add_favorite(slug: str, user: User, store: Store) -> None:
    if not run(lambda: store.add_favorite(user, slug)):
        raise HTTPException(404, detail="That recipe isn't in the library.")


@router.delete("/recipes/{slug}", status_code=204)
def remove_favorite(slug: str, user: User, store: Store) -> None:
    run(lambda: store.remove_favorite(user, slug))


@router.delete("", status_code=204)
def delete_account(user: User, store: Store) -> None:
    run(lambda: store.delete_account(user))
