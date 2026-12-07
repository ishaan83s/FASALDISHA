"""
SQLAlchemy Session and Database Engine Setup.
SSOT Reference: 04_DATABASE_CONTRACT.md
"""
import logging
from typing import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.config.settings import settings

logger = logging.getLogger("fasaldisha.db")


def normalize_database_url(database_url: str) -> str:
    """Normalize PaaS/Render `postgres://` URLs to SQLAlchemy-compatible `postgresql://`."""
    cleaned = (database_url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


_DATABASE_URL = normalize_database_url(settings.DATABASE_URL)

connect_args = {}
if _DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    _DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=not _DATABASE_URL.startswith("sqlite"),
    echo=False,
    future=True,
)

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


def init_db() -> None:
    """Create all tables in the configured database and run idempotent compatibility migrations."""
    Base.metadata.create_all(bind=engine)
    try:
        with engine.connect() as conn:
            if conn.dialect.name in {"sqlite", "postgresql"}:
                _apply_schema_compatibility_migration(conn)
            conn.commit()
    except Exception as exc:
        logger.error("Failed to execute database schema compatibility migration: %s", exc)
        raise RuntimeError(f"Database schema compatibility migration failed: {exc}") from exc
