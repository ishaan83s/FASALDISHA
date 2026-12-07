"""
Safe PostgreSQL & SQLite Idempotent Migration / Catalog Initialization CLI.

Usage (from `backend/`):
    DATABASE_URL="postgresql://..." python -m scripts.db_migrate
    DATABASE_URL="postgresql://..." python -m scripts.db_migrate --check-only
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import inspect, text
from sqlalchemy.orm import sessionmaker

from app.config.redaction import mask_database_url, redact_secrets
from app.config.settings import settings
from app.db.models import (
    CommodityModel,
    DistrictModel,
    MandiModel,
    MandiPriceModel,
    MarketRefreshRunModel,
    StateModel,
)
from app.db.seed.seed_data import seed_database
from app.db.session import create_configured_engine, get_applied_migrations, init_db


def inspect_database_summary(database_url: str) -> dict:
    """Return non-sensitive schema migration and row count summary for `database_url`."""
    eng = create_configured_engine(database_url=database_url)
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
            dialect_name = conn.dialect.name
            has_states = inspect(conn).has_table("states")
        migrations = get_applied_migrations(eng)
        counts = {}
        if has_states:
            SessionCls = sessionmaker(autocommit=False, autoflush=False, bind=eng)
            with SessionCls() as db:
                counts = {
                    "states": db.query(StateModel).count(),
                    "districts": db.query(DistrictModel).count(),
                    "commodities": db.query(CommodityModel).count(),
                    "mandis": db.query(MandiModel).count(),
                    "real_quotes": (
                        db.query(MandiPriceModel)
                        .filter(MandiPriceModel.source_classification.in_(("REAL", "CACHED_REAL")))
                        .count()
                    ),
                    "seeded_quotes": (
                        db.query(MandiPriceModel)
                        .filter(MandiPriceModel.source_classification == "SEEDED")
                        .count()
                    ),
                    "refresh_runs": db.query(MarketRefreshRunModel).count(),
                }
        return {
            "status": "OK",
            "dialect": dialect_name,
            "database_url": mask_database_url(database_url),
            "applied_migrations": migrations,
            "counts": counts,
        }
    finally:
        eng.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize schema, apply versioned migrations idempotently, and seed FasalDisha catalog."
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Optional explicit database URL override (defaults to DATABASE_URL env/settings).",
    )
    parser.add_argument(
        "--skip-seed",
        action="store_true",
        help="Only run schema creation and versioned migrations without catalog seeding.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Inspect connectivity, applied migrations, and row counts without mutating the database.",
    )
    args = parser.parse_args(argv)

    db_url = args.database_url if args.database_url is not None else settings.DATABASE_URL
    try:
        newly_applied: list[str] = []
        if not args.check_only:
            eng = create_configured_engine(database_url=db_url)
            try:
                newly_applied = init_db(target_engine=eng)
                if not args.skip_seed:
                    seed_database(target_engine=eng)
            finally:
                eng.dispose()

        summary = inspect_database_summary(db_url)
        summary["newly_applied_migrations"] = newly_applied
        summary["mode"] = "CHECK_ONLY" if args.check_only else "MIGRATED"
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as exc:
        err = {
            "status": "FAILED",
            "database_url": mask_database_url(db_url),
            "error": redact_secrets(str(exc), secret=db_url),
        }
        print(json.dumps(err, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
