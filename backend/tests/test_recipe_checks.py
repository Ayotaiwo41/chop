import pytest
from factories import make_request

from app.db.library import read_library, read_nutrition
from app.models.library import Allergen, Diet, Equipment, Recipe, RecipeIngredient
from app.nutrition.recipe_checks import problems_with_draft

LIBRARY = read_library()
NUTRITION = read_nutrition()
GOOD = next(recipe for recipe in LIBRARY.recipes if recipe.slug == "chicken-burrito-bowl")


def found(recipe: Recipe, **changes: object) -> str:
    return " | ".join(problems_with_draft(recipe, make_request(**changes), LIBRARY, NUTRITION))


def changed(**changes: object) -> Recipe:
    return GOOD.model_copy(update=changes)


def with_grams(slug: str, grams: int) -> Recipe:
    return changed(ingredients=(*GOOD.ingredients, RecipeIngredient(slug=slug, grams=grams)))


@pytest.mark.parametrize("recipe", LIBRARY.recipes, ids=lambda recipe: recipe.slug)
def test_every_library_recipe_passes_the_draft_checks(recipe: Recipe) -> None:
    assert found(recipe) == ""


def test_invented_ingredients_are_rejected() -> None:
    assert "dragonfruit" in found(with_grams("dragonfruit", 50))


@pytest.mark.parametrize("allergen", [Allergen.PEANUTS, Allergen.SESAME, Allergen.SHELLFISH])
def test_an_allergen_in_the_ingredients_is_rejected(allergen: Allergen) -> None:
    slug = next(s for s, i in LIBRARY.ingredients.items() if allergen in (i.allergens or ()))

    assert "allergies or diet" in found(with_grams(slug, 10), allergies={allergen})


def test_an_allergen_only_in_the_text_is_rejected() -> None:
    assert "peanuts" in found(changed(steps=(*GOOD.steps, "Top with crushed peanuts.")))
    assert "sesame" in found(changed(tip="A little tahini is great here."))


def test_missing_safe_temperature_is_rejected() -> None:
    assert "165°F" in found(changed(steps=("Cook the chicken until it looks done.",)))


@pytest.mark.parametrize(
    ("recipe", "changes", "message"),
    [
        (GOOD, {"max_minutes": 10}, "minutes"),
        (GOOD, {"equipment": {Equipment.MICROWAVE}}, "stovetop"),
        (GOOD, {"diets": {Diet.VEGAN}}, "allergies or diet"),
        (GOOD, {"disliked": {GOOD.ingredients[0].slug}}, "dislike"),
        (with_grams("cinnamon", 40), {}, "cinnamon"),
        (changed(steps=(*GOOD.steps, "Finish in the air fryer.")), {}, "air fryer"),
        (changed(ingredients=(RecipeIngredient(slug="spinach", grams=50),)), {}, "calories"),
    ],
)
def test_other_rules(recipe: Recipe, changes: dict[str, object], message: str) -> None:
    assert message in found(recipe, **changes)
