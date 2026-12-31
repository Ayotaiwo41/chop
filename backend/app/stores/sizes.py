import re
from fractions import Fraction

from app.models.library import Ingredient

MAX_PACKAGE_GRAMS = 10_000

GRAMS_PER_UNIT = {
    "oz": Fraction("28.349523125"),
    "lb": Fraction("453.59237"),
    "g": Fraction(1),
    "kg": Fraction(1000),
}
ML_PER_UNIT = {
    "fl oz": Fraction("29.5735295625"),
    "pt": Fraction("473.176473"),
    "qt": Fraction("946.352946"),
    "gal": Fraction("3785.411784"),
    "ml": Fraction(1),
    "l": Fraction(1000),
}
ALIASES = {
    "onz": "oz",
    "ounce": "oz",
    "ounces": "oz",
    "lbs": "lb",
    "pound": "lb",
    "pounds": "lb",
    "gram": "g",
    "grams": "g",
    "fluid ounce": "fl oz",
    "fluid ounces": "fl oz",
    "pint": "pt",
    "quart": "qt",
    "gallon": "gal",
    "liter": "l",
    "ltr": "l",
    "each": "ct",
    "ea": "ct",
    "count": "ct",
    "pack": "pk",
}
PART = re.compile(r"(?P<number>\d+ \d+/\d+|\d+/\d+|\d*\.?\d+)\s*(?P<unit>[a-z ]+)")
ONE_PART_LABELS = {"ct", "sticks"}


def parse_number(text: str) -> Fraction | None:
    try:
        return sum((Fraction(piece) for piece in text.split()), Fraction(0))
    except ZeroDivisionError:
        return None


def parse_part(text: str) -> tuple[Fraction, str] | None:
    match = PART.fullmatch(text.strip())
    if match is None:
        return None
    number = parse_number(match["number"])
    if not number:
        return None
    unit = match["unit"].strip()
    return number, ALIASES.get(unit, unit)


def package_grams(
    text: str, grams_each: int | None = None, grams_per_ml: float | None = None
) -> int | None:
    """Rounds down and returns None when unsure, so a plan never counts on food that isn't there."""
    cleaned = re.sub(r"\(.*?\)|net wt|(?<=[a-z])\.", " ", text.lower())
    parts = [parse_part(part) for part in re.split(r"\s/\s", cleaned)]
    if None in parts or len(parts) > 2:
        return None

    amount, unit = parts[-1]
    packs = Fraction(1)
    if len(parts) == 2:
        count, label = parts[0]
        if label == "pk":
            packs = count
        elif label not in ONE_PART_LABELS:
            return None

    if unit in GRAMS_PER_UNIT:
        grams = amount * GRAMS_PER_UNIT[unit]
    elif unit in ML_PER_UNIT and grams_per_ml:
        grams = amount * ML_PER_UNIT[unit] * Fraction(str(grams_per_ml))
    elif unit == "ct" and grams_each:
        grams = amount * grams_each
    else:
        return None
    return int(packs * grams) or None


def usable_grams(size: str, ingredient: Ingredient) -> int | None:
    by_weight = package_grams(size, grams_per_ml=ingredient.grams_per_ml)
    if by_weight is None:
        usable = package_grams(size, grams_each=ingredient.grams_each)
    elif by_weight < ingredient.min_package_grams:
        return None
    else:
        usable = by_weight * ingredient.usable_percent // 100
    return usable if usable and usable <= MAX_PACKAGE_GRAMS else None
