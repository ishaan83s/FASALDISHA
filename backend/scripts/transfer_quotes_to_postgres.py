"""
Safe Optional Transfer CLI: Copy Verified REAL Mandi Quotes & Refresh History into PostgreSQL.

Recommended morning rollout path for clean fresh databases is initializing PostgreSQL with
`python -m scripts.db_migrate` and running authentic live import (`python -m scripts.refresh_mandi_prices`).
Use this optional tool ONLY when migrating verified existing REAL quotes from an isolated SQLite DB:
- Dry-run is the DEFAULT (`--execute` is required to commit any writes).
- Strictly transfers `REAL` / `CACHED_REAL` quotes (`source != 'SEEDED'`, `fetched_at IS NOT NULL`)
  and `MarketRefreshRunModel` history; NEVER promotes or copies `SEEDED` demo rows as `REAL`.
- Refuses identical source/destination URLs and redacts all credentials in logs/output.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
import sys
from typing import Dict, Any

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.orm import sessionmaker

from app.config.redaction import mask_database_url, redact_secrets
from app.db.models import MandiModel, MandiPriceModel, MarketRefreshRunModel
from app.db.seed.seed_data import seed_database
from app.db.session import create_configured_engine, init_db, normalize_database_url
from app.services.agmarknet_service import normalize_whitespace


def _quote_key(row: MandiPriceModel) -> tuple:
    return (
        row.mandi_id,
        row.commodity_id,
        row.price_date,
        normalize_whitespace(row.variety).lower(),
        normalize_whitespace(row.grade).lower(),
        row.unit,
        row.source,
    )


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def transfer_real_quotes(
    source_url: str,
    target_url: str,
    execute: bool = False,
    allow_non_postgres: bool = False,
    abort_if_target_nonempty: bool = False,
) -> Dict[str, Any]:
    """Inspect or idempotently copy verified REAL quotes and refresh history from source to target."""
    src_norm = normalize_database_url(source_url)
    dst_norm = normalize_database_url(target_url)
    if not src_norm or not dst_norm:
        raise ValueError("Both source_url and target_url must be provided.")
    if src_norm == dst_norm:
        raise ValueError("Refusing transfer where source and destination resolve to the same database.")
    if not allow_non_postgres and not dst_norm.startswith("postgresql"):
        raise ValueError(
            "Destination URL must be PostgreSQL (pass --allow-non-postgres only for isolated local tests)."
        )

    src_engine = create_configured_engine(database_url=src_norm)
    dst_engine = create_configured_engine(database_url=dst_norm)
    try:
        SrcSession = sessionmaker(autocommit=False, autoflush=False, bind=src_engine)
        DstSession = sessionmaker(autocommit=False, autoflush=False, bind=dst_engine)

        if execute:
            init_db(target_engine=dst_engine)
            seed_database(target_engine=dst_engine)

        with SrcSession() as src_db:
            real_rows = (
                src_db.query(MandiPriceModel)
                .filter(
                    MandiPriceModel.source_classification.in_(("REAL", "CACHED_REAL")),
                    MandiPriceModel.source != "SEEDED",
                    MandiPriceModel.fetched_at.isnot(None),
                )
                .all()
            )
            seeded_ignored = (
                src_db.query(MandiPriceModel)
                .filter(MandiPriceModel.source_classification == "SEEDED")
                .count()
            )
            src_runs = src_db.query(MarketRefreshRunModel).all()
            src_db.expunge_all()

        inserted_quotes = 0
        updated_quotes = 0
        skipped_older_quotes = 0
        skipped_missing_mandi = 0
        inserted_runs = 0
        existing_runs = 0

        with DstSession() as dst_db:
            known_mandis = {r[0] for r in dst_db.query(MandiModel.mandi_id).all()} if execute else set()
            existing_target_real = (
                dst_db.query(MandiPriceModel)
                .filter(
                    MandiPriceModel.source_classification.in_(("REAL", "CACHED_REAL")),
                    MandiPriceModel.source != "SEEDED",
                )
                .all()
            )
            if abort_if_target_nonempty and existing_target_real:
                raise RuntimeError(
                    f"Target database already contains {len(existing_target_real)} REAL quote(s); aborted by --abort-if-target-nonempty."
                )

            target_map = {_quote_key(row): row for row in existing_target_real}
            target_run_ids = {r[0] for r in dst_db.query(MarketRefreshRunModel.run_id).all()}

            for q in real_rows:
                if execute and q.mandi_id not in known_mandis:
                    skipped_missing_mandi += 1
                    continue
                key = _quote_key(q)
                existing = target_map.get(key)
                if existing is not None:
                    src_ft = _as_utc(q.fetched_at)
                    dst_ft = _as_utc(existing.fetched_at)
                    if src_ft is not None and (dst_ft is None or src_ft > dst_ft):
                        updated_quotes += 1
                        if execute:
                            existing.min_price = q.min_price
                            existing.modal_price = q.modal_price
                            existing.max_price = q.max_price
                            existing.provider_market_name = q.provider_market_name
                            existing.provider_market_id = q.provider_market_id
                            existing.unit_provenance = q.unit_provenance
                            existing.fetched_at = q.fetched_at
                    else:
                        skipped_older_quotes += 1
                else:
                    inserted_quotes += 1
                    if execute:
                        dst_db.add(
                            MandiPriceModel(
                                price_id=q.price_id,
                                mandi_id=q.mandi_id,
                                commodity_id=q.commodity_id,
                                price_date=q.price_date,
                                min_price=q.min_price,
                                modal_price=q.modal_price,
                                max_price=q.max_price,
                                source_classification="REAL",
                                provider_market_name=q.provider_market_name,
                                provider_market_id=q.provider_market_id,
                                variety=q.variety,
                                grade=q.grade,
                                unit=q.unit,
                                unit_provenance=q.unit_provenance,
                                source=q.source,
                                fetched_at=q.fetched_at,
                            )
                        )

            for run in src_runs:
                if run.run_id in target_run_ids:
                    existing_runs += 1
                    continue
                inserted_runs += 1
                if execute:
                    dst_db.add(
                        MarketRefreshRunModel(
                            run_id=run.run_id,
                            provider=run.provider,
                            resource_id=run.resource_id,
                            status=run.status,
                            target_state=run.target_state,
                            target_district=run.target_district,
                            target_commodities=list(run.target_commodities or []),
                            pages_fetched=run.pages_fetched,
                            records_fetched=run.records_fetched,
                            quotes_stored=run.quotes_stored,
                            quotes_skipped=run.quotes_skipped,
                            unmapped_markets=list(run.unmapped_markets or []),
                            error_message=redact_secrets(run.error_message or "")[:500] or None,
                            started_at=run.started_at,
                            finished_at=run.finished_at,
                        )
                    )

            if execute:
                dst_db.commit()

        return {
            "status": "EXECUTED" if execute else "DRY_RUN",
            "source_url": mask_database_url(src_norm),
            "target_url": mask_database_url(dst_norm),
            "source_real_quotes_found": len(real_rows),
            "source_seeded_quotes_excluded": seeded_ignored,
            "quotes_to_insert": inserted_quotes,
            "quotes_to_update": updated_quotes,
            "quotes_skipped_same_or_older": skipped_older_quotes,
            "quotes_skipped_missing_catalog_mandi": skipped_missing_mandi,
            "refresh_runs_to_insert": inserted_runs,
            "refresh_runs_already_present": existing_runs,
        }
    finally:
        src_engine.dispose()
        dst_engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Safely transfer verified REAL market quotes and refresh logs to PostgreSQL (DRY-RUN by default)."
    )
    parser.add_argument(
        "--source-url",
        default="sqlite:///./fasal_disha.db",
        help="Source SQLite database URL (default: sqlite:///./fasal_disha.db).",
    )
    parser.add_argument(
        "--target-url",
        default=None,
        help="Explicit destination PostgreSQL URL. Never falls back automatically to source/SQLite.",
    )
    parser.add_argument(
        "--target-from-env",
        action="store_true",
        help="Read destination URL from TARGET_DATABASE_URL (or DATABASE_URL if set to PostgreSQL).",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Commit changes to destination database (without this flag, only a safe dry-run plan runs).",
    )
    parser.add_argument(
        "--allow-non-postgres",
        action="store_true",
        help="Permit non-PostgreSQL destination URL (for isolated test runs only).",
    )
    parser.add_argument(
        "--abort-if-target-nonempty",
        action="store_true",
        help="Abort immediately if destination already holds REAL quotes.",
    )
    args = parser.parse_args(argv)

    target_url = args.target_url
    if not target_url and args.target_from_env:
        target_url = os.getenv("TARGET_DATABASE_URL") or os.getenv("DATABASE_URL")

    if not target_url:
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "error": "Explicit --target-url (or --target-from-env) is required.",
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1

    try:
        report = transfer_real_quotes(
            source_url=args.source_url,
            target_url=target_url,
            execute=args.execute,
            allow_non_postgres=args.allow_non_postgres,
            abort_if_target_nonempty=args.abort_if_target_nonempty,
        )
        print(json.dumps(report, indent=2))
        return 0
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "source_url": mask_database_url(args.source_url),
                    "target_url": mask_database_url(target_url),
                    "error": redact_secrets(str(exc), secret=target_url),
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
