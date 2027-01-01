from pathlib import Path

import psycopg
import psycopg.sql

from app.config import Settings
from app.db.library import Library, read_library, read_nutrition
from app.models.library import NutritionFacts
from app.nutrition.macros import calculate_macros
from app.nutrition.tags import combined_allergens, combined_diets

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
Row = dict[str, object]


def migrate(connection: psycopg.Connection) -> None:
    with connection.transaction():
        connection.execute(
            "create table if not exists schema_migrations "
            "(name text primary key, applied_at timestamptz not null default now())"
        )
        applied = {row[0] for row in connection.execute("select name from schema_migrations")}
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name not in applied:
                connection.execute(path.read_bytes())
                connection.execute("insert into schema_migrations (name) values (%s)", [path.name])


def upsert(connection: psycopg.Connection, table: str, rows: list[Row]) -> None:
    columns = list(rows[0])
    identifiers = psycopg.sql.SQL(", ").join(map(psycopg.sql.Identifier, columns))
    query = psycopg.sql.SQL(
        "insert into {table} ({columns}) values ({values}) on conflict (id) do update set {updates}"
    ).format(
        table=psycopg.sql.Identifier(table),
        columns=identifiers,
        values=psycopg.sql.SQL(", ").join(map(psycopg.sql.Placeholder, columns)),
        updates=psycopg.sql.SQL(", ").join(
            psycopg.sql.SQL("{0} = excluded.{0}").format(psycopg.sql.Identifier(column))
            for column in columns
            if column != "id"
        ),
    )
    with connection.cursor() as cursor:
        cursor.executemany(query, rows)


def ingredient_rows(library: Library, nutrition: dict[str, NutritionFacts]) -> list[Row]:
    rows: list[Row] = []
    for slug, item in library.ingredients.items():
        row = item.model_dump(mode="json", exclude={"usda_name", "substitute"})
        substitute = library.ingredients[item.substitute] if item.substitute else None
        facts = nutrition[slug]
        rows.append(
            row
            | {
                "substitute_id": substitute.id if substitute else None,
                "fdc_id": facts.fdc_id,
            }
            | facts.per_100g.model_dump()
        )
    return rows


def recipe_rows(library: Library, nutrition: dict[str, NutritionFacts]) -> list[Row]:
    per_100g = {slug: facts.per_100g for slug, facts in nutrition.items()}
    rows: list[Row] = []
    for recipe in library.recipes:
        row = recipe.model_dump(
            mode="json", exclude={"group", "ingredients", "steps", "is_ai_draft"}
        )
        ingredients = library.ingredients_of(recipe)
        allergens = combined_allergens(ingredients)
        rows.append(
            row
            | {
                "recipe_group": recipe.group.value,
                "allergens": None if allergens is None else sorted(allergens),
                "diets": sorted(combined_diets(ingredients)),
            }
            | calculate_macros(recipe.ingredients, per_100g).model_dump()
        )
    return rows


def seed(
    connection: psycopg.Connection,
    library: Library,
    nutrition: dict[str, NutritionFacts],
) -> None:
    recipe_ids = [recipe.id for recipe in library.recipes]
    with connection.transaction():
        upsert(connection, "ingredients", ingredient_rows(library, nutrition))
        connection.execute("delete from recipes where id <> all(%s)", [recipe_ids])
        upsert(connection, "recipes", recipe_rows(library, nutrition))
        connection.execute("delete from recipe_ingredients")
        connection.execute("delete from recipe_steps")
        with connection.cursor() as cursor:
            cursor.executemany(
                "insert into recipe_ingredients (recipe_id, ingredient_id, grams) "
                "values (%s, %s, %s)",
                [
                    (recipe.id, library.ingredients[item.slug].id, item.grams)
                    for recipe in library.recipes
                    for item in recipe.ingredients
                ],
            )
            cursor.executemany(
                "insert into recipe_steps (recipe_id, position, instruction) values (%s, %s, %s)",
                [
                    (recipe.id, position, step)
                    for recipe in library.recipes
                    for position, step in enumerate(recipe.steps, start=1)
                ],
            )


def main() -> None:
    database_url = Settings().database_url.get_secret_value()
    if not database_url:
        raise SystemExit("Fill in DATABASE_URL in backend/.env first.")
    library = read_library()
    with psycopg.connect(database_url) as connection:
        migrate(connection)
        seed(connection, library, read_nutrition())
    print(f"Loaded {len(library.ingredients)} ingredients and {len(library.recipes)} recipes.")


if __name__ == "__main__":
    main()
