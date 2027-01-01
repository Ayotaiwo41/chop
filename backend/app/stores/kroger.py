import asyncio
import logging
import time
from collections.abc import Sequence
from decimal import Decimal

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError

from app.models.library import Allergen, Ingredient
from app.models.stores import PricedProduct, StoreLocation, StoreName
from app.stores.base import StoreUnavailableError
from app.stores.matching import aisle_matches, allergens_named, name_matches
from app.stores.sizes import usable_grams

logger = logging.getLogger(__name__)
BASE_URL = "https://api.kroger.com/v1"
SEARCH_RADIUS_MILES = 15
MAX_LOCATIONS = 10
PRODUCTS_PER_SEARCH = 30
CONCURRENT_REQUESTS = 8
TOKEN_SAFETY_SECONDS = 60
REFUSED = (
    "Kroger isn't letting Chop look up prices here yet. "
    "Pick Aldi, Lidl or Publix for estimated prices."
)
ABSENT_LEVELS = {"Free from", "Not intentionally nor inherently included"}
TRACE_LEVELS = {"May contain"}


class Address(BaseModel):
    addressLine1: str
    city: str
    state: str
    zipCode: str


class KrogerLocation(BaseModel):
    locationId: str
    name: str
    address: Address
    departments: list[object] = []


class Price(BaseModel):
    regular: Decimal = Decimal(0)
    promo: Decimal = Decimal(0)


class Item(BaseModel):
    size: str = ""
    soldBy: str | None = None
    price: Price | None = None


class DeclaredAllergen(BaseModel):
    name: str
    level: str = Field(alias="levelOfContainmentName")


class KrogerProduct(BaseModel):
    productId: str
    description: str
    categories: list[str] = []
    allergens: list[DeclaredAllergen] = []
    items: list[Item] = []


class LocationsResponse(BaseModel):
    data: list[KrogerLocation]


class ProductsResponse(BaseModel):
    data: list[KrogerProduct]


def to_cents(dollars: Decimal) -> int:
    return int((dollars * 100).to_integral_value())


def allergens_at(product: KrogerProduct, *, traces: bool) -> frozenset[Allergen]:
    skipped = ABSENT_LEVELS if traces else ABSENT_LEVELS | TRACE_LEVELS
    named: frozenset[Allergen] = frozenset()
    for declared in product.allergens:
        if declared.level not in skipped:
            named |= allergens_named(declared.name)
    return named


def is_right_product(product: KrogerProduct, ingredient: Ingredient) -> bool:
    unexpected = allergens_at(product, traces=False) - (ingredient.allergens or frozenset())
    return (
        name_matches(product.description, ingredient)
        and aisle_matches(product.categories, ingredient)
        and not unexpected
    )


def to_priced_products(
    products: Sequence[KrogerProduct], ingredient: Ingredient
) -> list[PricedProduct]:
    priced: list[PricedProduct] = []
    for product in products:
        if not product.items or not is_right_product(product, ingredient):
            continue
        item = product.items[0]
        grams = usable_grams(item.size, ingredient)
        if not grams or item.price is None or item.price.regular <= 0:
            continue
        priced.append(
            PricedProduct(
                ingredient=ingredient.slug,
                product_id=product.productId,
                name=product.description,
                size=item.size,
                usable_grams=grams,
                price_cents=to_cents(item.price.promo or item.price.regular),
                regular_price_cents=to_cents(item.price.regular),
                sold_by_weight=item.soldBy == "WEIGHT",
                declared_allergens=allergens_at(product, traces=True)
                if product.allergens
                else None,
                is_estimate=False,
            )
        )
    return priced


class KrogerAdapter:
    """Prices are fetched for each request and never stored, as Kroger's terms require."""

    store = StoreName.KROGER
    is_estimate = False
    website = "https://www.kroger.com"

    def __init__(
        self, client: httpx.AsyncClient, client_id: SecretStr, client_secret: SecretStr
    ) -> None:
        self._client = client
        self._credentials = (client_id, client_secret)
        self._token = ""
        self._token_expires_at = 0.0
        self._token_lock = asyncio.Lock()
        self._slots = asyncio.Semaphore(CONCURRENT_REQUESTS)

    async def find_locations(self, zip_code: str) -> list[StoreLocation]:
        response = await self._get(
            "/locations",
            {
                "filter.zipCode.near": zip_code,
                "filter.radiusInMiles": SEARCH_RADIUS_MILES,
                "filter.limit": MAX_LOCATIONS,
            },
            LocationsResponse,
        )
        return [
            StoreLocation(
                id=location.locationId,
                store=self.store,
                name=location.name,
                address=location.address.addressLine1,
                city=location.address.city,
                state=location.address.state,
                zip_code=location.address.zipCode,
            )
            for location in response.data
            if location.departments
        ]

    async def get_prices(
        self, location_id: str, ingredients: Sequence[Ingredient]
    ) -> list[PricedProduct]:
        searches = [self._search(location_id, ingredient) for ingredient in ingredients]
        return [product for found in await asyncio.gather(*searches) for product in found]

    async def _search(self, location_id: str, ingredient: Ingredient) -> list[PricedProduct]:
        response = await self._get(
            "/products",
            {
                "filter.term": ingredient.search_term,
                "filter.locationId": location_id,
                "filter.fulfillment": "ais",
                "filter.limit": PRODUCTS_PER_SEARCH,
            },
            ProductsResponse,
        )
        return to_priced_products(response.data, ingredient)

    async def _get[Response: BaseModel](
        self, path: str, params: dict[str, str | int], response_type: type[Response]
    ) -> Response:
        token = await self._access_token()
        async with self._slots:
            response = await self._send(
                self._client.build_request(
                    "GET",
                    f"{BASE_URL}{path}",
                    params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
            )
        try:
            return response_type.model_validate_json(response.content)
        except ValidationError as error:
            raise StoreUnavailableError("Kroger sent an unexpected response.") from error

    async def _access_token(self) -> str:
        async with self._token_lock:
            if time.monotonic() >= self._token_expires_at:
                client_id, client_secret = self._credentials
                response = await self._send(
                    self._client.build_request(
                        "POST",
                        f"{BASE_URL}/connect/oauth2/token",
                        data={"grant_type": "client_credentials", "scope": "product.compact"},
                    ),
                    auth=httpx.BasicAuth(
                        client_id.get_secret_value(), client_secret.get_secret_value()
                    ),
                )
                body = response.json()
                self._token = body["access_token"]
                self._token_expires_at = (
                    time.monotonic() + body["expires_in"] - TOKEN_SAFETY_SECONDS
                )
            return self._token

    async def _send(
        self, request: httpx.Request, auth: httpx.BasicAuth | None = None
    ) -> httpx.Response:
        try:
            response = await self._client.send(request, auth=auth)
            response.raise_for_status()
        except httpx.HTTPError as error:
            status = (
                error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
            )
            logger.warning(
                "Kroger failed: %s %s on %s", type(error).__name__, status, request.url.path
            )
            raise StoreUnavailableError(
                REFUSED if status == 403 else "Kroger isn't responding right now."
            ) from error
        return response
