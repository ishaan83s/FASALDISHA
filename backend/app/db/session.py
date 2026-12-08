"""
SQLAlchemy Session, PostgreSQL Connection/SSL/Pool Configuration, and Versioned Idempotent Migrations.
SSOT Reference: 04_DATABASE_CONTRACT.md
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, Generator, List, Optional, Tuple
from sqlalchemy import DateTime, bindparam, create_engine, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.config.redaction import mask_database_url, redact_secrets
from app.config.settings import settings

logger = logging.getLogger("fasaldisha.db")

ALLOWED_SSL_MODES = {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}
_LOCAL_POSTGRES_HOSTS = {"localhost", "127.0.0.1", "::1"}


def normalize_database_url(database_url: str) -> str:
    """Normalize PaaS/Render/Neon `postgres://` URLs to SQLAlchemy-compatible `postgresql://`."""
    cleaned = (database_url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


def build_database_engine_config(
    database_url: str,
    ssl_mode: str = "",
    ssl_root_cert: str = "",
    connect_timeout_seconds: int = 10,
    pool_size: int = 5,
    max_overflow: int = 5,
    pool_timeout_seconds: int = 15,
    pool_recycle_seconds: int = 300,
) -> Tuple[str, Dict[str, Any]]:
    """
    Validate database URL and return `(normalized_url, create_engine_kwargs)`.

    Strictly refuses empty or malformed database URLs and never falls back silently to SQLite
    when PostgreSQL is configured. Applies SSL and Neon autosuspend-safe pooling bounds for PostgreSQL.
    """
    normalized = normalize_database_url(database_url)
    if not normalized:
        raise ValueError("DATABASE_URL is empty; refusing silent SQLite fallback.")

    try:
        parsed = make_url(normalized)
    except Exception as exc:
        raise ValueError(f"Invalid DATABASE_URL ({mask_database_url(normalized)}): {redact_secrets(str(exc))}") from exc

    driver = (parsed.drivername or "").lower()
    if driver.startswith("sqlite"):
        return normalized, {
            "connect_args": {"check_same_thread": False},
            "pool_pre_ping": False,
            "echo": False,
            "future": True,
        }

    if not driver.startswith("postgresql"):
        raise ValueError(
            f"Unsupported database dialect '{driver}' in DATABASE_URL ({mask_database_url(normalized)}); "
            "expected sqlite or postgresql."
        )

    if not parsed.host or not parsed.database:
        raise ValueError(
            f"Incomplete PostgreSQL DATABASE_URL ({mask_database_url(normalized)}); "
            "host and database name are required and silent SQLite fallback is disabled."
        )

    # Match requirements.txt explicitly. SQLAlchemy 2.1 changed the driver
    # selected by a bare postgresql:// URL from psycopg2 to psycopg (v3).
    if driver == "postgresql":
        normalized = parsed.set(drivername="postgresql+psycopg2").render_as_string(
            hide_password=False
        )

    connect_args: Dict[str, Any] = {}
    url_sslmode = parsed.query.get("sslmode")
    configured_sslmode = (ssl_mode or "").strip().lower()

    if url_sslmode is not None:
        raw_mode = str(url_sslmode).strip().lower()
        if raw_mode not in ALLOWED_SSL_MODES:
            raise ValueError(f"Unsupported PostgreSQL sslmode '{raw_mode}' in DATABASE_URL.")
    elif configured_sslmode:
        if configured_sslmode not in ALLOWED_SSL_MODES:
            raise ValueError(f"Unsupported DB_SSL_MODE '{configured_sslmode}'.")
        connect_args["sslmode"] = configured_sslmode
    else:
        is_local = (parsed.host or "").strip().lower() in _LOCAL_POSTGRES_HOSTS
        if not is_local:
            connect_args["sslmode"] = "require"

    if ssl_root_cert and ssl_root_cert.strip():
        connect_args["sslrootcert"] = ssl_root_cert.strip()

    if "connect_timeout" not in parsed.query:
        connect_args["connect_timeout"] = max(1, int(connect_timeout_seconds))

    return normalized, {
        "connect_args": connect_args,
        "pool_pre_ping": True,
        "pool_size": max(1, int(pool_size)),
        "max_overflow": max(0, int(max_overflow)),
        "pool_timeout": max(1, int(pool_timeout_seconds)),
        "pool_recycle": max(30, int(pool_recycle_seconds)),
        "pool_use_lifo": True,
        "echo": False,
        "future": True,
    }


def create_configured_engine(
    database_url: Optional[str] = None,
    ssl_mode: Optional[str] = None,
    ssl_root_cert: Optional[str] = None,
    connect_timeout_seconds: Optional[int] = None,
    pool_size: Optional[int] = None,
    max_overflow: Optional[int] = None,
    pool_timeout_seconds: Optional[int] = None,
    pool_recycle_seconds: Optional[int] = None,
) -> Engine:
    """Build a SQLAlchemy Engine with validated URL, SSL options, and bounded pool behavior."""
    raw_url = settings.DATABASE_URL if database_url is None else database_url
    normalized, engine_kwargs = build_database_engine_config(
        database_url=raw_url,
        ssl_mode=settings.DB_SSL_MODE if ssl_mode is None else ssl_mode,
        ssl_root_cert=settings.DB_SSL_ROOT_CERT if ssl_root_cert is None else ssl_root_cert,
        connect_timeout_seconds=(
            settings.DB_CONNECT_TIMEOUT_SECONDS
            if connect_timeout_seconds is None
            else connect_timeout_seconds
        ),
        pool_size=settings.DB_POOL_SIZE if pool_size is None else pool_size,
        max_overflow=settings.DB_MAX_OVERFLOW if max_overflow is None else max_overflow,
        pool_timeout_seconds=(
            settings.DB_POOL_TIMEOUT_SECONDS if pool_timeout_seconds is None else pool_timeout_seconds
        ),
        pool_recycle_seconds=(
            settings.DB_POOL_RECYCLE_SECONDS if pool_recycle_seconds is None else pool_recycle_seconds
        ),
    )
    return create_engine(normalized, **engine_kwargs)


_DATABASE_URL, _ENGINE_KWARGS = build_database_engine_config(
    database_url=settings.DATABASE_URL,
    ssl_mode=settings.DB_SSL_MODE,
    ssl_root_cert=settings.DB_SSL_ROOT_CERT,
    connect_timeout_seconds=settings.DB_CONNECT_TIMEOUT_SECONDS,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout_seconds=settings.DB_POOL_TIMEOUT_SECONDS,
    pool_recycle_seconds=settings.DB_POOL_RECYCLE_SECONDS,
)

engine = create_engine(_DATABASE_URL, **_ENGINE_KWARGS)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Dependency for obtaining database sessions in API routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _column_names(conn, table_name: str) -> set[str]:
    inspector = inspect(conn)
    return {col["name"] for col in inspector.get_columns(table_name)}


def _apply_schema_compatibility_migration(conn) -> None:
    """Add new nullable/defaulted columns and indexes idempotently on SQLite or PostgreSQL."""
    dialect_name = conn.dialect.name
    timestamp_type = "DATETIME" if dialect_name == "sqlite" else "TIMESTAMP"

    dist_cols = _column_names(conn, "districts")
    if "latitude" not in dist_cols:
        conn.execute(text("ALTER TABLE districts ADD COLUMN latitude FLOAT"))
    if "longitude" not in dist_cols:
        conn.execute(text("ALTER TABLE districts ADD COLUMN longitude FLOAT"))

    price_cols = _column_names(conn, "mandi_prices")
    if "provider_market_name" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN provider_market_name VARCHAR(150)"))
    if "provider_market_id" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN provider_market_id VARCHAR(50)"))
    if "variety" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN variety VARCHAR(100) NOT NULL DEFAULT ''"))
    if "grade" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN grade VARCHAR(100) NOT NULL DEFAULT ''"))
    if "unit" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN unit VARCHAR(30) NOT NULL DEFAULT 'INR/quintal'"))
    if "unit_provenance" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN unit_provenance VARCHAR(40)"))
    if "source" not in price_cols:
        conn.execute(text("ALTER TABLE mandi_prices ADD COLUMN source VARCHAR(100) NOT NULL DEFAULT 'SEEDED'"))
    if "fetched_at" not in price_cols:
        conn.execute(text(f"ALTER TABLE mandi_prices ADD COLUMN fetched_at {timestamp_type}"))

    conn.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_mandi_price_observation "
            "ON mandi_prices (mandi_id, commodity_id, price_date, variety, grade, unit, source)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_price_live_lookup "
            "ON mandi_prices (commodity_id, mandi_id, source_classification, price_date)"
        )
    )


def _ensure_migrations_table(conn) -> None:
    timestamp_type = "DATETIME" if conn.dialect.name == "sqlite" else "TIMESTAMP"
    conn.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS schema_migrations ("
            f"version VARCHAR(64) PRIMARY KEY, "
            f"description VARCHAR(255) NOT NULL, "
            f"applied_at {timestamp_type} NOT NULL)"
        )
    )


def _apply_refresh_coordination_migration(conn) -> None:
    timestamp_type = "DATETIME" if conn.dialect.name == "sqlite" else "TIMESTAMP"
    conn.execute(
        text(
            f"CREATE TABLE IF NOT EXISTS market_refresh_leases ("
            f"lock_name VARCHAR(100) PRIMARY KEY, "
            f"owner_id VARCHAR(100) NOT NULL, "
            f"acquired_at {timestamp_type} NOT NULL, "
            f"expires_at {timestamp_type} NOT NULL)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_price_fetched_at "
            "ON mandi_prices (fetched_at)"
        )
    )
    conn.execute(
        text(
            "CREATE INDEX IF NOT EXISTS idx_refresh_provider_status_started "
            "ON market_refresh_runs (provider, status, started_at)"
        )
    )


MIGRATION_STEPS = (
    (
        "0001_initial_compatibility_schema",
        "Add district coordinates, live quote provenance columns, and quote lookup indexes",
        _apply_schema_compatibility_migration,
    ),
    (
        "0002_refresh_leases_and_lookup_indexes",
        "Add DB-backed refresh coordination leases and fetched_at/refresh history indexes",
        _apply_refresh_coordination_migration,
    ),
)


def _apply_versioned_migrations(conn) -> List[str]:
    """Run unapplied schema migrations non-destructively and record them in `schema_migrations`."""
    _ensure_migrations_table(conn)
    applied = {
        row[0]
        for row in conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
    }
    newly_applied: List[str] = []
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    for version, description, handler in MIGRATION_STEPS:
        if version in applied:
            continue
        handler(conn)
        conn.execute(
            text(
                "INSERT INTO schema_migrations (version, description, applied_at) "
                "VALUES (:version, :description, :applied_at)"
            ).bindparams(bindparam("applied_at", type_=DateTime)),
            {"version": version, "description": description, "applied_at": now_utc},
        )
        newly_applied.append(version)
    return newly_applied


def get_applied_migrations(target_engine: Optional[Engine] = None) -> List[str]:
    """Return applied schema migration version IDs ordered lexicographically."""
    eng = target_engine or engine
    with eng.connect() as conn:
        inspector = inspect(conn)
        if not inspector.has_table("schema_migrations"):
            return []
        rows = conn.execute(
            text("SELECT version FROM schema_migrations ORDER BY version ASC")
        ).fetchall()
        return [str(row[0]) for row in rows]


def init_db(target_engine: Optional[Engine] = None) -> List[str]:
    """Create missing tables and run versioned idempotent migrations without dropping or resetting data."""
    eng = target_engine or engine
    try:
        Base.metadata.create_all(bind=eng)
        with eng.connect() as conn:
            applied: List[str] = []
            if conn.dialect.name in {"sqlite", "postgresql"}:
                applied = _apply_versioned_migrations(conn)
            conn.commit()
            return applied
    except Exception as exc:
        safe_err = redact_secrets(str(exc))
        logger.error("Failed to execute database schema compatibility migration: %s", safe_err)
        raise RuntimeError(f"Database schema compatibility migration failed: {safe_err}") from exc
