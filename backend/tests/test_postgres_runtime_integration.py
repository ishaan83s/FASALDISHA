"""
Actual PostgreSQL Runtime Integration Tests (Gated on Live PostgreSQL Server Availability).

SQLite tests NEVER substitute for PostgreSQL validation. These tests execute ONLY when
`TEST_POSTGRES_URL` points to an accessible PostgreSQL database (for example, a disposable local
Docker container `postgres:16`). When no live PostgreSQL runtime is available, pytest skips them
explicitly as NOT EXECUTED rather than faking a pass on SQLite.
HTTP upstream responses are mocked fixtures. Run only on a disposable test
database; this does not establish fresh authentic AGMARKNET data retrieval.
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
            before_count = db1.query(MandiPriceModel).filter_by(source_classification="REAL").count()
            again = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                db=db1, states=("maharashtra",), commodities=("onion",),
                district="Pune", client=client,
            )
            assert again.status == "SUCCESS"
            assert db1.query(MandiPriceModel).filter_by(source_classification="REAL").count() == before_count
    finally:
        pg_eng1.dispose()

    pg_eng2 = db_session_module.create_configured_engine(database_url=TEST_POSTGRES_URL)
    try:
        Sess2 = sessionmaker(autocommit=False, autoflush=False, bind=pg_eng2)
        with Sess2() as db2:
            assert db2.query(MandiPriceModel).filter_by(source_classification="REAL").count() >= 1
            assert db2.query(MarketRefreshRunModel).filter_by(status="SUCCESS").count() >= 1
            assert db2.query(MarketRefreshLeaseModel).count() == 0

            def real_snapshot():
                db2.expire_all()
                return sorted(
                    (q.price_id, q.modal_price, q.price_date, q.variety, q.grade, q.fetched_at)
                    for q in db2.query(MandiPriceModel).filter_by(source_classification="REAL")
                )

            before_failure = real_snapshot()
            calls = []

            def partial_failure(req):
                crop = req.url.params.get("filters[commodity]")
                calls.append(crop)
                if crop == "Onion":
                    return httpx.Response(200, json={"total": 1, "records": records}, request=req)
                return httpx.Response(503, json={"error": "Test outage"}, request=req)

            with httpx.Client(transport=httpx.MockTransport(partial_failure)) as transport:
                failing_client = ag_mod.AgmarknetClient(
                    api_key="pg-test-key", http_client=transport, max_retries=0,
                )
                failed = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                    db=db2, states=("maharashtra",), commodities=("onion", "tomato"),
                    district="Pune", client=failing_client,
                )
            assert failed.status == "FAILED"
            assert calls == ["Onion", "Tomato"]
            assert real_snapshot() == before_failure
            assert db2.query(MarketRefreshLeaseModel).count() == 0

            # A second connection must observe the lease and skip without fetching.
            held_owner = "postgres-runtime-test"
            assert ag_mod.AgmarknetRefreshService._acquire_db_lease(pg_eng2, held_owner)
            try:
                assert not ag_mod.AgmarknetRefreshService._acquire_db_lease(pg_eng2, "another-worker")
                blocked = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                    db=db2, states=("maharashtra",), commodities=("onion",),
                    client=client, use_process_lock=False,
                )
                assert blocked.result_classification == "SKIPPED_CONCURRENT_REFRESH"
            finally:
                ag_mod.AgmarknetRefreshService._release_db_lease(pg_eng2, held_owner)
            assert db2.query(MarketRefreshLeaseModel).count() == 0
    finally:
        pg_eng2.dispose()
