from functools import cache

from app.db.library import Library, read_library, read_nutrition
from app.models.library import NutritionFacts


@cache
def library() -> Library:
    return read_library()


@cache
def nutrition() -> dict[str, NutritionFacts]:
    return read_nutrition()
