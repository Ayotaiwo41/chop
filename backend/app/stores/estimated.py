from collections.abc import Sequence
from functools import cache
from pathlib import Path

from pydantic import TypeAdapter

from app.db.library import DATA_DIR
from app.models.library import Ingredient
from app.models.stores import PricedProduct, PublicPrice, StoreLocation, StoreName
from app.stores.sizes import usable_grams

PUBLIC_PRICES_PATH = DATA_DIR / "public_prices.json"
WEBSITES = {
    StoreName.ALDI: "https://www.aldi.us",
    StoreName.LIDL: "https://www.lidl.com",
    StoreName.PUBLIX: "https://www.publix.com",
}


@cache
def read_public_prices(path: Path = PUBLIC_PRICES_PATH) -> dict[str, PublicPrice]:
    return TypeAdapter(dict[str, PublicPrice]).validate_json(path.read_bytes())


class EstimatedAdapter:
    """National averages from US government data, so every estimated store has the same prices."""

    is_estimate = True

    def __init__(self, store: StoreName) -> None:
        if store not in WEBSITES:
            raise ValueError(f"{store} has live prices, so it can't be estimated.")
        self.store = store
        self.website = WEBSITES[store]

    async def find_locations(self, zip_code: str) -> list[StoreLocation]:
        return []

    async def get_prices(
        self, location_id: str, ingredients: Sequence[Ingredient]
    ) -> list[PricedProduct]:
        prices = read_public_prices()
        return [
            to_product(ingredient, prices[ingredient.slug])
            for ingredient in ingredients
            if ingredient.slug in prices
        ]


def to_product(ingredient: Ingredient, price: PublicPrice) -> PricedProduct:
    grams = usable_grams(price.package, ingredient)
    if grams is None:
        raise ValueError(f"{ingredient.slug}: can't read the package size {price.package!r}")
    return PricedProduct(
        ingredient=ingredient.slug,
        product_id=f"estimate-{ingredient.slug}",
        name=ingredient.name,
        size=price.package,
        usable_grams=grams,
        price_cents=price.price_cents,
        regular_price_cents=price.price_cents,
        sold_by_weight=False,
        declared_allergens=None,
        is_estimate=True,
        price_source=f"{price.source}, {price.period}",
    )
