from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from app.models.library import Ingredient, NutritionFacts, Recipe

DATA_DIR = Path(__file__).parents[2] / "data"
NUTRITION_PATH = DATA_DIR / "nutrition.json"


@dataclass(frozen=True)
class Library:
    ingredients: dict[str, Ingredient]
    recipes: list[Recipe]

    def ingredients_of(self, recipe: Recipe) -> list[Ingredient]:
        return [self.ingredients[item.slug] for item in recipe.ingredients]


def read_library(data_dir: Path = DATA_DIR) -> Library:
    ingredients = TypeAdapter(list[Ingredient]).validate_json(
        (data_dir / "ingredients.json").read_bytes()
    )
    recipes = [
        recipe
        for path in sorted((data_dir / "recipes").glob("*.json"))
        for recipe in TypeAdapter(list[Recipe]).validate_json(path.read_bytes())
    ]
    return Library(ingredients={item.slug: item for item in ingredients}, recipes=recipes)


def read_nutrition(path: Path = NUTRITION_PATH) -> dict[str, NutritionFacts]:
    return TypeAdapter(dict[str, NutritionFacts]).validate_json(path.read_bytes())
