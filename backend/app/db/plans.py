from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import SecretStr

from app.models.plans import SavedPlan

CONNECT_TIMEOUT_SECONDS = 5


class PlanStore:
    def __init__(self, database_url: SecretStr) -> None:
        self._database_url = database_url

    def _connect(self) -> psycopg.Connection:
        url = self._database_url.get_secret_value()
        if not url:
            raise psycopg.OperationalError("DATABASE_URL is empty")
        return psycopg.connect(url, connect_timeout=CONNECT_TIMEOUT_SECONDS)

    def save(self, plan: SavedPlan) -> UUID:
        plan_id = uuid4()
        row = plan.model_dump(mode="json", exclude={"recipes", "gap_recipes"}) | {
            "id": plan_id,
            "gap_recipes": Jsonb(
                [
                    {"recipe": item.model_dump(mode="json"), "meals": plan.recipes[item.slug]}
                    for item in plan.gap_recipes
                ]
            ),
        }
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "insert into plans (id, store, location_id, budget_cents, meals, variety, diets, "
                "allergies, gap_recipes) "
                "values (%(id)s, %(store)s, %(location_id)s, %(budget_cents)s, "
                "%(meals)s, %(variety)s, %(diets)s, %(allergies)s, "
                "%(gap_recipes)s)",
                row,
            )
            cursor.executemany(
                "insert into plan_recipes (plan_id, recipe_id, meals) "
                "select %s, id, %s from recipes where slug = %s",
                [(plan_id, meals, slug) for slug, meals in plan.recipes.items()],
            )
        return plan_id

    def load(self, plan_id: UUID) -> SavedPlan | None:
        with self._connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
            row = cursor.execute(
                "select store, location_id, budget_cents, meals, variety, diets, allergies, "
                "gap_recipes "
                "from plans where id = %s",
                [plan_id],
            ).fetchone()
            if row is None:
                return None
            recipes = cursor.execute(
                "select r.slug, pr.meals from plan_recipes pr "
                "join recipes r on r.id = pr.recipe_id where pr.plan_id = %s order by r.id",
                [plan_id],
            ).fetchall()
        drafts = row.pop("gap_recipes")
        return SavedPlan.model_validate(
            row
            | {
                "recipes": {item["slug"]: item["meals"] for item in recipes}
                | {item["recipe"]["slug"]: item["meals"] for item in drafts},
                "gap_recipes": [item["recipe"] for item in drafts],
            }
        )
