import re

import pytest

from app.db.library import NUTRITION_PATH, read_library, read_nutrition
from app.models.library import Allergen, Diet, Equipment, Recipe, RecipeGroup, Tab
from app.nutrition.macros import calculate_macros
from app.nutrition.tags import combined_allergens

LIBRARY = read_library()
INGREDIENTS = list(LIBRARY.ingredients.values())
ALLERGEN_WORDS = {
    Allergen.MILK: r"milk|butter|cheese|cheddar|mozzarella|yogurt|cream",
    Allergen.EGGS: r"eggs?|mayo\w*",
    Allergen.FISH: r"fish|salmon|tuna|anchov\w+",
    Allergen.SHELLFISH: r"shrimp|prawns?|crab|crayfish|lobster",
    Allergen.TREE_NUTS: r"almonds?|cashews?|walnuts?|pecans?|coconut",
    Allergen.PEANUTS: r"peanuts?",
    Allergen.WHEAT: r"flour|bread|breadcrumbs|naan|pita|buns?|spaghetti|noodles",
    Allergen.SOY: r"soy|tofu|edamame",
    Allergen.SESAME: r"sesame|tahini",
}
HARMLESS_PHRASES = r"peanut butter|coconut milk"

each_recipe = pytest.mark.parametrize("recipe", LIBRARY.recipes, ids=lambda recipe: recipe.slug)
needs_nutrition = pytest.mark.skipif(
    not NUTRITION_PATH.exists(), reason="run scripts/fetch_nutrition.py first"
)


def test_launch_library_has_40_recipes_in_every_group() -> None:
    assert len(LIBRARY.recipes) == 40
    assert {recipe.group for recipe in LIBRARY.recipes} == set(RecipeGroup)


def test_ids_and_slugs_are_unique() -> None:
    for items in (INGREDIENTS, LIBRARY.recipes):
        assert len({item.id for item in items}) == len(items)
        assert len({item.slug for item in items}) == len(items)


def test_some_quick_recipes_need_only_a_microwave() -> None:
    quick = [recipe for recipe in LIBRARY.recipes if recipe.group is RecipeGroup.QUICK]
    assert sum(recipe.equipment == {Equipment.MICROWAVE} for recipe in quick) >= 4


def test_diet_tags_never_contradict_allergens_or_tab() -> None:
    animal_free = {Diet.VEGAN, Diet.VEGETARIAN}
    for item in INGREDIENTS:
        allergens = item.allergens or frozenset()
        if allergens & {Allergen.FISH, Allergen.SHELLFISH}:
            assert not item.diets & animal_free, item.slug
        if allergens & {Allergen.MILK, Allergen.EGGS}:
            assert Diet.VEGAN not in item.diets, item.slug
        if Allergen.WHEAT in allergens:
            assert Diet.GLUTEN_FREE not in item.diets, item.slug
        if Allergen.SHELLFISH in allergens:
            assert Diet.KOSHER not in item.diets, item.slug
        if item.tab is Tab.MEAT:
            assert not item.diets & {*animal_free, Diet.PESCATARIAN}, item.slug


def test_substitutes_exist() -> None:
    for item in INGREDIENTS:
        assert item.substitute is None or item.substitute in LIBRARY.ingredients


@each_recipe
def test_ingredients_exist_once(recipe: Recipe) -> None:
    slugs = [item.slug for item in recipe.ingredients]
    assert len(set(slugs)) == len(slugs)
    assert set(slugs) <= LIBRARY.ingredients.keys()


@each_recipe
def test_highest_safe_temperature_is_in_the_steps(recipe: Recipe) -> None:
    temperatures = [item.safe_temp_f for item in LIBRARY.ingredients_of(recipe)]
    highest = max((temp for temp in temperatures if temp), default=None)
    assert highest is None or f"{highest}°F" in " ".join(recipe.steps)


@each_recipe
def test_text_never_mentions_an_untagged_allergen(recipe: Recipe) -> None:
    text = " ".join([recipe.name, *recipe.steps, recipe.tip]).lower()
    allergens = combined_allergens(LIBRARY.ingredients_of(recipe))
    assert allergens is not None
    for allergen, words in ALLERGEN_WORDS.items():
        searched = text
        if allergen is Allergen.MILK:
            searched = re.sub(HARMLESS_PHRASES, "", text)
        if allergen not in allergens:
            assert not re.search(rf"\b(?:{words})\b", searched), allergen


@needs_nutrition
def test_every_ingredient_has_nutrition() -> None:
    assert read_nutrition().keys() == LIBRARY.ingredients.keys()


@needs_nutrition
@each_recipe
def test_a_serving_is_a_reasonable_meal(recipe: Recipe) -> None:
    per_100g = {slug: facts.per_100g for slug, facts in read_nutrition().items()}
    macros = calculate_macros(recipe.ingredients, per_100g)
    assert 350 <= macros.kcal <= 900
    assert macros.protein_g >= 10
