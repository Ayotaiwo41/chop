from collections.abc import Iterable, Mapping

from app.models.library import Macros, RecipeIngredient


def calculate_macros(
    items: Iterable[RecipeIngredient], per_100g_by_slug: Mapping[str, Macros]
) -> Macros:
    totals = dict.fromkeys(Macros.model_fields, 0.0)
    for item in items:
        per_100g = per_100g_by_slug[item.slug]
        for field in totals:
            totals[field] += getattr(per_100g, field) * item.grams / 100
    return Macros(**totals)
