from collections.abc import Iterator
from pathlib import Path

import pixeltable_pgserver
import psycopg
import pytest

from app.db.library import read_library
from app.db.seed import migrate, seed
from app.models.library import Macros, NutritionFacts

LIBRARY = read_library()
NUTRITION = {
    slug: NutritionFacts(
        fdc_id=1,
        fdc_description="fake",
        per_100g=Macros(kcal=100, protein_g=5, carbs_g=10, fat_g=3, fiber_g=2, sodium_mg=40),
    )
    for slug in LIBRARY.ingredients
}
TABLES = ["ingredients", "recipes", "recipe_ingredients", "recipe_steps"]


@pytest.fixture(scope="module")
def connection(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[psycopg.Connection]:
    data_dir: Path = tmp_path_factory.mktemp("postgres")
    server = pixeltable_pgserver.get_server(data_dir)
    with psycopg.connect(server.get_uri(), autocommit=True) as connection:
        connection.execute("create role anon")
        connection.execute("create role authenticated")
        migrate(connection)
        seed(connection, LIBRARY, NUTRITION)
        yield connection
    server.cleanup()


def counts(connection: psycopg.Connection) -> list[int]:
    return [connection.execute(f"select count(*) from {table}").fetchone()[0] for table in TABLES]


def test_loading_twice_changes_nothing(connection: psycopg.Connection) -> None:
    before = counts(connection)
    migrate(connection)
    seed(connection, LIBRARY, NUTRITION)

    assert counts(connection) == before
    assert before[:2] == [len(LIBRARY.ingredients), len(LIBRARY.recipes)]


def test_stored_macros_come_from_grams(connection: psycopg.Connection) -> None:
    mismatched = connection.execute(
        """
        select r.slug from recipes r
        join recipe_ingredients ri on ri.recipe_id = r.id
        join ingredients i on i.id = ri.ingredient_id
        group by r.id
        having abs(r.kcal - sum(i.kcal * ri.grams / 100)) > 0.01
        """
    ).fetchall()
    assert mismatched == []


def test_unknown_allergens_stay_null(connection: psycopg.Connection) -> None:
    with connection.transaction(force_rollback=True):
        slug = LIBRARY.recipes[0].ingredients[0].slug
        unknown = LIBRARY.ingredients[slug].model_copy(update={"allergens": None})
        library = type(LIBRARY)({**LIBRARY.ingredients, slug: unknown}, LIBRARY.recipes)
        seed(connection, library, NUTRITION)
        row = connection.execute(
            "select allergens from recipes where id = %s", [LIBRARY.recipes[0].id]
        ).fetchone()
        assert row == (None,)


def test_every_table_is_closed_to_the_browser(connection: psycopg.Connection) -> None:
    open_tables = connection.execute(
        """
        select relname from pg_class
        where relnamespace = 'public'::regnamespace and relkind = 'r'
        and (not relrowsecurity
             or has_table_privilege('anon', oid, 'select, insert, update, delete')
             or has_table_privilege('authenticated', oid, 'select, insert, update, delete'))
        """
    ).fetchall()
    assert open_tables == []
