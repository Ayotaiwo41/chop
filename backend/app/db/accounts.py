from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from pydantic import SecretStr

from app.db.connection import connect
from app.models.accounts import SavedPlanSummary


class AccountStore:
    """Every query is limited to one user, whose ID comes from a verified token."""

    def __init__(self, database_url: SecretStr) -> None:
        self._database_url = database_url

    def _connect(self) -> psycopg.Connection:
        return connect(self._database_url)

    def plans(self, user: UUID) -> list[SavedPlanSummary]:
        with self._connect() as connection, connection.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(
                "select p.id, s.saved_at, p.store, p.budget_cents, p.meals, "
                "array(select r.name from plan_recipes pr join recipes r on r.id = pr.recipe_id "
                "where pr.plan_id = p.id order by r.id) "
                "|| array(select draft->'recipe'->>'name' "
                "from jsonb_array_elements(p.gap_recipes) draft) as recipes "
                "from saved_plans s join plans p on p.id = s.plan_id "
                "where s.user_id = %s order by s.saved_at desc",
                [user],
            ).fetchall()
        return [SavedPlanSummary.model_validate(row) for row in rows]

    def favorites(self, user: UUID) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                "select r.slug from favorite_recipes f join recipes r on r.id = f.recipe_id "
                "where f.user_id = %s order by f.saved_at desc",
                [user],
            ).fetchall()
        return [slug for (slug,) in rows]

    def save_plan(self, user: UUID, plan_id: UUID) -> bool:
        return self._changed(
            "insert into saved_plans (user_id, plan_id) select %s, id from plans where id = %s "
            "on conflict (user_id, plan_id) do update set saved_at = saved_plans.saved_at",
            user,
            plan_id,
        )

    def forget_plan(self, user: UUID, plan_id: UUID) -> bool:
        return self._changed(
            "delete from saved_plans where user_id = %s and plan_id = %s", user, plan_id
        )

    def add_favorite(self, user: UUID, slug: str) -> bool:
        return self._changed(
            "insert into favorite_recipes (user_id, recipe_id) "
            "select %s, id from recipes where slug = %s "
            "on conflict (user_id, recipe_id) do update set saved_at = favorite_recipes.saved_at",
            user,
            slug,
        )

    def remove_favorite(self, user: UUID, slug: str) -> bool:
        return self._changed(
            "delete from favorite_recipes f using recipes r "
            "where r.id = f.recipe_id and f.user_id = %s and r.slug = %s",
            user,
            slug,
        )

    def delete_account(self, user: UUID) -> bool:
        return self._changed("delete from auth.users where id = %s", user)

    def _changed(self, query: str, *values: object) -> bool:
        with self._connect() as connection:
            return connection.execute(query, values).rowcount > 0
