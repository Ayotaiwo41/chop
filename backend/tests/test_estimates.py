import asyncio
from decimal import Decimal

import pytest

from app.db.library import read_library
from app.models.stores import StoreName
from app.stores.estimated import EstimatedAdapter, read_public_prices
from scripts.fetch_public_prices import adjusted_for_inflation, package_cents, raw_price

LIBRARY = read_library()
SHOPPED = [item for item in LIBRARY.ingredients.values() if not item.is_pantry]


def test_cooked_price_becomes_a_raw_price() -> None:
    assert raw_price(Decimal("0.10"), raw_protein=Decimal(9), cooked_protein=Decimal(3)) == Decimal(
        "0.30"
    )


def test_old_prices_follow_the_grocery_price_index() -> None:
    assert adjusted_for_inflation(Decimal("2.00"), then=Decimal(200), now=Decimal(300)) == 3


def test_estimates_round_up_so_a_budget_is_not_flattered() -> None:
    assert package_cents(Decimal("1.001")) == 101


def test_every_shopped_ingredient_has_a_dated_source() -> None:
    prices = read_public_prices()

    assert set(prices) == {item.slug for item in SHOPPED}
    assert all(price.source and price.period for price in prices.values())


@pytest.mark.parametrize("store", [StoreName.ALDI, StoreName.LIDL, StoreName.PUBLIX])
def test_estimates_are_always_marked(store: StoreName) -> None:
    products = asyncio.run(EstimatedAdapter(store).get_prices("", SHOPPED))

    assert len(products) == len(SHOPPED)
    assert all(product.is_estimate and product.price_source for product in products)
    assert all("kroger" not in product.name.lower() for product in products)


def test_kroger_can_never_be_estimated() -> None:
    with pytest.raises(ValueError, match="live"):
        EstimatedAdapter(StoreName.KROGER)
