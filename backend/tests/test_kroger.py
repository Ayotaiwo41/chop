import asyncio
from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.stores import kroger_adapter
from app.db.library import read_library
from app.main import app
from app.models.library import Allergen
from app.models.stores import PricedProduct
from app.stores.base import StoreUnavailableError
from app.stores.kroger import KrogerAdapter

INGREDIENTS = read_library().ingredients
Handler = Callable[[httpx.Request], httpx.Response]


def product(name: str, size: str = "16 oz", regular: float = 2.0, **extra: object) -> dict:
    promo = extra.pop("promo", None)
    price = {"regular": regular} | ({"promo": promo} if promo is not None else {})
    aisles = ["Canned & Packaged", "Produce", "Meat & Seafood", "Dairy", "Baking Goods"]
    return {
        "productId": "1",
        "categories": aisles,
        "description": name,
        "items": [{"size": size, "soldBy": "UNIT", "price": price}],
    } | extra


def allergen(level: str, name: str) -> dict:
    return {"levelOfContainmentName": level, "name": name}


def adapter(handler: Handler, requests: list[httpx.Request] | None = None) -> KrogerAdapter:
    def respond(request: httpx.Request) -> httpx.Response:
        if requests is not None:
            requests.append(request)
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "fake", "expires_in": 1800})
        return handler(request)

    client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
    return KrogerAdapter(client, SecretStr("id"), SecretStr("secret"))


def prices(slug: str, *products: dict) -> list[PricedProduct]:
    kroger = adapter(lambda _: httpx.Response(200, json={"data": list(products)}))
    return asyncio.run(kroger.get_prices("01400513", [INGREDIENTS[slug]]))


def test_price_is_exact_cents_and_name_is_unchanged() -> None:
    [rice] = prices("parboiled-rice", product("Kroger® Parboiled White Rice", "32 oz", 1.79))

    assert (rice.price_cents, rice.regular_price_cents) == (179, 179)
    assert rice.name == "Kroger® Parboiled White Rice"
    assert rice.usable_grams == 907
    assert not rice.is_estimate


def test_promo_price_wins_and_regular_price_is_kept() -> None:
    [split_peas] = prices("split-peas", product("Green Split Peas", regular=2.59, promo=2.29))

    assert (split_peas.price_cents, split_peas.regular_price_cents) == (229, 259)


def test_zero_promo_means_no_promo() -> None:
    [split_peas] = prices("split-peas", product("Green Split Peas", regular=2.59, promo=0))

    assert split_peas.price_cents == 259


def test_peel_and_can_liquid_do_not_count_as_food() -> None:
    [plantain] = prices("plantain", product("Fresh Plantain - Single", "1 ea", 0.75))
    [beans] = prices("chickpeas", product("Kroger® Garbanzo Beans", "15.5 oz", 1))

    assert plantain.usable_grams == INGREDIENTS["plantain"].grams_each
    assert beans.usable_grams == 439 * 60 // 100


@pytest.mark.parametrize(
    ("slug", "wrong"),
    [
        ("white-rice", product("Medleys White Meat Chicken & Rice", categories=["Pet Care"])),
        ("plantain", product("Simple Truth® Plantain Chips", "6 oz")),
        ("cucumber", product("Cucumber Baby Wipes", "6 pk / 48 ct", categories=["Baby"])),
        ("banana", product("Banana Boat Sunscreen", "6 oz", categories=["Beauty"])),
        ("banana", product("Banana Lotion", "6 oz", categories=["Produce", "Beauty"])),
        ("banana", product("Bananas", "1 lb", categories=[])),
        ("ground-beef", product("Ground Beef and Pork Blend", "32 oz")),
        ("cheddar", product("Dairy Free Cheddar Shredded Cheese", "8 oz")),
        ("lentils", product("Low Sodium Lentils", "15 oz")),
        ("black-eyed-peas", product("Black Eyed Peas", "15.5 oz")),
        ("onion", product("Yellow Onion", "400 lb")),
        ("scotch-bonnet", product("Scotch Bonnet Pepper Hot Honey", "12 oz")),
        ("split-peas", product("Green Split Peas", "1 bag")),
        ("split-peas", product("Green Split Peas") | {"items": [{"size": "16 oz"}]}),
        (
            "split-peas",
            product("Green Split Peas", allergens=[allergen("Contains", "Milk and its derivates")]),
        ),
    ],
)
def test_wrong_or_unusable_products_are_skipped(slug: str, wrong: dict) -> None:
    assert prices(slug, wrong) == []


