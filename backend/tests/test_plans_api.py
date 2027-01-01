import logging
from collections.abc import Iterator
from uuid import UUID, uuid4

import psycopg
import pytest
from factories import make_facts
from fake_gemini import FakeGemini, says
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.ai.gap_recipes import GapRecipes
from app.api.plans import gap_recipes, plan_store
from app.db.library import read_library, read_nutrition
from app.db.plans import PlanStore
from app.db.seed import migrate, seed
from app.main import app
from app.models.library import Equipment
from app.models.plans import SavedPlan
from app.nutrition.defaults import LOWEST_CALORIE_FLOOR

LIBRARY = read_library()
REQUEST = {
    "store": "aldi",
    "budget_cents": 6000,
    "meals": 6,
    "equipment": [item.value for item in Equipment],
    "skill": "confident",
    "targets": {"kcal": 2000, "protein_g": 100},
}


SOUP = LIBRARY.recipes[0].model_copy(update={"id": -1, "slug": "ai-soup", "is_ai_draft": True})


class FakeStore:
    def __init__(self) -> None:
        self.saved: dict[UUID, SavedPlan] = {}

    def save(self, plan: SavedPlan) -> UUID:
        plan_id = uuid4()
        self.saved[plan_id] = plan
        return plan_id

    def load(self, plan_id: UUID) -> SavedPlan | None:
        return self.saved.get(plan_id)


@pytest.fixture
def store() -> Iterator[FakeStore]:
    fake = FakeStore()
    app.dependency_overrides[plan_store] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
def client(store: FakeStore) -> TestClient:
    return TestClient(app)


def test_a_plan_comes_back_under_budget_and_labeled(client: TestClient) -> None:
    plan = client.post("/plans", json=REQUEST).json()["plan"]

    assert plan["total_cents"] <= 6000
    assert plan["price_label"] == "estimated, before tax"
    assert sum(recipe["meals"] for recipe in plan["recipes"]) == 6
    assert plan["total_cents"] == sum(item["total_cents"] for item in plan["shopping_list"])


def test_allergy_plans_carry_the_label_warning(client: TestClient) -> None:
    plan = client.post("/plans", json=REQUEST | {"allergies": ["milk"]}).json()["plan"]
    used = {item["slug"] for recipe in plan["recipes"] for item in recipe["recipe"]["ingredients"]}

    assert any("Check the package label" in notice for notice in plan["notices"])
    assert all("milk" not in LIBRARY.ingredients[slug].allergens for slug in used)


def test_impossible_budget_names_one_that_works(client: TestClient) -> None:
    body = client.post("/plans", json=REQUEST | {"budget_cents": 100}).json()
    retry = client.post("/plans", json=REQUEST | {"budget_cents": body["smallest_budget_cents"]})

    assert body["plan"] is None
    assert retry.json()["plan"] is not None


def test_nothing_fits_is_explained(client: TestClient) -> None:
    body = client.post("/plans", json=REQUEST | {"max_minutes": 1}).json()

    assert body["plan"] is None
    assert "No recipes fit" in body["message"]


@pytest.mark.parametrize(
    "changes",
    [
        {"targets": {"kcal": LOWEST_CALORIE_FLOOR - 1, "protein_g": 100}},
        {"store": "kroger"},
        {"liked": ["unicorn"]},
        {"meals": 0},
        {"weight_kg": 70},
    ],
)
def test_bad_requests_are_rejected(client: TestClient, changes: dict[str, object]) -> None:
    assert client.post("/plans", json=REQUEST | changes).status_code == 422


def test_shared_plan_has_the_same_recipes(client: TestClient) -> None:
    created = client.post("/plans", json=REQUEST).json()["plan"]
    shared = client.get(f"/plans/{created['id']}").json()["plan"]

    def meals(plan: dict) -> dict[str, int]:
        return {item["recipe"]["slug"]: item["meals"] for item in plan["recipes"]}

    assert meals(shared) == meals(created)
    assert shared["total_cents"] <= created["total_cents"]


def test_shared_plan_says_when_it_went_over_budget(client: TestClient, store: FakeStore) -> None:
    plan_id = UUID(client.post("/plans", json=REQUEST).json()["plan"]["id"])
    store.saved[plan_id] = store.saved[plan_id].model_copy(update={"budget_cents": 1})

    notices = client.get(f"/plans/{plan_id}").json()["plan"]["notices"]
    assert any("over the budget" in notice for notice in notices)


def test_missing_and_changed_plans(client: TestClient, store: FakeStore) -> None:
    plan_id = UUID(client.post("/plans", json=REQUEST).json()["plan"]["id"])
    store.saved[plan_id] = store.saved[plan_id].model_copy(update={"recipes": {"gone": 6}})

    assert client.get(f"/plans/{uuid4()}").status_code == 404
    assert client.get(f"/plans/{plan_id}").status_code == 409


