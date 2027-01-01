from typing import Annotated

from pydantic import Field

from app.models.library import Allergen, Diet, StrictModel


class PreferencesRequest(StrictModel):
    text: Annotated[str, Field(min_length=1, max_length=500)]
    adult_confirmed: bool = False


class Preferences(StrictModel):
    """Diets and allergies are only suggestions until the person confirms them."""

    liked: frozenset[str] = frozenset()
    disliked: frozenset[str] = frozenset()
    cuisines: frozenset[str] = frozenset()
    suggested_diets: frozenset[Diet] = frozenset()
    suggested_allergies: frozenset[Allergen] = frozenset()
    needs_allergy_check: bool = False
    used_ai: bool = False
