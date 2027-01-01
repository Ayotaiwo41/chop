import pytest
from fastapi.testclient import TestClient

from app.db.library import read_library
from app.main import app

LIBRARY = read_library()
client = TestClient(app)


def test_tiles_are_foods_a_recipe_can_use() -> None:
    body = client.get("/ingredients").json()
    used = {item.slug for recipe in LIBRARY.recipes for item in recipe.ingredients}
    slugs = [tile["slug"] for tile in body["ingredients"]]

    assert slugs
    assert len(slugs) == len(set(slugs))
    assert set(slugs) <= used
    assert not any(LIBRARY.ingredients[slug].is_pantry for slug in slugs)


def test_tiles_carry_allergens_and_diets() -> None:
    tiles = {tile["slug"]: tile for tile in client.get("/ingredients").json()["ingredients"]}

    assert tiles["eggs"]["allergens"] == ["eggs"]
    assert "vegan" not in tiles["eggs"]["diets"]
    assert tiles["eggs"]["tab"] == "dairy_eggs"


def test_cuisines_come_from_the_recipes() -> None:
    cuisines = client.get("/ingredients").json()["cuisines"]

    assert cuisines == sorted({recipe.cuisine for recipe in LIBRARY.recipes})


@pytest.mark.parametrize(
    ("origin", "allowed"), [("http://localhost:3000", True), ("https://evil.example", False)]
)
def test_only_our_site_can_call_from_a_browser(origin: str, allowed: bool) -> None:
    response = client.options(
        "/plans", headers={"Origin": origin, "Access-Control-Request-Method": "POST"}
    )

    assert (response.headers.get("access-control-allow-origin") == origin) is allowed
