"""
File-Backed Integration & Persistence Tests:
- PostgreSQL URL/SSL/Pool configuration & strict no-silent-SQLite-fallback checks
- Secret & database credential redaction across logs, errors, and `/health`
- Versioned idempotent migrations & bulk catalog seeding across restarts
- Concurrent refresh exclusion (process lock + DB lease) & partial failure preservation
- Opt-in FastAPI periodic refresh lifecycle, startup catch-up, Retry-After backoff, & graceful shutdown
- Open-Meteo HTTP 429 cooldown negative-cache & honestly aged last-real cache bounds
- Safe optional quote transfer CLI (dry-run default, REAL-only isolation)
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import asyncio
import json
import threading
import time

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.config.redaction import mask_database_url, redact_secrets
from app.db import session as db_session_module
from app.db.models import (
    MandiPriceModel,
    MarketRefreshLeaseModel,
    MarketRefreshRunModel,
)
from app.db.seed import seed_data as seed_data_module
from app.main import app
from app.schemas.common import DataClassification
from app.services import agmarknet_service as ag_mod
from app.services import market_data_service as md_mod
from app.services import refresh_scheduler as sched_mod
from app.services import weather_service as weather_mod
from scripts import db_migrate as db_migrate_script
from scripts import transfer_quotes_to_postgres as transfer_script


def _make_sample_pune_records(date_ddmmyyyy: str = "07/12/2026"):
    return [
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "APMC Pune",
            "commodity": "Onion",
            "variety": "Local",
            "grade": "FAQ",
            "arrival_date": date_ddmmyyyy,
            "min_price": "2200",
            "max_price": "2600",
            "modal_price": "2400",
            "unit": "INR/quintal",
        },
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "Pune(Pimpri)",
            "commodity": "Onion",
            "variety": "Local",
            "grade": "FAQ",
            "arrival_date": date_ddmmyyyy,
            "min_price": "2400",
            "max_price": "2800",
            "modal_price": "2650",
            "unit": "INR/quintal",
        },
    ]


def test_postgres_url_ssl_pool_bounds_no_silent_fallback_and_redaction(monkeypatch):
    """Verify Neon/PG SSL enforcement, autosuspend pool bounds, no SQLite fallback, and DB password redaction."""
    # 1. Explicit sslmode in Neon URL is preserved without downgrade
    neon_url, neon_kwargs = db_session_module.build_database_engine_config(
        "postgres://neondb_owner:SuperSecretPgPass_99@ep-cool-host-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=verify-full&channel_binding=require"
    )
    assert neon_url.startswith("postgresql+psycopg2://neondb_owner:")
    assert "sslmode" not in neon_kwargs["connect_args"]  # preserved inside URL query
    assert neon_kwargs["connect_args"]["connect_timeout"] == 10
    assert neon_kwargs["pool_pre_ping"] is True
    assert neon_kwargs["pool_size"] == 5
    assert neon_kwargs["max_overflow"] == 5
    assert neon_kwargs["pool_recycle"] == 300

    # 2. Remote PG URL omitting sslmode defaults to require automatically
    remote_url, remote_kwargs = db_session_module.build_database_engine_config(
        "postgresql://user:SecretPass12@db.example.neon.tech:5432/fasaldisha"
    )
    assert remote_kwargs["connect_args"]["sslmode"] == "require"
    assert remote_kwargs["pool_pre_ping"] is True

    # 3. Local loopback container omitting sslmode leaves TCP usable cleanly
    _, local_kwargs = db_session_module.build_database_engine_config(
        "postgresql://postgres:localdev@localhost:5432/fasaldisha_test"
    )
    assert "sslmode" not in local_kwargs["connect_args"]

    # 4. Empty or incomplete PG URLs MUST NOT silently fall back to SQLite
    with pytest.raises(ValueError, match="silent SQLite fallback"):
        db_session_module.build_database_engine_config("")
    with pytest.raises(ValueError, match="host and database"):
        db_session_module.build_database_engine_config("postgresql://user:pass@/onlydb")
    with pytest.raises(ValueError, match="Unsupported database dialect"):
        db_session_module.build_database_engine_config("mysql://user:pass@localhost/db")

    # 5. DB password & URL credentials are redacted completely
    secret_url = "postgresql://neondb_owner:NeonSecret!789@ep-test.neon.tech/neondb?sslmode=require"
    assert "NeonSecret!789" not in mask_database_url(secret_url)
    assert "<REDACTED>" in mask_database_url(secret_url)
    redacted_msg = redact_secrets(
        f"connect failed for {secret_url} with password=NeonSecret!789",
        secret=secret_url,
    )
    assert "NeonSecret!789" not in redacted_msg
    assert "<REDACTED>" in redacted_msg


def test_postgres_ddl_compilation_versioned_migration_sql_and_cli_error_redaction(capsys):
    """Verify PostgreSQL DDL for new tables/indexes and secret redaction on CLI migration failure."""
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    pg_dialect = postgresql.dialect()
    compiled = {
        tbl.name: str(CreateTable(tbl).compile(dialect=pg_dialect))
        for tbl in db_session_module.Base.metadata.sorted_tables
    }
    assert "schema_migrations" in compiled
    assert "market_refresh_leases" in compiled

    pg_sql = []

    class _PgResult:
        def fetchall(self):
            return []

    class _PgDialect:
        name = "postgresql"

    class _PgConn:
        dialect = _PgDialect()

        def execute(self, stmt, params=None):
            pg_sql.append(str(stmt))
            return _PgResult()

    # Check refresh coordination DDL generates valid PostgreSQL SQL without SQLite DATETIME
    db_session_module._apply_refresh_coordination_migration(_PgConn())
    joined = "\n".join(pg_sql)
    assert "CREATE TABLE IF NOT EXISTS market_refresh_leases" in joined
    assert "acquired_at TIMESTAMP NOT NULL" in joined
    assert "expires_at TIMESTAMP NOT NULL" in joined
    assert "CREATE INDEX IF NOT EXISTS idx_price_fetched_at" in joined
    assert "CREATE INDEX IF NOT EXISTS idx_refresh_provider_status_started" in joined

    # Failed CLI migration with PG password must fail closed (exit 1) and redact password
    rc = db_migrate_script.main(
        ["--database-url", "postgresql://neondb_owner:VerySecretPw77@/missingdb"]
    )
    assert rc == 1
    captured = capsys.readouterr()
    assert "VerySecretPw77" not in captured.err
    assert "<REDACTED>" in captured.err


def test_health_endpoint_redacts_internal_db_exceptions(tmp_path, monkeypatch):
    """Ensure `/health` never echoes raw connection errors or DB credentials publicly."""
    db_file = tmp_path / "health_redact.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)
    LocalSess = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    def _broken_db():
        class _BrokenSession:
            def execute(self, *_a, **_kw):
                raise RuntimeError(
                    "FATAL connection to postgresql://admin:UltraSecret99@db.neon.tech/prod failed"
                )

            def close(self):
                pass

        yield _BrokenSession()

    app.dependency_overrides[db_session_module.get_db] = _broken_db
    try:
        with TestClient(app) as c:
            resp = c.get("/health")
            assert resp.status_code == 200
            body = resp.json()
            assert body["status"] == "degraded"
            assert body["database"] == "unhealthy"
            assert "UltraSecret99" not in resp.text
            assert "postgresql://" not in resp.text
    finally:
        app.dependency_overrides.pop(db_session_module.get_db, None)
        eng.dispose()


def test_file_backed_migrations_idempotency_and_restart_persistence(tmp_path, monkeypatch):
    """
    Verify:
    - Running init_db + seed_database twice is idempotent and preserves `schema_migrations`.
    - Live REAL quotes and refresh history persist cleanly after full engine disposal/restart.
    - Partial batch failure (Batch 2 HTTP 429) preserves prior REAL quotes and report dates untouched.
    """
    db_file = tmp_path / "persistent_restart.db"
    db_url = f"sqlite:///{db_file}"

    eng1 = db_session_module.create_configured_engine(database_url=db_url)
    Sess1 = sessionmaker(autocommit=False, autoflush=False, bind=eng1)
    first_applied = db_session_module.init_db(target_engine=eng1)
    assert "0001_initial_compatibility_schema" in first_applied
    assert "0002_refresh_leases_and_lookup_indexes" in first_applied
    seed_data_module.seed_database(target_engine=eng1)

    # Re-run init & seed a second time -> strictly zero duplicate migrations, zero errors
    second_applied = db_session_module.init_db(target_engine=eng1)
    assert second_applied == []
    seed_data_module.seed_database(target_engine=eng1)
    assert db_session_module.get_applied_migrations(eng1) == [
        "0001_initial_compatibility_schema",
        "0002_refresh_leases_and_lookup_indexes",
    ]

    # Import authentic quotes
    records = _make_sample_pune_records("07/12/2026")
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json={"total": len(records), "count": len(records), "records": records},
            request=req,
        )
    )
    client_ok = ag_mod.AgmarknetClient(
        api_key="test-key-persist",
        http_client=httpx.Client(transport=transport),
        sleep_fn=lambda _s: None,
    )
    with Sess1() as db1:
        outcome = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
            db=db1,
            states=("maharashtra",),
            commodities=("onion",),
            district="Pune",
            client=client_ok,
        )
        assert outcome.status == "SUCCESS"
        assert outcome.quotes_stored == 2
        # Verify Pimpri & Moshi never got SEEDED fake prices
        assert db1.query(MandiPriceModel).filter_by(
            mandi_id="mandi_pune_moshi", source_classification="SEEDED"
        ).count() == 0

    # Simulate process restart: dispose engine 1 completely, open brand-new engine 2 on same file
    eng1.dispose()

    eng2 = db_session_module.create_configured_engine(database_url=db_url)
    Sess2 = sessionmaker(autocommit=False, autoflush=False, bind=eng2)
    try:
        # Partial batch failure: MH Onion succeeds, GJ Onion hits 429 Retry-After: 90
        def _partial_fail_handler(request: httpx.Request) -> httpx.Response:
            state_param = request.url.params.get("filters[state]", "")
            if state_param == "Gujarat":
                return httpx.Response(
                    429,
                    headers={"Retry-After": "90"},
                    json={"error": "rate_limited"},
                    request=request,
                )
            updated = [
                {**records[0], "modal_price": "9999", "arrival_date": "08/12/2026"}
            ]
            return httpx.Response(
                200,
                json={"total": 1, "count": 1, "records": updated},
                request=request,
            )

        client_fail = ag_mod.AgmarknetClient(
            api_key="test-key-persist",
            http_client=httpx.Client(transport=httpx.MockTransport(_partial_fail_handler)),
            max_retries=1,
            sleep_fn=lambda _s: None,
        )
        with Sess2() as db2:
            fail_out = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                db=db2,
                states=("maharashtra", "gujarat"),
                commodities=("onion",),
                client=client_fail,
            )
            assert fail_out.status == "FAILED"
            assert fail_out.result_classification == "RATE_LIMITED"
            assert fail_out.retry_after_seconds == 90.0

            # Verify original REAL quotes & dates from before restart/partial-fail stayed 100% intact!
            persisted = (
                db2.query(MandiPriceModel)
                .filter(MandiPriceModel.source_classification == "REAL")
                .order_by(MandiPriceModel.mandi_id.asc())
                .all()
            )
            assert len(persisted) == 2
            assert {r.price_date for r in persisted} == {"2026-12-07"}
            assert {r.modal_price for r in persisted} == {2400.0, 2650.0}
            runs = db2.query(MarketRefreshRunModel).order_by(MarketRefreshRunModel.started_at.asc()).all()
            assert [r.status for r in runs] == ["SUCCESS", "FAILED"]
    finally:
        eng2.dispose()

    # CLI check-only & migrate idempotency verify masked output
    exit_code = db_migrate_script.main(["--database-url", db_url])
    assert exit_code == 0
    exit_check = db_migrate_script.main(["--database-url", db_url, "--check-only"])
    assert exit_check == 0


def test_concurrent_refresh_exclusion_in_process_and_db_lease(tmp_path):
    """Verify overlapping refreshes cannot execute concurrently or corrupt stored quotes."""
    db_file = tmp_path / "concurrent_refresh.db"
    eng = db_session_module.create_configured_engine(database_url=f"sqlite:///{db_file}")
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    seed_data_module.seed_database(target_engine=eng)

    entered = threading.Event()
    release = threading.Event()
    records = _make_sample_pune_records("07/12/2026")

    def _slow_handler(request: httpx.Request) -> httpx.Response:
        entered.set()
        assert release.wait(timeout=5.0)
        return httpx.Response(
            200,
            json={"total": len(records), "count": len(records), "records": records},
            request=request,
        )

    client1 = ag_mod.AgmarknetClient(
        api_key="k1",
        http_client=httpx.Client(transport=httpx.MockTransport(_slow_handler)),
        sleep_fn=lambda _s: None,
    )
    results = {}

    def _worker1():
        with Sess() as db:
            results["worker1"] = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                db=db,
                states=("maharashtra",),
                commodities=("onion",),
                district="Pune",
                client=client1,
            )

    t1 = threading.Thread(target=_worker1)
    t1.start()
    try:
        assert entered.wait(timeout=3.0)
        # In-process overlap must skip immediately
        with Sess() as db2:
            overlap = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                db=db2,
                states=("maharashtra",),
                commodities=("onion",),
                district="Pune",
                client=client1,
            )
            assert overlap.status == "SKIPPED"
            assert overlap.result_classification == "SKIPPED_CONCURRENT_REFRESH"
    finally:
        release.set()
        t1.join(timeout=5.0)

    assert results["worker1"].status == "SUCCESS"
    assert results["worker1"].quotes_stored == 2

    # Simulated cross-worker DB lease collision (`use_process_lock=False`)
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    with Sess() as db_lease:
        db_lease.add(
            MarketRefreshLeaseModel(
                lock_name=ag_mod._REFRESH_LEASE_NAME,
                owner_id="other-worker-pid",
                acquired_at=now_naive,
                expires_at=now_naive + timedelta(minutes=10),
            )
        )
        db_lease.commit()

    with Sess() as db3:
        leased_skip = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
            db=db3,
            states=("maharashtra",),
            commodities=("onion",),
            district="Pune",
            client=client1,
            use_process_lock=False,
        )
        assert leased_skip.status == "SKIPPED"
        assert leased_skip.result_classification == "SKIPPED_CONCURRENT_REFRESH"

    # Expired DB lease is reclaimed automatically
    with Sess() as db_exp:
        lease_row = db_exp.query(MarketRefreshLeaseModel).filter_by(
            lock_name=ag_mod._REFRESH_LEASE_NAME
        ).first()
        lease_row.expires_at = now_naive - timedelta(minutes=1)
        db_exp.commit()

    fast_client = ag_mod.AgmarknetClient(
        api_key="k1",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json={"total": 2, "count": 2, "records": records}, request=req)
            )
        ),
        sleep_fn=lambda _s: None,
    )
    with Sess() as db4:
        reclaimed = ag_mod.AgmarknetRefreshService.refresh_spot_prices(
            db=db4,
            states=("maharashtra",),
            commodities=("onion",),
            district="Pune",
            client=fast_client,
            use_process_lock=False,
        )
        assert reclaimed.status == "SUCCESS"
        assert reclaimed.quotes_stored == 2
    eng.dispose()


def test_opt_in_periodic_scheduler_catchup_backoff_and_shutdown(tmp_path, monkeypatch):
    """
    Verify:
    - Periodic scheduler stays OFF by default in FastAPI lifespan (`app.state.periodic_refresh_task is None`).
    - When opted in, startup catch-up runs when no recent SUCCESS run exists, honors 429 Retry-After
      backoff, and cancels cleanly during shutdown.
    """
    db_file = tmp_path / "periodic_sched.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)
    Sess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    seed_data_module.seed_database(target_engine=eng)

    monkeypatch.setattr(db_session_module, "engine", eng)
    monkeypatch.setattr(db_session_module, "SessionLocal", Sess)
    monkeypatch.setattr(seed_data_module, "SessionLocal", Sess)
    monkeypatch.setattr(sched_mod, "SessionLocal", Sess)

    try:
        # 1. Delay computation helper unit checks
        with Sess() as db:
            # No SUCCESS run -> 0.0 when catchup enabled, interval when disabled
            assert sched_mod.compute_initial_refresh_delay_seconds(db, 21600, True) == 0.0
            assert sched_mod.compute_initial_refresh_delay_seconds(db, 21600, False) == 21600.0

            # Recent SUCCESS 1 hour ago -> waits ~5 hours (18000s)
            now_ref = datetime(2026, 12, 8, 6, 0, 0, tzinfo=timezone.utc)
            db.add(
                MarketRefreshRunModel(
                    provider="AGMARKNET",
                    resource_id="res",
                    status="SUCCESS",
                    target_state="Maharashtra",
                    target_district="Pune",
                    target_commodities=["onion"],
                    started_at=datetime(2026, 12, 8, 5, 0, 0),
                    finished_at=datetime(2026, 12, 8, 5, 0, 0),
                )
            )
            db.commit()
            rem = sched_mod.compute_initial_refresh_delay_seconds(
                db, interval_seconds=21600, startup_catchup_enabled=True, now_utc=now_ref
            )
            assert rem == pytest.approx(18000.0, abs=1.0)

        # Backoff wait calculation on HTTP 429 Retry-After
        rate_limited_out = ag_mod.RefreshOutcome(
            run_id="r1",
            status="FAILED",
            target_commodities=["onion"],
            result_classification="RATE_LIMITED",
            retry_after_seconds=180.0,
        )
        assert sched_mod.next_wait_seconds_after_outcome(rate_limited_out, 21600, 900, 3600) == 180.0

        # 2. FastAPI lifespan integration: opt-in executes catch-up & shuts down cleanly
        tick_event = threading.Event()
        tick_calls = {"n": 0}

        def _fake_refresh():
            tick_calls["n"] += 1
            tick_event.set()
            return ag_mod.RefreshOutcome(
                run_id="bg1",
                status="SUCCESS",
                target_commodities=["onion"],
                result_classification="IMPORTED_QUOTES",
                quotes_stored=2,
                summary="Mock periodic refresh OK",
            )

        async def _patched_loop(stop_event: asyncio.Event):
            return await sched_mod.periodic_agmarknet_refresh_loop(
                stop_event=stop_event,
                interval_seconds=21600,
                startup_catchup_enabled=True,
                refresh_fn=_fake_refresh,
                session_factory=Sess,
            )

        from app import main as app_main_module

        # Overdue empty-SUCCESS state on separate DB? Let's clear SUCCESS run first
        with Sess() as db:
            db.query(MarketRefreshRunModel).delete()
            db.commit()

        monkeypatch.setattr(app_main_module.settings, "AGMARKNET_REFRESH_ON_STARTUP", False)
        monkeypatch.setattr(app_main_module.settings, "AGMARKNET_PERIODIC_REFRESH_ENABLED", True)
        monkeypatch.setattr(app_main_module, "periodic_agmarknet_refresh_loop", _patched_loop)

        with TestClient(app) as client:
            assert client.get("/health").status_code == 200
            assert app.state.periodic_refresh_task is not None
            assert tick_event.wait(timeout=3.0)
            assert tick_calls["n"] == 1
        assert app.state.periodic_refresh_task.done()
    finally:
        eng.dispose()


def test_weather_open_meteo_429_cooldown_and_honestly_aged_cache(monkeypatch):
    """
    Verify:
    - HTTP 429 triggers global bounded Retry-After cooldown so subsequent coordinates
      do not keep hitting Open-Meteo during cooldown.
    - Aged prior REAL telemetry is reused ONLY within configured stale bound with original
      `observed_at` preserved (`classification=CACHED_REAL`), and becomes `UNAVAILABLE` once expired.
    """
    weather_mod._weather_cache.clear()
    clock_now = {"t": 100.0}
    http_calls = []

    def _clock():
        return clock_now["t"]

    class _OkResp:
        status_code = 200
        headers = {}

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "current": {
                    "time": "2026-12-08T01:00",
                    "temperature_2m": 24.5,
                    "relative_humidity_2m": 40,
                    "precipitation": 0.0,
                    "weather_code": 0,
                    "wind_speed_10m": 5.0,
                    "is_day": 0,
                },
                "daily": {
                    "time": ["2026-12-08"],
                    "weather_code": [0],
                    "temperature_2m_max": [29.0],
                    "temperature_2m_min": [16.0],
                    "precipitation_probability_max": [0],
                },
            }

    class _RateLimitResp:
        status_code = 429
        headers = {"Retry-After": "120"}

        def raise_for_status(self):
            raise RuntimeError("Should handle 429 cleanly before raise_for_status")

    mode = {"val": "ok"}

    def _mock_get(*args, **kwargs):
        http_calls.append(kwargs.get("params"))
        if mode["val"] == "429":
            return _RateLimitResp()
        return _OkResp()

    monkeypatch.setattr(weather_mod.httpx, "get", _mock_get)
    monkeypatch.setattr(weather_mod.time, "monotonic", _clock)

    try:
        # Step 1: Fresh live REAL observation at t=100
        s1 = weather_mod.WeatherService.fetch_open_meteo_weather(
            latitude=18.52, longitude=73.85, clock_fn=_clock
        )
        assert s1 is not None
        assert s1.classification == DataClassification.REAL
        assert s1.observed_at == "2026-12-08T01:00"
        assert len(http_calls) == 1

        # Step 2: Advance past 600s fresh TTL to t=800; upstream returns 429 (Retry-After: 120)
        clock_now["t"] = 800.0
        mode["val"] = "429"
        s2 = weather_mod.WeatherService.fetch_open_meteo_weather(
            latitude=18.52, longitude=73.85, clock_fn=_clock
        )
        assert s2 is not None
        assert s2.classification == DataClassification.CACHED_REAL
        assert s2.observed_at == "2026-12-08T01:00"  # original timestamp preserved untouched
        assert "2026-12-08T01:00" in s2.source_label
        assert weather_mod.is_open_meteo_cooldown_active(800.0) is True
        assert len(http_calls) == 2

        # Step 3: Cooldown active at t=810 -> uncached coordinate makes ZERO HTTP calls & returns None/UNAVAILABLE
        clock_now["t"] = 810.0
        s_other = weather_mod.WeatherService.fetch_open_meteo_weather(
            latitude=23.02, longitude=72.57, clock_fn=_clock
        )
        assert s_other is None
        unavail_sig = weather_mod.WeatherService.get_live_weather(latitude=23.02, longitude=72.57)
        assert unavail_sig.status == "UNAVAILABLE"
        assert "Rate-Limited" in unavail_sig.source_label
        assert len(http_calls) == 2  # still 2: did NOT hammer Open-Meteo during cooldown!

        # Step 4: Cached Pune observation expires after 10800s stale max -> explicit None/UNAVAILABLE
        clock_now["t"] = 12000.0
        s_expired = weather_mod.WeatherService.fetch_open_meteo_weather(
            latitude=18.52, longitude=73.85, clock_fn=_clock
        )
        assert s_expired is None
    finally:
        weather_mod._weather_cache.clear()


def test_safe_transfer_cli_dry_run_real_only_and_idempotent(tmp_path):
    """Verify transfer CLI dry-run defaults, REAL-only isolation (no SEEDED promotion), and idempotency."""
    src_db = tmp_path / "src.db"
    dst_db = tmp_path / "dst.db"
    src_url = f"sqlite:///{src_db}"
    dst_url = f"sqlite:///{dst_db}"

    src_eng = db_session_module.create_configured_engine(database_url=src_url)
    SrcSess = sessionmaker(autocommit=False, autoflush=False, bind=src_eng)
    seed_data_module.seed_database(target_engine=src_eng)

    records = _make_sample_pune_records("07/12/2026")
    client = ag_mod.AgmarknetClient(
        api_key="k",
        http_client=httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json={"total": 2, "count": 2, "records": records}, request=req)
            )
        ),
        sleep_fn=lambda _s: None,
    )
    with SrcSess() as db:
        ag_mod.AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("maharashtra",), commodities=("onion",), district="Pune", client=client
        )
    src_eng.dispose()

    # Refuses non-PostgreSQL target unless `--allow-non-postgres` explicitly passed
    with pytest.raises(ValueError, match="must be PostgreSQL"):
        transfer_script.transfer_real_quotes(src_url, dst_url, execute=False, allow_non_postgres=False)

    # Create target schema only first for clean dry-run check
    dst_eng = db_session_module.create_configured_engine(database_url=dst_url)
    db_session_module.init_db(target_engine=dst_eng)
    dst_eng.dispose()

    dry_report = transfer_script.transfer_real_quotes(
        src_url, dst_url, execute=False, allow_non_postgres=True
    )
    assert dry_report["status"] == "DRY_RUN"
    assert dry_report["source_real_quotes_found"] == 2
    assert dry_report["source_seeded_quotes_excluded"] > 0
    assert dry_report["quotes_to_insert"] == 2

    # Dry-run must have left target untouched
    dst_eng_check = db_session_module.create_configured_engine(database_url=dst_url)
    DstCheck = sessionmaker(autocommit=False, autoflush=False, bind=dst_eng_check)
    with DstCheck() as ddb:
        assert ddb.query(MandiPriceModel).count() == 0
    dst_eng_check.dispose()

    # Execute transfer
    exec_report = transfer_script.transfer_real_quotes(
        src_url, dst_url, execute=True, allow_non_postgres=True
    )
    assert exec_report["status"] == "EXECUTED"
    assert exec_report["quotes_to_insert"] == 2
    assert exec_report["refresh_runs_to_insert"] == 1

    # Re-run execute -> strictly idempotent (0 inserts, 0 updates)
    rerun_report = transfer_script.transfer_real_quotes(
        src_url, dst_url, execute=True, allow_non_postgres=True
    )
    assert rerun_report["quotes_to_insert"] == 0
    assert rerun_report["quotes_skipped_same_or_older"] == 2
    assert rerun_report["refresh_runs_to_insert"] == 0


def test_empty_upstream_refresh_is_failure_and_preserves_cached_quotes(tmp_path):
    eng = db_session_module.create_configured_engine(f"sqlite:///{tmp_path / 'empty_feed.db'}")
    db_session_module.init_db(target_engine=eng)
    seed_data_module.seed_database(target_engine=eng)
    factory = sessionmaker(bind=eng)
    records = _make_sample_pune_records()
    with factory() as db:
        def refresh(rows):
            client = ag_mod.AgmarknetClient(
                api_key="test-empty-feed",
                http_client=httpx.Client(transport=httpx.MockTransport(
                    lambda req: httpx.Response(200, json={"records": rows, "total": len(rows)}, request=req)
                )),
            )
            return ag_mod.AgmarknetRefreshService.refresh_spot_prices(
                db=db, states=("maharashtra",), commodities=("onion",), client=client
            )
        assert refresh(records).status == "SUCCESS"
        before = [(q.price_id, q.modal_price, q.fetched_at) for q in db.query(MandiPriceModel).filter_by(source_classification="REAL")]
        outcome = refresh([])
        assert outcome.status == "FAILED"
        assert "no records" in outcome.error_message
        assert [(q.price_id, q.modal_price, q.fetched_at) for q in db.query(MandiPriceModel).filter_by(source_classification="REAL")] == before
    eng.dispose()
