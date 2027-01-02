import psycopg
from pydantic import SecretStr

CONNECT_TIMEOUT_SECONDS = 5


def connect(database_url: SecretStr) -> psycopg.Connection:
    url = database_url.get_secret_value()
    if not url:
        raise psycopg.OperationalError("DATABASE_URL is empty")
    return psycopg.connect(url, connect_timeout=CONNECT_TIMEOUT_SECONDS)
