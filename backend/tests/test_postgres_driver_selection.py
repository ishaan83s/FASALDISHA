"""Keep runtime driver selection aligned with the installed PostgreSQL driver."""
import pytest
from sqlalchemy.engine import make_url

from app.db.session import build_database_engine_config


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg2"])
def test_postgres_driver_is_explicit_and_preserves_connection_options(scheme):
    url, _ = build_database_engine_config(
        f"{scheme}://test_user:test%40password@localhost/test_db?sslmode=verify-full&channel_binding=require"
    )
    parsed = make_url(url)
    assert parsed.drivername == "postgresql+psycopg2"
    assert parsed.password == "test@password"
    assert parsed.query["sslmode"] == "verify-full"
    assert parsed.query["channel_binding"] == "require"
