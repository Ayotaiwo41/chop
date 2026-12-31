import asyncio
import json
import re

import httpx

from app.config import Settings
from app.db.library import NUTRITION_PATH, read_library
from app.models.library import Ingredient, Macros, NutritionFacts, Tab

SEARCH_URL = "https://api.nal.usda.gov/fdc/v1/foods/search"
NUTRIENT_IDS = {
    "kcal": (1008, 2047, 2048),
    "protein_g": (1003,),
    "carbs_g": (1005,),
    "fat_g": (1004, 1085),
    "fiber_g": (1079, 2033),
    "sodium_mg": (1093,),
}
PROGRAM_SUFFIX = " (Includes foods for USDA's Food Distribution Program)"
TABS_WITHOUT_FIBER = {Tab.MEAT, Tab.SEAFOOD, Tab.DAIRY_EGGS}
FIBER_NOT_REPORTED = {"coconut-milk"}


def has_no_fiber_value(ingredient: Ingredient) -> bool:
    return ingredient.tab in TABS_WITHOUT_FIBER or ingredient.slug in FIBER_NOT_REPORTED


def to_macros(food: dict, ingredient: Ingredient) -> Macros:
    amounts = {item["nutrientId"]: item.get("value") for item in food["foodNutrients"]}
    values: dict[str, float] = {}
    for field, nutrient_ids in NUTRIENT_IDS.items():
        value = next((amounts[i] for i in nutrient_ids if amounts.get(i) is not None), None)
        if value is None and field == "fiber_g" and has_no_fiber_value(ingredient):
            value = 0
        if value is None:
            raise ValueError(f"{ingredient.slug}: USDA has no {field} for {food['description']}")
        values[field] = value
    return Macros(**values)


def is_match(food: dict, ingredient: Ingredient) -> bool:
    description = food["description"].removesuffix(PROGRAM_SUFFIX).strip()
    return description.casefold() == ingredient.usda_name.casefold()


def first_complete(foods: list[dict], ingredient: Ingredient) -> NutritionFacts:
    error = ValueError(f"{ingredient.slug}: no foods")
    for food in sorted(foods, key=lambda food: food["dataType"] != "SR Legacy"):
        try:
            macros = to_macros(food, ingredient)
        except ValueError as incomplete:
            error = incomplete
            continue
        return NutritionFacts(
            fdc_id=food["fdcId"], fdc_description=food["description"], per_100g=macros
        )
    raise error


async def search(client: httpx.AsyncClient, ingredient: Ingredient) -> list[dict]:
    response = await client.post(
        SEARCH_URL,
        json={
            "query": re.sub(r'[/"]| -', " ", ingredient.usda_name),
            "dataType": ["SR Legacy", "Foundation"],
            "pageSize": 25,
        },
    )
    response.raise_for_status()
    return response.json()["foods"]


async def main() -> None:
    api_key = Settings().fdc_api_key.get_secret_value()
    if not api_key:
        raise SystemExit("Fill in FDC_API_KEY in backend/.env first.")

    ingredients = list(read_library().ingredients.values())
    limits = httpx.Limits(max_connections=5)
    async with httpx.AsyncClient(
        headers={"X-Api-Key": api_key}, limits=limits, timeout=60
    ) as client:
        results = await asyncio.gather(*(search(client, item) for item in ingredients))

    matched: dict[str, NutritionFacts] = {}
    problems: list[str] = []
    for ingredient, foods in zip(ingredients, results, strict=True):
        exact = [food for food in foods if is_match(food, ingredient)]
        if not exact:
            options = "\n".join(f"    {food['description']}" for food in foods[:8])
            problems.append(f"{ingredient.slug}: no exact match\n{options}")
            continue
        try:
            matched[ingredient.slug] = first_complete(exact, ingredient)
        except ValueError as error:
            problems.append(str(error))

    print(f"Matched {len(matched)} of {len(ingredients)}.")
    if problems:
        raise SystemExit("Nothing saved. Fix usda_name for:\n" + "\n".join(problems))
    content = {slug: facts.model_dump() for slug, facts in matched.items()}
    NUTRITION_PATH.write_text(json.dumps(content, indent=2) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
