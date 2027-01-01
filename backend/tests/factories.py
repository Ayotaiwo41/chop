from app.db.library import Library
from app.models.library import (
    Allergen,
    Diet,
    Equipment,
    Ingredient,
    Macros,
    MealType,
    NutritionFacts,
    Recipe,
    RecipeGroup,
    RecipeIngredient,
    Skill,
    Tab,
)
from app.models.plans import PlanRequest
from app.models.stores import PricedProduct, StoreName


def make_ingredient(slug: str, **changes: object) -> Ingredient:
    return Ingredient.model_validate(
        {
            "id": 1,
            "slug": slug,
            "name": slug.title(),
            "tab": Tab.GRAINS,
            "allergens": frozenset(),
            "diets": frozenset(Diet),
            "is_pantry": False,
            "safe_temp_f": None,
            "usda_name": slug,
            "search_term": slug,
            "must_include": (),
            "must_exclude": (),
            "substitute": None,
        }
        | changes
    )


def make_recipe(slug: str, grams: dict[str, int], **changes: object) -> Recipe:
    return Recipe.model_validate(
        {
            "id": sum(map(ord, slug)),
            "slug": slug,
            "name": slug.title(),
            "group": RecipeGroup.QUICK,
            "cuisine": "American",
            "meal_type": MealType.MAIN,
            "minutes": 20,
            "equipment": {Equipment.STOVETOP},
            "skill": Skill.BEGINNER,
            "servings": 1,
            "ingredients": [
                RecipeIngredient(slug=key, grams=value) for key, value in grams.items()
            ],
            "steps": ["Cook."],
            "tip": "",
        }
        | changes
    )


def make_product(
    ingredient: str, grams: int, cents: int, product_id: str | None = None, **changes: object
) -> PricedProduct:
    return PricedProduct.model_validate(
        {
            "ingredient": ingredient,
            "product_id": product_id or f"{ingredient}-{grams}",
            "name": ingredient,
            "size": f"{grams} g",
            "usable_grams": grams,
            "price_cents": cents,
            "regular_price_cents": cents,
            "sold_by_weight": False,
            "declared_allergens": None,
            "is_estimate": False,
        }
        | changes
    )


def make_facts(kcal: float = 200, protein_g: float = 10) -> NutritionFacts:
    return NutritionFacts(
        fdc_id=1,
        fdc_description="fake",
        per_100g=Macros(
            kcal=kcal, protein_g=protein_g, carbs_g=10, fat_g=3, fiber_g=2, sodium_mg=40
        ),
    )


def make_request(**changes: object) -> PlanRequest:
    return PlanRequest.model_validate(
        {
            "store": StoreName.ALDI,
            "budget_cents": 5000,
            "meals": 4,
            "equipment": set(Equipment),
            "skill": Skill.CONFIDENT,
        }
        | changes
    )


PEANUT = frozenset({Allergen.PEANUTS})
SMALL_LIBRARY = Library(
    ingredients={
        item.slug: item
        for item in [
            make_ingredient("rice"),
            make_ingredient("beans"),
            make_ingredient("peanut-butter", allergens=PEANUT),
            make_ingredient("mystery", allergens=None),
            make_ingredient("beef", tab=Tab.MEAT, diets=frozenset()),
            make_ingredient("rare-pepper", substitute="pepper"),
            make_ingredient("pepper"),
            make_ingredient("stock-cube", is_pantry=True, allergens=frozenset({Allergen.SOY})),
        ]
    },
    recipes=[
        make_recipe("rice-and-beans", {"rice": 100, "beans": 100}),
        make_recipe("peanut-rice", {"rice": 100, "peanut-butter": 30}),
        make_recipe("mystery-rice", {"rice": 100, "mystery": 50}),
        make_recipe("beef-rice", {"rice": 80, "beef": 150}),
        make_recipe("pepper-rice", {"rice": 90, "rare-pepper": 10}),
        make_recipe("stock-rice", {"rice": 120, "stock-cube": 5}),
    ],
)
SMALL_NUTRITION = {slug: make_facts() for slug in SMALL_LIBRARY.ingredients} | {
    "beef": make_facts(kcal=250, protein_g=26)
}
SMALL_PRODUCTS = [
    make_product("rice", 900, 200),
    make_product("rice", 450, 150),
    make_product("beans", 450, 120),
    make_product("peanut-butter", 450, 250),
    make_product("mystery", 200, 100),
    make_product("beef", 450, 700),
    make_product("pepper", 100, 90),
]