def test_ham_is_blocked_but_hamburger_buns_are_not() -> None:
    assert prices("burger-bun", product("White Hamburger Buns", "8 ct / 12 oz"))
    assert not prices("burger-bun", product("Ham Filled Buns", "8 ct / 12 oz"))


def test_unsweetened_is_not_mistaken_for_sweetened() -> None:
    assert prices("coconut-milk", product("Unsweetened Coconut Milk", "13.5 fl oz"))


def test_traces_are_reported_and_missing_data_stays_unknown() -> None:
    traces = [
        allergen("May contain", "Almond And Almond Products"),
        allergen("Free from", "Milk and its derivates"),
    ]
    declared, unknown = prices(
        "split-peas", product("Green Split Peas", allergens=traces), product("Green Split Peas")
    )

    assert declared.declared_allergens == {Allergen.TREE_NUTS}
    assert unknown.declared_allergens is None


def test_one_token_and_one_search_per_ingredient() -> None:
    requests: list[httpx.Request] = []
    kroger = adapter(lambda _: httpx.Response(200, json={"data": []}), requests)
    chosen = [INGREDIENTS[slug] for slug in ("onion", "eggs", "milk")]
    asyncio.run(kroger.get_prices("01400513", chosen))

    paths = [request.url.path.rsplit("/", 1)[-1] for request in requests]
    assert sorted(paths) == ["products", "products", "products", "token"]
    assert all(
        request.url.params["filter.locationId"] == "01400513"
        for request in requests
        if request.url.path.endswith("products")
    )


def location(name: str, departments: list[dict]) -> dict:
    address = {"addressLine1": "1 Main St", "city": "Cincinnati", "state": "OH", "zipCode": "45202"}
    return {
        "locationId": "01400513",
        "name": name,
        "address": address,
        "departments": departments,
    }


def test_warehouses_are_not_offered_as_stores() -> None:
    data = [location("Kroger - Newport", [{"name": "Deli"}]), location("Kroger - Warehouse", [])]
    kroger = adapter(lambda _: httpx.Response(200, json={"data": data}))

    assert [store.name for store in asyncio.run(kroger.find_locations("45202"))] == [
        "Kroger - Newport"
    ]


@pytest.mark.parametrize("response", [httpx.Response(503), httpx.Response(200, json={"oops": 1})])
def test_kroger_problems_become_one_clear_error(response: httpx.Response) -> None:
    with pytest.raises(StoreUnavailableError):
        asyncio.run(adapter(lambda _: response).find_locations("45202"))


def test_a_refusal_points_to_the_stores_that_work() -> None:
    kroger = adapter(lambda _: httpx.Response(403, text="Access Denied"))
    with pytest.raises(StoreUnavailableError, match="Pick Aldi, Lidl or Publix"):
        asyncio.run(kroger.find_locations("45202"))


def test_a_failed_price_search_is_the_same_clear_error() -> None:
    kroger = adapter(lambda _: httpx.Response(503))
    with pytest.raises(StoreUnavailableError):
        asyncio.run(kroger.get_prices("01400513", [INGREDIENTS["onion"], INGREDIENTS["eggs"]]))


def test_stores_endpoint_checks_the_zip_and_hides_errors() -> None:
    app.dependency_overrides[kroger_adapter] = lambda: adapter(lambda _: httpx.Response(503))
    try:
        client = TestClient(app)
        assert client.get("/stores", params={"zip": "4520"}).status_code == 422
        assert client.get("/stores", params={"zip": "45202"}).status_code == 502
    finally:
        app.dependency_overrides.clear()
