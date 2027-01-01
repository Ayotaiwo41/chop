import re

from app.models.library import Allergen

ALLERGEN_WORDS = {
    Allergen.MILK: r"milk|dairy|lactose|butter|cheese|cheddar|mozzarella|yogurt|cream|whey|ghee",
    Allergen.EGGS: r"eggs?|mayo\w*",
    Allergen.FISH: r"fish|salmon|tuna|cod|tilapia|anchov\w+",
    Allergen.SHELLFISH: r"shellfish|shrimps?|prawns?|crabs?|crayfish|lobster",
    Allergen.TREE_NUTS: r"tree nuts?|almonds?|cashews?|walnuts?|pecans?|pistachios?|hazelnuts?"
    r"|macadamias?|coconut",
    Allergen.PEANUTS: r"peanuts?|groundnuts?",
    Allergen.WHEAT: r"wheat|gluten|flour|bread|breadcrumbs|naan|pita|buns?|spaghetti|noodles|pasta"
    r"|couscous",
    Allergen.SOY: r"soy|soya|tofu|edamame|miso|tempeh",
    Allergen.SESAME: r"sesame|tahini",
}
HARMLESS_FOR_MILK = (
    r"(?:peanut|almond|cashew|nut) butter|(?:coconut|almond|soy|oat) milk|dairy-free"
)


def allergens_mentioned(text: str) -> frozenset[Allergen]:
    lowered = text.lower()
    without_lookalikes = re.sub(HARMLESS_FOR_MILK, "", lowered)
    return frozenset(
        allergen
        for allergen, words in ALLERGEN_WORDS.items()
        if re.search(
            rf"\b(?:{words})\b", without_lookalikes if allergen is Allergen.MILK else lowered
        )
    )
