import asyncio

import pytest
from fake_gemini import FakeGemini, says

from app.ai.preferences import read_preferences
from app.db.library import read_library
from app.models.library import Allergen, Diet
from app.models.preferences import Preferences

LIBRARY = read_library()
EMPTY = {"liked": [], "disliked": [], "cuisines": [], "diets": []}


def read(text: str, answer: dict | int | None = None) -> tuple[Preferences, FakeGemini]:
    fake = FakeGemini([says(EMPTY | answer) if isinstance(answer, dict) else answer or says(EMPTY)])
    return asyncio.run(read_preferences(text, LIBRARY, fake.client)), fake


def test_likes_and_dislikes_come_back_as_real_ids() -> None:
    result, _ = read(
        "love plantain, no mushrooms",
        {"liked": ["plantain", "unicorn"], "disliked": ["mushrooms"], "cuisines": ["Nigerian"]},
    )

    assert result.liked == {"plantain"}
    assert result.disliked == {"mushrooms"}
    assert result.cuisines == {"Nigerian"}
    assert result.used_ai


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("I'm allergic to peanuts", {Allergen.PEANUTS}),
        ("nut allergy", {Allergen.PEANUTS, Allergen.TREE_NUTS}),
        ("I'm lactose intolerant", {Allergen.MILK}),
        ("I have celiac disease", {Allergen.WHEAT}),
        ("can't eat seafood", {Allergen.FISH, Allergen.SHELLFISH}),
        ("dairy-free please", {Allergen.MILK}),
        ("no eggs", {Allergen.EGGS}),
    ],
)
def test_allergies_are_found_by_code_and_suggested(text: str, expected: set[Allergen]) -> None:
    result, _ = read(text)

    assert result.suggested_allergies == expected


def test_allergy_talk_is_never_sent_to_google() -> None:
    result, fake = read(
        "I love rice. I'm allergic to peanuts! My son has an EpiPen; he likes beef."
    )

    assert "love rice" in fake.sent
    assert not any(word in fake.sent.lower() for word in ("allerg", "peanuts!", "epipen"))
    assert result.needs_allergy_check


def test_clear_preferences_before_an_allergy_are_still_read() -> None:
    result, fake = read(
        "I love spicy Nigerian food, no mushrooms, and I'm allergic to peanuts",
        {"disliked": ["mushrooms"], "cuisines": ["Nigerian"]},
    )

    assert "I love spicy Nigerian food, no mushrooms" in fake.sent
    assert "peanuts" not in fake.sent and "allerg" not in fake.sent
    assert result.disliked == {"mushrooms"}
    assert result.cuisines == {"Nigerian"}
    assert result.suggested_allergies == {Allergen.PEANUTS}


@pytest.mark.parametrize(
    "text",
    [
        "mushrooms, kiwi, I'm allergic to both",
        "foods like mushrooms, they give me hives",
        "I love shrimp, but it's the one thing, sadly, I'm allergic to",
        "no eggs, I'm allergic",
        "I'm allergic to peanuts, love rice",
    ],
)
def test_unclear_wording_around_an_allergy_stays_private(text: str) -> None:
    result, fake = read(text)

    sent = fake.sent.lower() if fake.requests else ""
    private = ("mushrooms, kiwi", "like mushrooms", "sadly", "no eggs", "peanuts,", "love rice")
    assert not any(words in sent for words in private)
    assert result.needs_allergy_check


def test_a_food_listed_before_an_allergy_is_avoided() -> None:
    result, _ = read("mushrooms, I'm allergic")

    assert result.disliked == {"mushrooms"}


def test_text_that_is_only_allergies_makes_no_call() -> None:
    result, fake = read("severe sesame allergy")

    assert fake.requests == []
    assert not result.used_ai


def test_unlisted_allergy_still_asks_for_a_check() -> None:
    result, _ = read("allergic to mushrooms")

    assert result.suggested_allergies == frozenset()
    assert result.disliked == {"mushrooms"}
    assert result.needs_allergy_check


def test_diets_are_suggestions_only() -> None:
    result, _ = read("I eat halal", {"diets": ["halal"]})

    assert result.suggested_diets == {Diet.HALAL}


def test_a_food_cannot_be_both_liked_and_disliked() -> None:
    result, _ = read("hmm", {"liked": ["mushrooms"], "disliked": ["mushrooms"]})

    assert result.liked == frozenset()


def test_failure_still_returns_what_code_found() -> None:
    result, _ = read("love rice, no eggs", 503)

    assert result.suggested_allergies == {Allergen.EGGS}
    assert not result.used_ai


def test_requests_are_not_stored_by_google() -> None:
    _, fake = read("love rice")

    assert fake.requests[0]["store"] is False
