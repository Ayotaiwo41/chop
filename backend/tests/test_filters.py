import pytest
from factories import SMALL_LIBRARY, SMALL_PRODUCTS, make_product, make_request

from app.models.library import Allergen, Diet, Equipment, Recipe, Skill
from app.optimizer.filters import recipes_for, safe_products, with_available_products


def allowed(**changes: object) -> set[str]:
    return {recipe.slug for recipe in recipes_for(make_request(**changes), SMALL_LIBRARY)}


def stocked(products: list, **changes: object) -> dict[str, Recipe]:
    request = make_request(**changes)
    recipes = recipes_for(request, SMALL_LIBRARY)
    found = with_available_products(request, recipes, products, SMALL_LIBRARY)
    return {recipe.slug: recipe for recipe in found}


@pytest.mark.parametrize("allergen", list(Allergen))
def test_unknown_allergens_are_unsafe_for_every_allergy(allergen: Allergen) -> None:
    assert "mystery-rice" not in allowed(allergies={allergen})


def test_allergen_is_removed() -> None:
    assert "peanut-rice" not in allowed(allergies={Allergen.PEANUTS})
    assert "peanut-rice" in allowed()


def test_pantry_items_go_through_the_allergen_filter() -> None:
    assert "stock-rice" not in allowed(allergies={Allergen.SOY})


def test_diet_removes_recipes() -> None:
    assert "beef-rice" not in allowed(diets={Diet.VEGAN})


def test_disliked_foods_time_equipment_and_skill() -> None:
    assert "rice-and-beans" not in allowed(disliked={"beans"})
    assert allowed(max_minutes=19) == set()
    assert allowed(equipment={Equipment.MICROWAVE}) == set()
    assert allowed(skill=Skill.BEGINNER) == {recipe.slug for recipe in SMALL_LIBRARY.recipes}


def test_products_with_a_declared_allergen_are_removed() -> None:
    declared = make_product("rice", 900, 100, declared_allergens=frozenset({Allergen.SESAME}))

    assert safe_products([declared], frozenset({Allergen.SESAME})) == []
    assert safe_products([declared], frozenset({Allergen.MILK})) == [declared]


def test_missing_ingredient_uses_its_substitute() -> None:
    recipe = stocked(SMALL_PRODUCTS)["pepper-rice"]

    assert {item.slug for item in recipe.ingredients} == {"rice", "pepper"}


def test_recipe_is_dropped_without_a_product_or_substitute() -> None:
    products = [item for item in SMALL_PRODUCTS if item.ingredient not in {"pepper", "beans"}]

    assert not {"pepper-rice", "rice-and-beans"} & set(stocked(products))


def test_substitute_is_checked_for_allergens() -> None:
    pepper = SMALL_LIBRARY.ingredients["pepper"]
    unsafe = pepper.model_copy(update={"allergens": frozenset({Allergen.MILK})})
    library = type(SMALL_LIBRARY)(
        {**SMALL_LIBRARY.ingredients, "pepper": unsafe}, SMALL_LIBRARY.recipes
    )
    request = make_request(allergies={Allergen.MILK})
    recipes = with_available_products(
        request, recipes_for(request, library), SMALL_PRODUCTS, library
    )

    assert "pepper-rice" not in {recipe.slug for recipe in recipes}


def test_disliked_substitute_is_not_used() -> None:
    assert "pepper-rice" not in stocked(SMALL_PRODUCTS, disliked={"pepper"})
