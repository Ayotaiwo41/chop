from collections.abc import Iterator

import pixeltable_pgserver
import psycopg
import pytest

from app.api.limits import limiter


@pytest.fixture(scope="module")
def database_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    server = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("postgres"))
    with psycopg.connect(server.get_uri(), autocommit=True) as connection:
        connection.execute("create role anon")
        connection.execute("create role authenticated")
        connection.execute("create schema auth")
        connection.execute("create table auth.users (id uuid primary key)")
    yield server.get_uri()
    server.cleanup()


@pytest.fixture(autouse=True)
def fresh_limits() -> None:
    limiter.clear()
