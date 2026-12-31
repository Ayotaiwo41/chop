from enum import StrEnum
from typing import Annotated

from pydantic import Field

from app.models.library import Allergen, StrictModel


class StoreName(StrEnum):
    KROGER = "kroger"
    ALDI = "aldi"
    LIDL = "lidl"
    PUBLIX = "publix"


Cents = Annotated[int, Field(gt=0)]


class StoreLocation(StrictModel):
    id: str
    store: StoreName
    name: str
    address: str
    city: str
    state: str
    zip_code: str


class PricedProduct(StrictModel):
    ingredient: str
    product_id: str
    name: str
    size: str
    usable_grams: Annotated[int, Field(gt=0)]
    price_cents: Cents
    regular_price_cents: Cents
    sold_by_weight: bool
    declared_allergens: frozenset[Allergen] | None
    is_estimate: bool
    price_source: str | None = None


class PublicPrice(StrictModel):
    package: str
    price_cents: Cents
    source: str
    period: str
    stand_in: str | None
