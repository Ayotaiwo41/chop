import asyncio
from dataclasses import replace

import pytest
from factories import make_request
from fake_gemini import FakeGemini, calls, says

from app.ai.client import AIUnavailableError
from app.ai.gap_recipes import GapRecipes, allowed_ingredients
from app.db.library import read_library, read_nutrition
from app.models.library import Allergen, Diet, Recipe

LIBRARY = read_library()
NUTRITION = read_nutrition()
SOURCE = next(recipe for recipe in LIBRARY.recipes if recipe.slug == "chicken-burrito-bowl")
DRAFT = SOURCE.model_dump(
    mode="json",
    exclude={"id", "slug", "group", "photo_url", "photo_credit", "is_ai_draft"},
) | {"name": "New bowl"}
UNSAFE = DRAFT | {"ingredients": [*DRAFT["ingredients"], {"slug": "peanut-butter", "grams": 20}]}


def draft(
    *replies: dict | int, cap: int = 100, **changes: object
) -> tuple[list[Recipe], FakeGemini]:
    fake = FakeGemini(replies, cap)
    maker = GapRecipes(fake.client, LIBRARY, NUTRITION)
    return asyncio.run(maker.create(make_request(**changes))), fake


@pytest.mark.parametrize("allergen", list(Allergen))
def test_allowed_ingredients_never_include_the_allergen(allergen: Allergen) -> None:
    for item in allowed_ingredients(make_request(allergies={allergen}), LIBRARY):
        assert allergen not in item.allergens


def test_unknown_allergens_are_not_allowed() -> None:
    salt = LIBRARY.ingredients["salt"].model_copy(update={"allergens": None})
    library = replace(LIBRARY, ingredients={**LIBRARY.ingredients, "salt": salt})
    allowed = allowed_ingredients(make_request(allergies={Allergen.MILK}), library)

    assert "salt" not in {item.slug for item in allowed}


def test_good_draft_becomes_a_marked_recipe() -> None:
    (recipe,), _ = draft(says({"recipes": [DRAFT]}))

    assert recipe.is_ai_draft
    assert recipe.id < 0
    assert recipe.slug == "ai-new-bowl"


def test_allergies_are_never_sent() -> None:
    _, fake = draft(says({"recipes": [DRAFT]}), allergies={Allergen.SESAME}, diets={Diet.HALAL})

    assert not any(word in fake.sent.lower() for word in ("allerg", "sesame", "halal"))


def test_unsafe_draft_is_retried_once_then_dropped() -> None:
    peanut = {"allergies": {Allergen.PEANUTS}}
    unsafe = says({"recipes": [UNSAFE]})
    kept, fake = draft(unsafe, unsafe, **peanut)

    assert kept == []
    assert len(fake.requests) == 2


def test_fixed_draft_is_kept() -> None:
    kept, _ = draft(
        says({"recipes": [UNSAFE]}),
        says({"recipes": [DRAFT]}),
        allergies={Allergen.PEANUTS},
    )

    assert [recipe.name for recipe in kept] == ["New bowl"]


def test_invalid_json_is_retried_once() -> None:
    kept, _ = draft(says("not json"), says({"recipes": [DRAFT]}))
    assert len(kept) == 1

    with pytest.raises(AIUnavailableError):
        draft(says("not json"), says("still not json"))


def test_tools_answer_from_our_data_and_only_allowed_foods() -> None:
    _, fake = draft(
        calls("search_ingredients", words=["peanut", "rice"]),
        calls("get_price", ids=["white-rice", "peanut-butter"]),
        calls("get_nutrition", ids=["white-rice"]),
        says({"recipes": [DRAFT]}),
        allergies={Allergen.PEANUTS},
    )
    results = [
        step["result"][0]["text"]
        for step in fake.requests[-1]["input"]
        if step["type"] == "function_result"
    ]

    assert "white-rice" in results[0] and "peanut-butter" not in results[0]
    assert "estimated" in results[1] and "peanut-butter" not in results[1]
    assert "kcal" in results[2]


def test_unknown_tool_or_bad_arguments_do_not_crash() -> None:
    kept, _ = draft(
        calls("delete_everything"),
        calls("get_nutrition", ids=7),
        says({"recipes": [DRAFT]}),
    )
    assert len(kept) == 1


def test_endless_tool_calls_are_stopped() -> None:
    searching = [calls("search_ingredients", words=["rice"])]
    with pytest.raises(AIUnavailableError):
        draft(*searching * 20)

    kept, fake = draft(*searching * 4, says({"recipes": [DRAFT]}))
    assert len(kept) == 1
    assert "tools" in fake.requests[0] and "tools" not in fake.requests[-1]


def test_daily_cap_stops_calls() -> None:
    with pytest.raises(AIUnavailableError, match="limit"):
        draft(says({"recipes": [DRAFT]}), cap=0)


def test_same_request_is_answered_from_memory() -> None:
    fake = FakeGemini([says({"recipes": [DRAFT]})])
    maker = GapRecipes(fake.client, LIBRARY, NUTRITION)

    async def twice() -> None:
        assert await maker.create(make_request()) == await maker.create(make_request())

    asyncio.run(twice())
    assert len(fake.requests) == 1
