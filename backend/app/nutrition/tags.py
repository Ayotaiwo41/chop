from collections.abc import Sequence

from app.models.library import Allergen, Diet, Ingredient, Tab


def combined_allergens(ingredients: Sequence[Ingredient]) -> frozenset[Allergen] | None:
    combined: frozenset[Allergen] = frozenset()
    for ingredient in ingredients:
        if ingredient.allergens is None:
            return None
        combined |= ingredient.allergens
    return combined


def combined_diets(ingredients: Sequence[Ingredient]) -> frozenset[Diet]:
    diets = frozenset(Diet)
    for ingredient in ingredients:
        diets &= ingredient.diets

    has_meat = any(ingredient.tab is Tab.MEAT for ingredient in ingredients)
    allergens = combined_allergens(ingredients)
    may_have_dairy = allergens is None or Allergen.MILK in allergens
    return diets - {Diet.KOSHER} if has_meat and may_have_dairy else diets
