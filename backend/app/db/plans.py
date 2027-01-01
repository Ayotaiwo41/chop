from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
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
        row = plan.model_dump(mode="json", exclude={"recipes"}) | {"id": plan_id}
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "insert into plans (id, store, location_id, budget_cents, meals, variety, diets, "
                "allergies) values (%(id)s, %(store)s, %(location_id)s, %(budget_cents)s, "
                "%(meals)s, %(variety)s, %(diets)s, %(allergies)s)",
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
                "select store, location_id, budget_cents, meals, variety, diets, allergies "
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
        return SavedPlan.model_validate(
            row | {"recipes": {recipe["slug"]: recipe["meals"] for recipe in recipes}}
        )
