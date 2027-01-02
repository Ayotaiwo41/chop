import time
from collections.abc import Iterator
from uuid import UUID, uuid4

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from factories import make_facts
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.accounts import account_store
from app.api.auth import issuer, signing_keys
from app.db.accounts import AccountStore
from app.db.library import read_library
from app.db.plans import PlanStore
from app.db.seed import migrate, seed
from app.main import app
from app.models.plans import SavedPlan

LIBRARY = read_library()
ISSUER = "https://project.test/auth/v1"
KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


class Keys:
    def get_signing_key_from_jwt(self, token: str) -> jwt.PyJWK:
        jwt.get_unverified_header(token)
        public = jwt.algorithms.ECAlgorithm.to_jwk(KEY.public_key(), as_dict=True)
        return jwt.PyJWK(public | {"alg": "ES256"})


def token(user: UUID, key: ec.EllipticCurvePrivateKey = KEY, **changes: object) -> str:
    claims = {
        "sub": str(user),
        "aud": "authenticated",
        "iss": ISSUER,
        "exp": time.time() + 60,
    } | changes
    return jwt.encode(claims, key, algorithm="ES256")


def as_user(user: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(user)}"}


@pytest.fixture(scope="module")
def database(database_url: str) -> str:
    with psycopg.connect(database_url, autocommit=True) as connection:
        migrate(connection)
        seed(connection, LIBRARY, {slug: make_facts() for slug in LIBRARY.ingredients})
    return database_url


@pytest.fixture
def client(database: str) -> Iterator[TestClient]:
    app.dependency_overrides |= {
        issuer: lambda: ISSUER,
        signing_keys: Keys,
        account_store: lambda: AccountStore(SecretStr(database)),
    }
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def people(database: str) -> tuple[UUID, UUID]:
    pair = uuid4(), uuid4()
    with psycopg.connect(database) as connection:
        for user in pair:
            connection.execute("insert into auth.users (id) values (%s)", [user])
    return pair


@pytest.fixture
def plan_id(database: str) -> UUID:
    return PlanStore(SecretStr(database)).save(
        SavedPlan(
            store="aldi",
            location_id=None,
            budget_cents=5000,
            meals=3,
            variety="balanced",
            diets=[],
            allergies=["milk"],
            recipes={"gizdodo": 3},
        )
    )


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "nonsense",
        token(uuid4(), OTHER_KEY),
        token(uuid4(), exp=time.time() - 1),
        token(uuid4(), iss="https://someone-else.test/auth/v1"),
        token(uuid4(), aud="anon"),
        jwt.encode({"sub": str(uuid4()), "aud": "authenticated", "iss": ISSUER}, KEY, "ES256"),
        jwt.encode({"sub": str(uuid4())}, "", algorithm="none"),
    ],
    ids=["none", "nonsense", "forged", "expired", "other site", "anon", "no expiry", "unsigned"],
)
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/me/saved"),
        ("PUT", f"/me/plans/{uuid4()}"),
        ("DELETE", f"/me/plans/{uuid4()}"),
        ("PUT", "/me/recipes/gizdodo"),
        ("DELETE", "/me/recipes/gizdodo"),
        ("DELETE", "/me"),
    ],
)
def test_nothing_opens_without_a_real_sign_in(
    client: TestClient, bad: str | None, method: str, path: str
) -> None:
    headers = {"Authorization": f"Bearer {bad}"} if bad else {}
    assert client.request(method, path, headers=headers).status_code == 401


def test_each_person_sees_only_their_own_things(
    client: TestClient, people: tuple[UUID, UUID], plan_id: UUID
) -> None:
    me, someone = map(as_user, people)
    for _ in range(2):
        assert client.put(f"/me/plans/{plan_id}", headers=me).status_code == 204
        assert client.put("/me/recipes/gizdodo", headers=me).status_code == 204

    mine = client.get("/me/saved", headers=me).json()
    assert [(item["id"], item["recipes"]) for item in mine["plans"]] == [
        (str(plan_id), ["Gizdodo"])
    ]
    assert [item["recipe"]["slug"] for item in mine["favorites"]] == ["gizdodo"]
    assert client.get("/me/saved", headers=someone).json() == {"plans": [], "favorites": []}

    client.delete(f"/me/plans/{plan_id}", headers=someone)
    client.delete("/me/recipes/gizdodo", headers=someone)
    assert client.get("/me/saved", headers=me).json() == mine

    client.delete(f"/me/plans/{plan_id}", headers=me)
    client.delete("/me/recipes/gizdodo", headers=me)
    assert client.get("/me/saved", headers=me).json() == {"plans": [], "favorites": []}


def test_unknown_things_cannot_be_saved(client: TestClient, people: tuple[UUID, UUID]) -> None:
    me = as_user(people[0])
    assert client.put(f"/me/plans/{uuid4()}", headers=me).status_code == 404
    assert client.put("/me/recipes/unicorn-stew", headers=me).status_code == 404


def test_deleting_an_account_removes_its_things_and_nothing_else(
    client: TestClient, people: tuple[UUID, UUID], plan_id: UUID, database: str
) -> None:
    me, someone = map(as_user, people)
    for headers in (me, someone):
        client.put(f"/me/plans/{plan_id}", headers=headers)
        client.put("/me/recipes/gizdodo", headers=headers)

    assert client.delete("/me", headers=me).status_code == 204

    assert client.get("/me/saved", headers=me).json() == {"plans": [], "favorites": []}
    assert client.put("/me/recipes/gizdodo", headers=me).status_code == 401
    assert len(client.get("/me/saved", headers=someone).json()["plans"]) == 1
    assert PlanStore(SecretStr(database)).load(plan_id)


def test_says_so_when_the_database_is_down(client: TestClient, people: tuple[UUID, UUID]) -> None:
    app.dependency_overrides[account_store] = lambda: AccountStore(SecretStr(""))
    assert client.get("/me/saved", headers=as_user(people[0])).status_code == 503


def test_sign_in_is_off_until_it_is_set_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPABASE_URL", "")
    response = TestClient(app).get("/me/saved", headers={"Authorization": "Bearer x"})
    assert response.status_code == 503
