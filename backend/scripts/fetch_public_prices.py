import csv
import json
import sys
from datetime import date
from decimal import ROUND_CEILING, Decimal
from pathlib import Path

import httpx
from pydantic import TypeAdapter

from app.config import Settings
from app.db.library import DATA_DIR, read_library, read_nutrition
from app.models.library import StrictModel
from app.models.stores import PublicPrice
from app.stores.estimated import PUBLIC_PRICES_PATH
from app.stores.sizes import usable_grams

BLS_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
FOODS_URL = "https://api.nal.usda.gov/fdc/v1/foods"
GROCERY_INDEX = "CUUR0000SAF11"
USDA_YEARS = ("2017", "2018")
USDA_CYCLE = "2017/2018"
PROTEIN_NUMBER = "203"
SERIES_PER_REQUEST = 25


class PriceSource(StrictModel):
    package: str
    bls_series: str | None = None
    units: Decimal = Decimal(1)
    usda_food_code: str | int | None = None
    cooked_fdc_id: int | None = None
    stand_in: str | None = None


def raw_price(cooked_price: Decimal, raw_protein: Decimal, cooked_protein: Decimal) -> Decimal:
    """Cooking changes a food's weight but barely its protein, so protein gives the yield."""
    return cooked_price * raw_protein / cooked_protein


def adjusted_for_inflation(price: Decimal, then: Decimal, now: Decimal) -> Decimal:
    return price * now / then


def package_cents(dollars: Decimal) -> int:
    return int((dollars * 100).to_integral_value(rounding=ROUND_CEILING))


def fetch_bls(series: list[str], start: str, end: str) -> dict[str, list[dict[str, str]]]:
    found: dict[str, list[dict[str, str]]] = {}
    for first in range(0, len(series), SERIES_PER_REQUEST):
        response = httpx.post(
            BLS_URL,
            json={
                "seriesid": series[first : first + SERIES_PER_REQUEST],
                "startyear": start,
                "endyear": end,
            },
            timeout=30,
        ).raise_for_status()
        body = response.json()
        if body["status"] != "REQUEST_SUCCEEDED":
            raise SystemExit(f"BLS: {body['message']}")
        for result in body["Results"]["series"]:
            months = [row for row in result["data"] if row["value"] not in ("", "-")]
            found[result["seriesID"]] = [row for row in months if row["period"] != "M13"]
    return found


def fetch_protein(fdc_ids: list[int]) -> dict[int, Decimal]:
    response = httpx.post(
        FOODS_URL,
        headers={"X-Api-Key": Settings().fdc_api_key.get_secret_value()},
        json={"fdcIds": fdc_ids, "format": "abridged", "nutrients": [int(PROTEIN_NUMBER)]},
        timeout=30,
    ).raise_for_status()
    return {
        food["fdcId"]: Decimal(str(food["foodNutrients"][0]["amount"])) for food in response.json()
    }


def read_usda_prices(path: Path) -> dict[str, Decimal]:
    with path.open(encoding="latin-1", newline="") as file:
        return {
            row["food_code"]: Decimal(row["price_100gm"])
            for row in csv.DictReader(file)
            if row["year"] == USDA_CYCLE
        }


def main(usda_csv: Path) -> None:
    sources = TypeAdapter(dict[str, PriceSource]).validate_json(
        (DATA_DIR / "price_sources.json").read_bytes()
    )
    ingredients = read_library().ingredients
    nutrition = read_nutrition()
    usda_prices = read_usda_prices(usda_csv)
    cooked_ids = {source.cooked_fdc_id for source in sources.values() if source.cooked_fdc_id}
    cooked_protein = fetch_protein(sorted(cooked_ids))

    [index_months] = fetch_bls([GROCERY_INDEX], USDA_YEARS[0], str(date.today().year)).values()
    then = [Decimal(row["value"]) for row in index_months if row["year"] in USDA_YEARS]
    index_then, index_now = sum(then) / len(then), Decimal(index_months[0]["value"])
    latest_year = index_months[0]["year"]
    series = sorted({source.bls_series for source in sources.values() if source.bls_series})
    averages = fetch_bls(series, str(int(latest_year) - 1), latest_year)

    prices: dict[str, PublicPrice] = {}
    for slug, source in sources.items():
        if source.bls_series:
            month = averages[source.bls_series][0]
            dollars = Decimal(month["value"]) * source.units
            origin, period = "US Bureau of Labor Statistics average price", month
        else:
            per_100g = usda_prices[str(source.usda_food_code)]
            if source.cooked_fdc_id:
                raw_protein = Decimal(str(nutrition[slug].per_100g.protein_g))
                per_100g = raw_price(per_100g, raw_protein, cooked_protein[source.cooked_fdc_id])
            grams = usable_grams(source.package, ingredients[slug])
            if grams is None:
                raise SystemExit(f"{slug}: can't read the package size {source.package!r}")
            dollars = adjusted_for_inflation(per_100g * grams / 100, index_then, index_now)
            origin = "USDA Purchase to Plate 2017-18 average, adjusted for grocery inflation"
            period = index_months[0]
        prices[slug] = PublicPrice(
            package=source.package,
            price_cents=package_cents(dollars),
            source=origin,
            period=f"{period['periodName']} {period['year']}",
            stand_in=source.stand_in,
        )

    PUBLIC_PRICES_PATH.write_text(
        json.dumps({slug: price.model_dump() for slug, price in prices.items()}, indent=2) + "\n"
    )
    print(f"Saved {len(prices)} prices. Grocery inflation: x{index_now / index_then:.3f}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m scripts.fetch_public_prices <USDA price CSV>")
    main(Path(sys.argv[1]))
