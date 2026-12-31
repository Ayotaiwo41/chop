import re
from collections.abc import Iterable

from app.models.library import Allergen, Ingredient

PORK = re.compile(r"\b(pork|bacon|ham|lard|sausages?|prosciutto|pepperoni)\b", re.IGNORECASE)
NON_FOOD_AISLES = {
    "Adult Beverage",
    "Baby",
    "Beauty",
    "Cleaning Products",
    "Personal Care",
    "Pet Care",
}

ALLERGEN_KEYWORDS = {
    Allergen.MILK: ("milk", "dairy", "lactose"),
    Allergen.EGGS: ("egg",),
    Allergen.FISH: ("fish", "anchovy", "salmon", "tuna", "cod"),
    Allergen.SHELLFISH: ("crustacean", "shrimp", "crab", "lobster", "shellfish", "prawn"),
    Allergen.TREE_NUTS: (
        "tree nut",
        "almond",
        "cashew",
        "walnut",
        "pecan",
        "pistachio",
        "hazelnut",
        "macadamia",
        "brazil nut",
        "coconut",
    ),
    Allergen.PEANUTS: ("peanut",),
    Allergen.WHEAT: ("wheat", "gluten", "cereals"),
    Allergen.SOY: ("soy",),
    Allergen.SESAME: ("sesame",),
}


def has_word(text: str, start: str) -> bool:
    return re.search(rf"\b{re.escape(start.lower())}", text.lower()) is not None


def name_matches(name: str, ingredient: Ingredient) -> bool:
    return (
        all(has_word(name, word) for word in ingredient.must_include)
        and not any(has_word(name, word) for word in ingredient.must_exclude)
        and not PORK.search(name)
    )


def aisle_matches(aisles: Iterable[str], ingredient: Ingredient) -> bool:
    found = set(aisles)
    return bool(found & set(ingredient.aisles)) and not found & NON_FOOD_AISLES


def allergens_named(text: str) -> frozenset[Allergen]:
    return frozenset(
        allergen
        for allergen, keywords in ALLERGEN_KEYWORDS.items()
        if any(has_word(text, keyword) for keyword in keywords)
    )
