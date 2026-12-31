from collections.abc import Sequence
from typing import Protocol

from app.models.library import Ingredient
from app.models.stores import PricedProduct, StoreLocation, StoreName


class StoreUnavailableError(Exception):
    pass


class StoreAdapter(Protocol):
    store: StoreName
    is_estimate: bool
    website: str

    async def find_locations(self, zip_code: str) -> list[StoreLocation]: ...

    async def get_prices(
        self, location_id: str, ingredients: Sequence[Ingredient]
    ) -> list[PricedProduct]: ...
