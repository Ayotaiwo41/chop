from fastapi import APIRouter

from app.api.library import library
from app.models.library import Allergen, Diet, StrictModel, Tab

router = APIRouter()


class Tile(StrictModel):
    slug: str
    name: str
    tab: Tab
    allergens: tuple[Allergen, ...] | None
    diets: tuple[Diet, ...]


class Tiles(StrictModel):
    ingredients: tuple[Tile, ...]
    cuisines: tuple[str, ...]


@router.get("/ingredients")
def ingredients() -> Tiles:
    recipes = library().recipes
    used = {item.slug for recipe in recipes for item in recipe.ingredients}
    return Tiles(
        ingredients=tuple(
            Tile(
                slug=item.slug,
                name=item.name,
                tab=item.tab,
                allergens=None if item.allergens is None else tuple(sorted(item.allergens)),
                diets=tuple(sorted(item.diets)),
            )
            for item in library().ingredients.values()
            if item.slug in used and not item.is_pantry
        ),
        cuisines=tuple(sorted({recipe.cuisine for recipe in recipes})),
    )
