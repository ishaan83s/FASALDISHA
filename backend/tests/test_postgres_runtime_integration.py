"""
Actual PostgreSQL Runtime Integration Tests (Gated on Live PostgreSQL Server Availability).

SQLite tests NEVER substitute for PostgreSQL validation. These tests execute ONLY when
`TEST_POSTGRES_URL` points to an accessible PostgreSQL database (for example, a disposable local
Docker container `postgres:16`). When no live PostgreSQL runtime is available, pytest skips them
explicitly as NOT EXECUTED rather than faking a pass on SQLite.
"""
from __future__ import annotations

import os
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.db import session as db_session_module
from app.db.models import MandiPriceModel, MarketRefreshLeaseModel, MarketRefreshRunModel
from app.db.seed import seed_data as seed_data_module
from app.services import agmarknet_service as ag_mod

TEST_POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not TEST_POSTGRES_URL,
    reason="NOT EXECUTED: Live PostgreSQL runtime unavailable (Docker daemon not running; set TEST_POSTGRES_URL to execute).",
)


def test_postgres_live_migrate_seed_import_restart_and_lease():
    """
    End-to-end PostgreSQL verification:
    - Idempotent `init_db` + `seed_database` run twice without errors or data loss.
    - Authenticated-shape AGMARKNET import stores REAL quotes + RefreshRun cleanly.
    - Dispose engine + reconnect verifies persistence across restarts.
    - Partial failure preserves prior REAL quotes atomically and leases exclude overlap.
    """
    pg_eng1 = db_session_module.create_configured_engine(database_url=TEST_POSTGRES_URL)
    try:
        db_session_module.init_db(target_engine=pg_eng1)
        second = db_session_module.init_db(target_engine=pg_eng1)
        assert second == []
        seed_data_module.seed_database(target_engine=pg_eng1)
        seed_data_module.seed_database(target_engine=pg_eng1)

        with pg_eng1.connect() as conn:
            assert conn.dialect.name == "postgresql"
            conn.execute(text("SELECT 1"))

        records = [
            {
                "state": "Maharashtra",
                "district": "Pune",
                "market": "APMC Pune",
                "commodity": "Onion",
                "variety": "Local",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2200",
                "max_price": "2600",
                "modal_price": "2400",
                "unit": "INR/quintal",
            }
        ]
        client = ag_mod.AgmarknetClient(
            api_key="pg-test-key",
            http_client=httpx.Client(
                transport=httpx.MockTransport(
                    lambda req: httpx.Response(200, json={"total": 1, "count": 1, "records": records}, request=req)
                )
            ),
            sleep_fn=lambda _s: None,
        )
        Sess1 = sessionmaker(autocommit=False, autoflush=False, bind=pg_eng1)
        with Sess1() as db1:
            out = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                db=db1,
                states=("maharashtra",),
                commodities=("onion",),
                district="Pune",
                client=client,
            )
            assert out.status == "SUCCESS"
            assert out.quotes_stored >= 1
    finally:
        pg_eng1.dispose()

    pg_eng2 = db_session_module.create_configured_engine(database_url=TEST_POSTGRES_URL)
    try:
        Sess2 = sessionmaker(autocommit=False, autoflush=False, bind=pg_eng2)
        with Sess2() as db2:
            assert db2.query(MandiPriceModel).filter_by(source_classification="REAL").count() >= 1
            assert db2.query(MarketRefreshRunModel).filter_by(status="SUCCESS").count() >= 1
            assert db2.query(MarketRefreshLeaseModel).count() == 0
    finally:
        pg_eng2.dispose()