def test_plan_still_works_when_it_cannot_be_saved() -> None:
    app.dependency_overrides[plan_store] = lambda: PlanStore(SecretStr(""))
    try:
        plan = TestClient(app).post("/plans", json=REQUEST).json()["plan"]
    finally:
        app.dependency_overrides.clear()

    assert plan["id"] is None


def test_body_stats_are_not_logged_or_returned(caplog: pytest.LogCaptureFixture) -> None:
    body = {"sex": "man", "age": 33, "height_cm": 187.5, "weight_kg": 91.25, "activity": "light"}
    with caplog.at_level(logging.DEBUG):
        response = TestClient(app).post("/targets", json={"goal": "cut", "body": body})

    assert response.json()["daily"]["kcal"] >= 1500
    assert "187.5" not in caplog.text + response.text
    assert "91.25" not in caplog.text + response.text


def test_database_round_trip_keeps_no_prices_or_targets(database_url: str) -> None:
    with psycopg.connect(database_url, autocommit=True) as connection:
        migrate(connection)
        seed(connection, LIBRARY, {slug: make_facts() for slug in LIBRARY.ingredients})
        columns = connection.execute(
            "select column_name from information_schema.columns "
            "where table_name in ('plans', 'plan_recipes')"
        ).fetchall()
    plan = SavedPlan(
        store="kroger",
        location_id="01400943",
        budget_cents=5000,
        meals=3,
        variety="balanced",
        diets=["halal"],
        allergies=["milk"],
        recipes={"gizdodo": 2, "ai-soup": 1},
        gap_recipes=[SOUP],
    )
    plans = PlanStore(SecretStr(database_url))

    assert plans.load(plans.save(plan)) == plan
    assert plans.load(uuid4()) is None
    assert not [name for (name,) in columns if "price" in name or "kcal" in name]


def test_misses_are_only_listed_when_the_numbers_differ(client: TestClient) -> None:
    request = REQUEST | {"targets": {"kcal": 6000, "protein_g": 700}, "meals_per_day": 1}
    missed = client.post("/plans", json=request).json()["plan"]["missed"]

    assert any(line.startswith("Protein averages") and "under" in line for line in missed)
    assert any(line.startswith("Calories average") for line in missed)


NARROW = REQUEST | {"equipment": ["air_fryer"], "meals": 2, "variety": "max"}


def use_gemini(*replies: dict | int) -> FakeGemini:
    fake = FakeGemini(replies)
    maker = GapRecipes(fake.client, LIBRARY, read_nutrition())
    app.dependency_overrides[gap_recipes] = lambda: maker
    return fake


def air_fryer_draft() -> dict:
    source = next(item for item in LIBRARY.recipes if item.slug == "crispy-chicken-burger")
    hidden = {"id", "slug", "group", "photo_url", "photo_credit", "is_ai_draft"}
    return source.model_dump(mode="json", exclude=hidden) | {"name": "Drafted burger"}


def test_gap_recipes_fill_a_short_library_and_survive_sharing(client: TestClient) -> None:
    use_gemini(says({"recipes": [air_fryer_draft()]}))
    wanted = NARROW | {"adult_confirmed": True, "meals": 3}
    plan = client.post("/plans", json=wanted).json()["plan"]
    drafts = [item["recipe"] for item in plan["recipes"] if item["recipe"]["is_ai_draft"]]
    shared = client.get(f"/plans/{plan['id']}").json()["plan"]

    assert [item["name"] for item in drafts] == ["Drafted burger"]
    assert any("AI" in notice for notice in plan["notices"])
    assert any(item["recipe"]["is_ai_draft"] for item in shared["recipes"])


@pytest.mark.parametrize(
    "request_body", [NARROW, REQUEST | {"adult_confirmed": True}], ids=["not adult", "enough"]
)
def test_gemini_is_not_called(client: TestClient, request_body: dict[str, object]) -> None:
    fake = use_gemini()

    assert client.post("/plans", json=request_body).json()["plan"]
    assert fake.requests == []


def test_plan_falls_back_to_the_library_when_gemini_is_down(client: TestClient) -> None:
    use_gemini(503)

    assert client.post("/plans", json=NARROW | {"adult_confirmed": True}).json()["plan"]


def test_preferences_work_without_ai(client: TestClient) -> None:
    body = client.post("/preferences/parse", json={"text": "no eggs"}).json()

    assert body["suggested_allergies"] == ["eggs"]
    assert body["used_ai"] is False
