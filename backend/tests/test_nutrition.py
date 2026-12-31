import pytest

from app.models.library import Allergen, Diet, Ingredient, Macros, RecipeIngredient, Tab
from app.nutrition.macros import calculate_macros
from app.nutrition.tags import combined_allergens, combined_diets

ALL_DIETS = frozenset(Diet)


def ingredient(
    slug: str,
    allergens: frozenset[Allergen] | None = frozenset(),
    diets: frozenset[Diet] = ALL_DIETS,
    tab: Tab = Tab.VEGETABLES,
) -> Ingredient:
    return Ingredient(
        id=1,
        slug=slug,
        name=slug,
        tab=tab,
        allergens=allergens,
        diets=diets,
        is_pantry=False,
        safe_temp_f=None,
        usda_name=slug,
        search_term=slug,
        must_include=(),
        must_exclude=(),
        substitute=None,
    )


def per_100g(kcal: float, protein: float) -> Macros:
    return Macros(kcal=kcal, protein_g=protein, carbs_g=10, fat_g=2, fiber_g=1, sodium_mg=50)


def test_macros_scale_by_grams_and_add_up() -> None:
    macros = calculate_macros(
        [
            RecipeIngredient(slug="rice", grams=50),
            RecipeIngredient(slug="chicken", grams=200),
        ],
        {"rice": per_100g(360, 7), "chicken": per_100g(120, 22)},
    )

    assert macros.kcal == pytest.approx(180 + 240)
    assert macros.protein_g == pytest.approx(3.5 + 44)
    assert macros.sodium_mg == pytest.approx(25 + 100)


def test_missing_nutrition_is_an_error_not_a_zero() -> None:
    with pytest.raises(KeyError):
        calculate_macros([RecipeIngredient(slug="mystery", grams=50)], {})


def test_allergens_combine() -> None:
    combined = combined_allergens(
        [
            ingredient("milk", frozenset({Allergen.MILK})),
            ingredient("flour", frozenset({Allergen.WHEAT})),
        ]
    )

    assert combined == {Allergen.MILK, Allergen.WHEAT}


def test_one_unknown_ingredient_makes_the_whole_recipe_unknown() -> None:
    assert combined_allergens([ingredient("carrot"), ingredient("mystery", None)]) is None


def test_a_diet_needs_every_ingredient_to_allow_it() -> None:
    combined = combined_diets(
        [ingredient("carrot"), ingredient("honey", diets=ALL_DIETS - {Diet.VEGAN})]
    )

    assert Diet.VEGAN not in combined
    assert Diet.VEGETARIAN in combined


def test_meat_with_dairy_is_never_kosher() -> None:
    beef = ingredient("beef", tab=Tab.MEAT)
    butter = ingredient("butter", frozenset({Allergen.MILK}), tab=Tab.DAIRY_EGGS)

    assert Diet.KOSHER in combined_diets([beef])
    assert Diet.KOSHER not in combined_diets([beef, butter])
