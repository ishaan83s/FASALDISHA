"""
Targeted Regression Tests for End-to-End Live Mandi Spot Prices (Pune Onion & Tomato).

Covers all required behaviors:
1. Two+ comparable real quotes reaching normal POST /analysis/run flow (including Pimpri & Moshi).
2. Exact commodity & unit enforcement (`Onion Green` excluded; invalid/unestablished units excluded).
3. Distinct varieties, distinct grades, and non-comparable reporting dates kept separate.
4. Idempotent repeated imports (zero duplicate rows).
5. API timeout retaining cached real quotes with original reporting dates and CACHED_REAL/DATED_LAST_KNOWN status.
6. Timeout or missing quote without cache never fabricating prices (ignores legacy 2026-08-21 seeded demo rows).
7. Strict market mapping rejection for ambiguous names, paginated fetches, secret redaction, and non-destructive SQLite migration.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import logging
from pathlib import Path
import shutil
import sqlite3
import subprocess
from typing import Any, Dict, List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db import session as db_session_module
from app.db.models import MandiCommodityModel, MandiModel, MandiPriceModel, MarketRefreshRunModel
from app.db.seed import seed_data as seed_data_module
from app.main import app
from app.services import agmarknet_service as ag_mod
from app.services import market_data_service as md_mod
from app.services.agmarknet_service import (
    AgmarknetClient,
    AgmarknetRefreshService,
    HttpxSecretRedactionFilter,
    install_httpx_log_redaction_filter,
)
from app.services.market_data_service import MarketDataService


# Captured real AGMARKNET payloads for Maharashtra / Pune (06/12/2026)
PUNE_ONION_RECORDS: List[Dict[str, Any]] = [
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "Pune(Pimpri) ",
        "commodity": "Onion",
        "variety": "Local",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 2400,
        "max_price": 3800,
        "modal_price": 3100,
    },
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "APMC Pune ",
        "commodity": "Onion",
        "variety": "Local",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 1000,
        "max_price": 4600,
        "modal_price": 2800,
    },
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "Pune(Moshi) ",
        "commodity": "Onion",
        "variety": "Local",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 1500,
        "max_price": 3500,
        "modal_price": 2500,
    },
    # Upstream Onion filter leak: must be excluded cleanly
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "Pune(Moshi) ",
        "commodity": "Onion Green",
        "variety": "Other",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 15,
        "max_price": 20,
        "modal_price": 18,
    },
]

PUNE_TOMATO_RECORDS: List[Dict[str, Any]] = [
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "Pune(Moshi) ",
        "commodity": "Tomato",
        "variety": "Local",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 700,
        "max_price": 1000,
        "modal_price": 850,
    },
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "APMC Pune ",
        "commodity": "Tomato",
        "variety": "Local",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 600,
        "max_price": 1400,
        "modal_price": 1000,
    },
    {
        "state": "Maharashtra",
        "district": "Pune",
        "market": "Pune(Pimpri) ",
        "commodity": "Tomato",
        "variety": "Local",
        "grade": "Local",
        "arrival_date": "06/12/2026",
        "min_price": 1000,
        "max_price": 1500,
        "modal_price": 1250,
    },
]


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    """Provide an isolated SQLite DB, patched SessionLocal/engine, and deterministic clock."""
    db_file = tmp_path / "isolated_live_prices.db"
    db_url = f"sqlite:///{db_file}"
    test_engine = create_engine(db_url, connect_args={"check_same_thread": False}, future=True)
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(seed_data_module, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(ag_mod, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(md_mod, "_current_ist_date", lambda: date(2026, 12, 6))

    seed_data_module.seed_database()

    def _override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_session_module.get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield {
                "client": client,
                "SessionLocal": TestSessionLocal,
                "engine": test_engine,
                "db_file": db_file,
                "monkeypatch": monkeypatch,
            }
    finally:
        app.dependency_overrides.pop(db_session_module.get_db, None)
        test_engine.dispose()


def _make_mock_agmarknet_client(
    records_by_commodity: Dict[str, List[Dict[str, Any]]],
    timeout_on_commodity: str | None = None,
    page_limit: int = 500,
    max_retries: int = 1,
    api_key: str = "test-secret-key-do-not-leak",
) -> AgmarknetClient:
    def _handler(request: httpx.Request) -> httpx.Response:
        commodity = request.url.params.get("filters[commodity]", "")
        if timeout_on_commodity and commodity.lower() == timeout_on_commodity.lower():
            raise httpx.ReadTimeout("Simulated AGMARKNET timeout", request=request)
        offset = int(request.url.params.get("offset", "0"))
        limit = int(request.url.params.get("limit", str(page_limit)))
        all_recs = records_by_commodity.get(commodity, [])
        batch = all_recs[offset : offset + limit]
        return httpx.Response(
            200,
            json={"total": len(all_recs), "count": len(batch), "records": batch},
            request=request,
        )

    transport = httpx.MockTransport(_handler)
    http_client = httpx.Client(transport=transport)
    return AgmarknetClient(
        api_key=api_key,
        page_limit=page_limit,
        max_retries=max_retries,
        http_client=http_client,
        sleep_fn=lambda _: None,
    )


def test_pune_refresh_uses_relay_credentials_and_imports_both_crops(isolated_env):
    monkeypatch = isolated_env["monkeypatch"]
    relay_url = "https://relay.example.test/api/agmarknet-relay"
    relay_token = "test-relay-token"
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", relay_url)
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", relay_token)
    requests = []
    records = {"Onion": PUNE_ONION_RECORDS[:1], "Tomato": PUNE_TOMATO_RECORDS[:1]}

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.copy_with(query=None) == httpx.URL(relay_url)
        assert request.headers["Authorization"] == f"Bearer {relay_token}"
        assert "api-key" not in request.url.params
        assert request.url.params["filters[state]"] == "Maharashtra"
        assert request.url.params["filters[district]"] == "Pune"
        crop = request.url.params["filters[commodity]"]
        requests.append(crop)
        return httpx.Response(200, json={"records": records[crop], "total": 1})

    with httpx.Client(transport=httpx.MockTransport(handle)) as http_client:
        client = AgmarknetClient(api_key="", http_client=http_client)
        with isolated_env["SessionLocal"]() as db:
            outcome = AgmarknetRefreshService.refresh_pune_spot_prices(db=db, client=client)

    assert requests == ["Onion", "Tomato"]
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 2


def test_relay_failure_keeps_cached_quotes_atomic_and_public_errors_safe(isolated_env, monkeypatch):
    """A failed second crop must not commit the first crop or expose relay diagnostics."""
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "fixture-relay-token")
    fail_tomato = False

    def handle(request: httpx.Request) -> httpx.Response:
        crop = request.url.params["filters[commodity]"]
        if fail_tomato and crop == "Tomato":
            return httpx.Response(401, text="Private relay diagnostic: fixture-relay-token")
        records = PUNE_ONION_RECORDS[:1] if crop == "Onion" else PUNE_TOMATO_RECORDS[:1]
        if fail_tomato:
            records = [{**records[0], "modal_price": 3200}]
        return httpx.Response(200, json={"records": records, "total": len(records)})

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        client = AgmarknetClient(api_key="", http_client=http, max_retries=0)
        with isolated_env["SessionLocal"]() as db:
            first = AgmarknetRefreshService.refresh_pune_spot_prices(db=db, client=client)
            assert first.quotes_stored == 2
            before = sorted((p.commodity_id, p.modal_price, p.price_date) for p in
                            db.query(MandiPriceModel).filter(MandiPriceModel.source != "SEEDED"))
        fail_tomato = True
        with isolated_env["SessionLocal"]() as db:
            failed = AgmarknetRefreshService.refresh_pune_spot_prices(db=db, client=client)
            assert failed.status == "FAILED"
            assert "fixture-relay-token" not in (failed.error_message or "")
            after = sorted((p.commodity_id, p.modal_price, p.price_date) for p in
                           db.query(MandiPriceModel).filter(MandiPriceModel.source != "SEEDED"))
        assert after == before

    response = isolated_env["client"].post("/analysis/run", json={
        "stateId": "maharashtra", "districtId": "pune", "latitude": 18.5204,
        "longitude": 73.8567, "commodityId": "onion", "quantityQuintals": 25,
        "radiusKm": 100, "demoMode": False,
    })
    assert response.status_code == 200
    comparison = response.json()["data"]["livePriceComparison"]
    assert comparison["refreshStatus"]["status"] == "FAILED"
    assert comparison["refreshStatus"]["errorMessage"] is None
    assert any(o["modalPrice"] == 3100 and o["reportedDate"] == "2026-12-06"
               for o in comparison["observations"])
    assert "Private relay diagnostic" not in response.text
    assert "fixture-relay-token" not in response.text


def _assert_no_legacy_synthetic_cards(data: Dict[str, Any]) -> None:
    """Assert legacy unvalidated forecasts, synthetic buyers, and arbitrary confidence stay gated."""
    assert data["demoMode"] is False
    assert data["nearbyMandis"] == []
    assert data["forecast"] is None
    assert data["decision"]["riskOverrideApplied"] is False
    assert data["decision"]["decisionConfidence"] == 0.0
    assert data["dataProvenance"]["buyerDataClassification"] == "UNAVAILABLE"
    assert data["dataProvenance"]["coverage"]["analysisMode"] == "LIVE"
    assert data["dataProvenance"]["coverage"]["candidatesFound"] == 0
    assert data["dataProvenance"]["coverage"]["timingForecastSupported"] is False


def _assert_legacy_pipeline_gated(data: Dict[str, Any]) -> None:
    """Assert unavailability when < 2 comparable live quotes exist."""
    _assert_no_legacy_synthetic_cards(data)
    assert data["localMandi"] is None
    assert data["search"]["candidateCount"] == 0
    assert data["search"]["crossBoundaryCandidatesIncluded"] is False
    assert data["decision"]["baseDecision"] == "UNAVAILABLE"
    assert data["decision"]["finalRecommendation"] == "UNAVAILABLE"
    assert data["decision"]["recommendedMandi"] is None
    assert "TIMING_FORECAST_UNAVAILABLE" in data["decision"]["reasonCodes"]
    if data.get("liveMarketDecision") is not None:
        assert data["liveMarketDecision"]["decisionSupported"] is False


def test_comparable_real_quotes_reach_normal_analysis_flow_and_exclude_onion_green(isolated_env):
    """
    Requirements 1 & 2:
    - Real AGMARKNET quotes for APMC Pune, Pune(Pimpri), and Pune(Moshi) import cleanly.
    - Onion Green (15/18/20) is excluded when ingesting Onion.
    - Normal POST /analysis/run exposes >= 2 comparable quotes, gross sale value, provenance,
      and keeps synthetic buyer demand / Day 7 forecasts / transport out of livePriceComparison.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]

    ag_client = _make_mock_agmarknet_client(
        {"Onion": PUNE_ONION_RECORDS, "Tomato": PUNE_TOMATO_RECORDS}
    )
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion", "tomato"),
            client=ag_client,
        )

    assert outcome.status == "SUCCESS"
    assert outcome.records_fetched == 7
    assert outcome.quotes_stored == 6
    assert outcome.quotes_skipped == 1
    assert outcome.skip_reasons.get("non_target_commodity") == 1

    # Verify Onion Green was never stored in mandi_prices
    with TestSession() as db:
        all_live = (
            db.query(MandiPriceModel)
            .filter(MandiPriceModel.source != "SEEDED")
            .all()
        )
        assert len(all_live) == 6
        assert all(row.modal_price != 18.0 for row in all_live)
        assert all(row.unit == "INR/quintal" for row in all_live)

    # Normal Pune Onion flow
    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 20.0,
            "radiusKm": 100.0,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]
    live_cmp = data["livePriceComparison"]
    assert live_cmp is not None
    assert live_cmp["comparisonAvailable"] is True
    assert live_cmp["comparableMandiCount"] == 3
    assert len(live_cmp["comparableGroups"]) == 1

    group = live_cmp["comparableGroups"][0]
    assert group["variety"] == "Local"
    assert group["grade"] == "Local"
    assert group["unit"] == "INR/quintal"
    assert group["reportedDateWindow"] == "2026-12-06"

    quotes_by_id = {q["mandiId"]: q for q in group["quotes"]}
    assert set(quotes_by_id.keys()) == {
        "mandi_pune_gultekdi",
        "mandi_pune_pimpri",
        "mandi_pune_moshi",
    }
    assert quotes_by_id["mandi_pune_gultekdi"]["modalPrice"] == 2800.0
    assert quotes_by_id["mandi_pune_gultekdi"]["estimatedGrossSaleValue"] == 56000.0
    assert quotes_by_id["mandi_pune_pimpri"]["modalPrice"] == 3100.0
    assert quotes_by_id["mandi_pune_pimpri"]["estimatedGrossSaleValue"] == 62000.0
    assert quotes_by_id["mandi_pune_moshi"]["modalPrice"] == 2500.0
    assert quotes_by_id["mandi_pune_moshi"]["estimatedGrossSaleValue"] == 50000.0
    for q in group["quotes"]:
        assert q["freshness"] == "CURRENT"
        assert q["classification"] == "REAL"
        assert q["reportedDate"] == "2026-12-06"
        assert q["source"] == "AGMARKNET / data.gov.in"
        # Ensure synthetic demand / Day 7 forecast / transport are excluded from live quote schema
        assert "buyerSignal" not in q
        assert "forecast7Day" not in q
        assert "totalTransportCost" not in q
        assert "netReturn" not in q

    # Normal mode computes an evidence-backed best-market decision from comparable quotes
    # while keeping synthetic buyers, unvalidated 7-day forecasts, and arbitrary confidence disabled.
    _assert_no_legacy_synthetic_cards(data)
    assert data["search"]["searchStatus"] == "LIVE_SUPPORTED_DECISION"
    assert data["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
    assert data["decision"]["recommendedMandi"]["mandiId"] == "mandi_pune_pimpri"
    assert "BEST_SUPPORTED_MARKET_NOW" in data["decision"]["reasonCodes"]
    assert "TIMING_FORECAST_UNAVAILABLE" in data["decision"]["reasonCodes"]
    assert data["liveMarketDecision"]["decisionSupported"] is True
    assert data["liveMarketDecision"]["timingAdvice"]["supported"] is False
    assert data["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_pune_pimpri"

    # Also verify Pune Tomato works cleanly through normal flow with the same demoMode boundary
    res_tom = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "tomato",
            "quantityQuintals": 15.0,
            "radiusKm": 100.0,
        },
    )
    assert res_tom.status_code == 200
    tom_data = res_tom.json()["data"]
    _assert_no_legacy_synthetic_cards(tom_data)
    assert tom_data["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
    assert tom_data["decision"]["recommendedMandi"]["mandiId"] == "mandi_pune_pimpri"
    tom_cmp = tom_data["livePriceComparison"]
    assert tom_cmp["comparisonAvailable"] is True
    assert tom_cmp["comparableMandiCount"] == 3
    tom_quotes = {q["mandiId"]: q for q in tom_cmp["comparableGroups"][0]["quotes"]}
    assert tom_quotes["mandi_pune_pimpri"]["modalPrice"] == 1250.0
    assert tom_quotes["mandi_pune_gultekdi"]["modalPrice"] == 1000.0
    assert tom_quotes["mandi_pune_moshi"]["modalPrice"] == 850.0


def test_distinct_varieties_grades_and_dates_stay_separate_and_uncomparable(isolated_env):
    """
    Requirement 3:
    Distinct varieties (`Red` vs `Local`), distinct grades (`FAQ` vs `Non-FAQ`),
    or different reporting dates stay separate and are never compared as identical.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]

    # APMC Pune: Onion Red / FAQ on Dec 6 + Local / Local on Dec 6
    # Pimpri: Onion Local / Non-FAQ on Dec 6 (grade differs from APMC Pune Local!)
    # Moshi: Onion Local / FAQ on Dec 4 (different variety & different date!)
    divergent_onion = [
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "APMC Pune ",
            "commodity": "Onion",
            "variety": "Red",
            "grade": "FAQ",
            "arrival_date": "06/12/2026",
            "min_price": 2200,
            "max_price": 3600,
            "modal_price": 3000,
        },
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "APMC Pune ",
            "commodity": "Onion",
            "variety": "Local",
            "grade": "Local",
            "arrival_date": "06/12/2026",
            "min_price": 1800,
            "max_price": 3100,
            "modal_price": 2600,
        },
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "Pune(Pimpri) ",
            "commodity": "Onion",
            "variety": "Local",
            "grade": "Non-FAQ",
            "arrival_date": "06/12/2026",
            "min_price": 1700,
            "max_price": 2900,
            "modal_price": 2400,
        },
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "Pune(Moshi) ",
            "commodity": "Onion",
            "variety": "Red",
            "grade": "FAQ",
            "arrival_date": "04/12/2026",
            "min_price": 2100,
            "max_price": 3400,
            "modal_price": 2850,
        },
    ]

    ag_client = _make_mock_agmarknet_client({"Onion": divergent_onion, "Tomato": []})
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion", "tomato"),
            client=ag_client,
        )
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 4

    with TestSession() as db:
        gultekdi_rows = (
            db.query(MandiPriceModel)
            .filter(
                MandiPriceModel.mandi_id == "mandi_pune_gultekdi",
                MandiPriceModel.source != "SEEDED",
            )
            .all()
        )
        assert {(r.variety, r.grade, r.modal_price) for r in gultekdi_rows} == {
            ("Red", "FAQ", 3000.0),
            ("Local", "Local", 2600.0),
        }

    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 10.0,
            "radiusKm": 100.0,
        },
    )
    assert res.status_code == 200
    live_cmp = res.json()["data"]["livePriceComparison"]
    assert live_cmp["comparisonAvailable"] is False
    assert live_cmp["comparableGroups"] == []
    assert "differ in variety, grade, or reporting date" in live_cmp["unavailableReason"]

    available_obs = [o for o in live_cmp["observations"] if o["freshness"] != "UNAVAILABLE"]
    # All 4 distinct quotes must remain visible separately without collapsing
    assert len(available_obs) == 4
    specs = {(o["mandiId"], o["variety"], o["grade"], o["reportedDate"]) for o in available_obs}
    assert specs == {
        ("mandi_pune_gultekdi", "Red", "FAQ", "2026-12-06"),
        ("mandi_pune_gultekdi", "Local", "Local", "2026-12-06"),
        ("mandi_pune_pimpri", "Local", "Non-FAQ", "2026-12-06"),
        ("mandi_pune_moshi", "Red", "FAQ", "2026-12-04"),
    }


def test_reimporting_same_feed_is_idempotent(isolated_env):
    """Requirement 4: Re-importing identical feed never creates duplicate quotes."""
    TestSession = isolated_env["SessionLocal"]
    payload = {"Onion": PUNE_ONION_RECORDS[:3], "Tomato": PUNE_TOMATO_RECORDS}

    for _ in range(3):
        ag_client = _make_mock_agmarknet_client(payload, page_limit=2)
        with TestSession() as db:
            outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
                db=db,
                commodities=("onion", "tomato"),
                client=ag_client,
            )
            assert outcome.status == "SUCCESS"
            assert outcome.pages_fetched >= 2
            assert outcome.quotes_stored == 6

    with TestSession() as db:
        live_count = (
            db.query(MandiPriceModel)
            .filter(MandiPriceModel.source != "SEEDED")
            .count()
        )
        assert live_count == 6


def test_api_timeout_retains_last_known_quote_with_original_date_and_redacts_secrets(isolated_env):
    """
    Requirement 5:
    API timeout after an earlier import preserves the last-known real quote with its original
    reporting date, ages it to DATED_LAST_KNOWN / CACHED_REAL, redacts API keys, and leaves
    commodity availability active on mandis with missing quotes.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]
    monkeypatch = isolated_env["monkeypatch"]

    secret_key = "SUPER_SECRET_AGMARKNET_KEY_999"
    initial_client = _make_mock_agmarknet_client(
        {"Onion": PUNE_ONION_RECORDS[:2], "Tomato": []},
        api_key=secret_key,
    )
    with TestSession() as db:
        first = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion",),
            client=initial_client,
        )
        assert first.status == "SUCCESS"
        assert first.quotes_stored == 2

    # Advance reference date to Dec 9 (3 days later) and simulate an API timeout during refresh
    monkeypatch.setattr(md_mod, "_current_ist_date", lambda: date(2026, 12, 9))
    timeout_client = _make_mock_agmarknet_client(
        {"Onion": PUNE_ONION_RECORDS[:2]},
        timeout_on_commodity="Onion",
        max_retries=1,
        api_key=secret_key,
    )
    with TestSession() as db:
        failed = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion",),
            client=timeout_client,
        )
        assert failed.status == "FAILED"
        assert secret_key not in (failed.error_message or "")

        runs = db.query(MarketRefreshRunModel).order_by(MarketRefreshRunModel.started_at.desc()).all()
        assert runs[0].status == "FAILED"
        assert secret_key not in (runs[0].error_message or "")

        # Moshi has no quote yet, but its mandi_commodities availability MUST remain active
        moshi_avail = (
            db.query(MandiCommodityModel)
            .filter_by(mandi_id="mandi_pune_moshi", commodity_id="onion")
            .first()
        )
        assert moshi_avail is not None and moshi_avail.active is True

    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 12.0,
            "radiusKm": 100.0,
        },
    )
    assert res.status_code == 200
    live_cmp = res.json()["data"]["livePriceComparison"]
    assert live_cmp["refreshStatus"]["status"] == "FAILED"
    assert live_cmp["comparisonAvailable"] is True

    obs_by_id = {o["mandiId"]: o for o in live_cmp["observations"]}
    for mid in ("mandi_pune_gultekdi", "mandi_pune_pimpri"):
        assert obs_by_id[mid]["reportedDate"] == "2026-12-06"
        assert obs_by_id[mid]["ageDays"] == 3
        assert obs_by_id[mid]["freshness"] == "DATED_LAST_KNOWN"
        assert obs_by_id[mid]["classification"] == "CACHED_REAL"

    assert obs_by_id["mandi_pune_moshi"]["freshness"] == "UNAVAILABLE"
    assert obs_by_id["mandi_pune_moshi"]["handlesCommodity"] is True
    assert obs_by_id["mandi_pune_moshi"]["modalPrice"] is None


def test_timeout_or_missing_without_cache_never_fabricates_price(isolated_env):
    """
    Requirement 6:
    When no imported live quotes exist (e.g. initial timeout/outage), the live-price path
    NEVER falls back to old 2026-08-21 seeded demo rows or hardcoded modal prices.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]

    # Confirm 2026-08-21 SEEDED demo row exists for Gultekdi while Pimpri/Moshi have no rows
    with TestSession() as db:
        seeded = (
            db.query(MandiPriceModel)
            .filter_by(mandi_id="mandi_pune_gultekdi", commodity_id="onion")
            .first()
        )
        assert seeded is not None and seeded.price_date == "2026-08-21"
        assert MarketDataService.get_latest_price("mandi_pune_gultekdi", "onion", db) == (
            None,
            md_mod.DataClassification.UNAVAILABLE,
        )

    # Simulate upstream timeout with empty live cache
    timeout_client = _make_mock_agmarknet_client(
        {"Onion": []},
        timeout_on_commodity="Onion",
        max_retries=0,
    )
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion",),
            client=timeout_client,
        )
        assert outcome.status == "FAILED"

    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 25.0,
            "radiusKm": 100.0,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]

    # Check the ENTIRE /analysis/run outage response in normal mode (demoMode=False):
    # no seeded ranking, no sell/wait advice, no forecast, no take-home estimates.
    assert data["demoMode"] is False
    assert data["search"]["candidateCount"] == 0
    assert data["search"]["searchStatus"] == "LIVE_PRICES_UNAVAILABLE"
    assert data["search"]["crossBoundaryCandidatesIncluded"] is False
    assert data["localMandi"] is None
    assert data["forecast"] is None
    assert data["nearbyMandis"] == []

    decision = data["decision"]
    assert decision["baseDecision"] == "UNAVAILABLE"
    assert decision["finalRecommendation"] == "UNAVAILABLE"
    assert decision["riskOverrideApplied"] is False
    assert decision["recommendedMandi"] is None
    assert decision["decisionConfidence"] == 0.0
    assert "LIVE_PRICES_UNAVAILABLE" in decision["reasonCodes"]
    assert "FEED_REFRESH_FAILED" in decision["reasonCodes"]

    provenance = data["dataProvenance"]
    assert provenance["buyerDataClassification"] == "UNAVAILABLE"
    assert provenance["coverage"]["candidatesFound"] == 0
    assert provenance["coverage"]["eligibleMandisInRadius"] >= 3
    assert provenance["coverage"]["analysisMode"] == "LIVE"
    assert provenance["coverage"]["livePriceComparisonAvailable"] is False

    live_cmp = data["livePriceComparison"]
    assert live_cmp["comparisonAvailable"] is False
    assert live_cmp["refreshStatus"]["status"] == "FAILED"
    assert live_cmp["comparableGroups"] == []
    assert live_cmp["refreshStatus"]["errorMessage"] is None
    assert live_cmp["unavailableReason"] == "Mandi prices are temporarily unavailable. Please try again later."
    obs_by_id = {o["mandiId"]: o for o in live_cmp["observations"]}
    assert {"mandi_pune_gultekdi", "mandi_pune_pimpri", "mandi_pune_moshi"}.issubset(obs_by_id.keys())
    for obs in live_cmp["observations"]:
        assert obs["handlesCommodity"] is True
        assert obs["freshness"] == "UNAVAILABLE"
        assert obs["classification"] == "UNAVAILABLE"
        assert obs["modalPrice"] is None
        assert obs["estimatedGrossSaleValue"] is None
        assert obs["reportedDate"] != "2026-08-21"


def test_ambiguous_market_and_unestablished_unit_and_missing_key_rejected(isolated_env):
    """Ensure ambiguous market names, invalid units, and missing API key fail safely."""
    TestSession = isolated_env["SessionLocal"]

    bad_records = [
        # Ambiguous market name "Pune"
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "Pune",
            "commodity": "Onion",
            "variety": "Local",
            "grade": "Local",
            "arrival_date": "06/12/2026",
            "min_price": 2000,
            "max_price": 3000,
            "modal_price": 2500,
        },
        # Explicit non-quintal unit
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "APMC Pune ",
            "commodity": "Onion",
            "variety": "Local",
            "grade": "Local",
            "arrival_date": "06/12/2026",
            "unit": "INR/kg",
            "min_price": 20,
            "max_price": 35,
            "modal_price": 28,
        },
        # Scale anomaly without explicit unit (< 100 INR) -> unit not established
        {
            "state": "Maharashtra",
            "district": "Pune",
            "market": "Pune(Pimpri) ",
            "commodity": "Tomato",
            "variety": "Local",
            "grade": "Local",
            "arrival_date": "06/12/2026",
            "min_price": 12,
            "max_price": 20,
            "modal_price": 15,
        },
    ]

    ag_client = _make_mock_agmarknet_client({"Onion": bad_records[:2], "Tomato": bad_records[2:]})
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion", "tomato"),
            client=ag_client,
        )
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 0
    assert outcome.quotes_skipped == 3
    assert outcome.skip_reasons["ambiguous_market_mapping"] == 1
    assert outcome.skip_reasons["unsupported_unit:inr/kg"] == 1
    assert outcome.skip_reasons["unit_not_established_or_price_anomaly"] == 1

    # Missing DATA_GOV_API_KEY skips safely without embedding sample key
    no_key_client = AgmarknetClient(api_key="", max_retries=0)
    with TestSession() as db:
        skipped = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion",),
            client=no_key_client,
        )
        assert skipped.status == "SKIPPED"
        assert "DATA_GOV_API_KEY" in (skipped.error_message or "")


def test_sqlite_compatibility_migration_preserves_existing_rows(tmp_path, monkeypatch):
    """Ensure init_db() upgrades legacy mandi_prices schema non-destructively."""
    legacy_db = tmp_path / "legacy_pre_migration.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript(
        """
        CREATE TABLE states (state_id TEXT PRIMARY KEY, state_name TEXT UNIQUE NOT NULL, active BOOLEAN NOT NULL, source_classification TEXT NOT NULL);
        CREATE TABLE districts (district_id TEXT PRIMARY KEY, state_id TEXT NOT NULL, district_name TEXT NOT NULL, active BOOLEAN NOT NULL, source_classification TEXT NOT NULL);
        CREATE TABLE commodities (commodity_id TEXT PRIMARY KEY, commodity_name TEXT NOT NULL, commodity_category TEXT NOT NULL, perishability_class TEXT NOT NULL, legacy_crop_group TEXT NOT NULL, unit TEXT NOT NULL, active BOOLEAN NOT NULL);
        CREATE TABLE mandis (mandi_id TEXT PRIMARY KEY, mandi_name TEXT NOT NULL, state_id TEXT NOT NULL, district_id TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL, active BOOLEAN NOT NULL, location_classification TEXT NOT NULL);
        CREATE TABLE mandi_commodities (mandi_id TEXT NOT NULL, commodity_id TEXT NOT NULL, active BOOLEAN NOT NULL, source_classification TEXT NOT NULL, PRIMARY KEY (mandi_id, commodity_id));
        CREATE TABLE mandi_prices (price_id TEXT PRIMARY KEY, mandi_id TEXT NOT NULL, commodity_id TEXT NOT NULL, price_date TEXT NOT NULL, min_price REAL NOT NULL, modal_price REAL NOT NULL, max_price REAL NOT NULL, source_classification TEXT NOT NULL);
        INSERT INTO states VALUES ('maharashtra', 'Maharashtra', 1, 'REAL');
        INSERT INTO districts VALUES ('pune', 'maharashtra', 'Pune', 1, 'REAL');
        INSERT INTO commodities VALUES ('onion', 'Onion', 'Vegetable', 'MODERATELY_PERISHABLE', 'PERISHABLE', 'quintal', 1);
        INSERT INTO mandis VALUES ('mandi_pune_gultekdi', 'APMC Pune (Gultekdi)', 'maharashtra', 'pune', 18.4975, 73.8644, 1, 'REAL');
        INSERT INTO mandi_commodities VALUES ('mandi_pune_gultekdi', 'onion', 1, 'REAL');
        INSERT INTO mandi_prices VALUES ('legacy-row-1', 'mandi_pune_gultekdi', 'onion', '2026-08-21', 2100.0, 2350.0, 2550.0, 'SEEDED');
        """
    )
    conn.commit()
    conn.close()

    mig_engine = create_engine(f"sqlite:///{legacy_db}", connect_args={"check_same_thread": False}, future=True)
    MigSession = sessionmaker(autocommit=False, autoflush=False, bind=mig_engine)
    monkeypatch.setattr(db_session_module, "engine", mig_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", MigSession)
    monkeypatch.setattr(seed_data_module, "SessionLocal", MigSession)

    try:
        db_session_module.init_db()
        seed_data_module.seed_database()

        with MigSession() as db:
            legacy_row = db.query(MandiPriceModel).filter_by(price_id="legacy-row-1").first()
            assert legacy_row is not None
            assert legacy_row.modal_price == 2350.0
            assert legacy_row.source == "SEEDED"
            assert legacy_row.unit == "INR/quintal"

            # Verify Pimpri and Moshi were seeded as mandis WITHOUT fabricated demo prices
            assert db.query(MandiModel).filter_by(mandi_id="mandi_pune_pimpri").first() is not None
            assert db.query(MandiModel).filter_by(mandi_id="mandi_pune_moshi").first() is not None
            assert db.query(MandiPriceModel).filter_by(mandi_id="mandi_pune_pimpri").count() == 0
            assert db.query(MandiPriceModel).filter_by(mandi_id="mandi_pune_moshi").count() == 0
    finally:
        mig_engine.dispose()


def test_one_stale_quote_live_mode_shows_dated_quote_and_withholds_legacy_cards(isolated_env):
    """
    Case 2: One stale cached quote (`demoMode=False`).
    Shows the dated last-known quote with original reporting date, gross sale value,
    and unavailable comparison reason while withholding legacy recommendation cards.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]
    monkeypatch = isolated_env["monkeypatch"]

    monkeypatch.setattr(md_mod, "_current_ist_date", lambda: date(2026, 12, 6))
    stale_record = [{**PUNE_ONION_RECORDS[1], "arrival_date": "02/12/2026"}]
    ag_client = _make_mock_agmarknet_client({"Onion": stale_record})
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db, commodities=("onion",), client=ag_client
        )
        assert outcome.status == "SUCCESS"
        assert outcome.quotes_stored == 1

    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 20.0,
            "radiusKm": 100.0,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]
    _assert_legacy_pipeline_gated(data)
    assert data["search"]["searchStatus"] == "LIVE_QUOTES_ONLY"
    assert "UNCOMPARABLE_OR_SINGLE_QUOTE" in data["decision"]["reasonCodes"]

    live_cmp = data["livePriceComparison"]
    assert live_cmp["comparisonAvailable"] is False
    assert live_cmp["comparableMandiCount"] == 1
    assert live_cmp["comparableGroups"] == []
    assert "only 1 verified quote is available" in live_cmp["unavailableReason"]

    obs_by_id = {o["mandiId"]: o for o in live_cmp["observations"]}
    gultekdi = obs_by_id["mandi_pune_gultekdi"]
    assert gultekdi["modalPrice"] == 2800.0
    assert gultekdi["estimatedGrossSaleValue"] == 56000.0
    assert gultekdi["reportedDate"] == "2026-12-02"
    assert gultekdi["ageDays"] == 4
    assert gultekdi["freshness"] == "DATED_LAST_KNOWN"
    assert gultekdi["classification"] == "CACHED_REAL"
    assert gultekdi["source"] == "AGMARKNET / data.gov.in"
    assert obs_by_id["mandi_pune_pimpri"]["freshness"] == "UNAVAILABLE"
    assert obs_by_id["mandi_pune_moshi"]["freshness"] == "UNAVAILABLE"


def test_one_current_quote_live_mode_shows_single_quote_and_withholds_legacy_cards(isolated_env):
    """
    Case 3: One current quote (`demoMode=False`).
    Shows current reported quote and gross sale value, explains why comparison is
    unavailable, ignores 2026-08-21 seeded Gultekdi row, and keeps legacy pipeline gated.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]

    ag_client = _make_mock_agmarknet_client({"Onion": [PUNE_ONION_RECORDS[0]]})
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db, commodities=("onion",), client=ag_client
        )
        assert outcome.status == "SUCCESS"
        assert outcome.quotes_stored == 1

    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 20.0,
            "radiusKm": 100.0,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]
    _assert_legacy_pipeline_gated(data)
    assert data["search"]["searchStatus"] == "LIVE_QUOTES_ONLY"
    assert "UNCOMPARABLE_OR_SINGLE_QUOTE" in data["decision"]["reasonCodes"]

    live_cmp = data["livePriceComparison"]
    assert live_cmp["comparisonAvailable"] is False
    assert live_cmp["comparableMandiCount"] == 1
    assert "only 1 verified quote is available" in live_cmp["unavailableReason"]

    obs_by_id = {o["mandiId"]: o for o in live_cmp["observations"]}
    pimpri = obs_by_id["mandi_pune_pimpri"]
    assert pimpri["modalPrice"] == 3100.0
    assert pimpri["estimatedGrossSaleValue"] == 62000.0
    assert pimpri["reportedDate"] == "2026-12-06"
    assert pimpri["ageDays"] == 0
    assert pimpri["freshness"] == "CURRENT"
    assert pimpri["classification"] == "REAL"
    # Seeded 2026-08-21 Gultekdi demo row must remain ignored on live mode
    assert obs_by_id["mandi_pune_gultekdi"]["freshness"] == "UNAVAILABLE"
    assert obs_by_id["mandi_pune_gultekdi"]["modalPrice"] is None


def test_two_comparable_current_quotes_show_comparison_without_legacy_decision_cards(
    isolated_env, tmp_path
):
    """
    Verify all 4 live-mode cases (empty cache, one stale quote, one current quote,
    and two comparable current quotes) plus explicit `demoMode=True`:
    - In demoMode=False, even with >= 2 comparable current quotes, legacy forecasts,
      synthetic buyer scores, sell/wait recommendations, and take-home estimates remain
      disabled in both API JSON and rendered ResultsDashboardPage HTML.
    - Explicit demoMode=True unlocks the legacy seeded pipeline beneath the Demo banner.
    """
    TestSession = isolated_env["SessionLocal"]
    api_client = isolated_env["client"]
    monkeypatch = isolated_env["monkeypatch"]

    request_payload = {
        "stateId": "maharashtra",
        "districtId": "pune",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "commodityId": "onion",
        "quantityQuintals": 25.0,
        "radiusKm": 100.0,
    }

    # 1. Empty cache during outage (demoMode=False)
    timeout_client = _make_mock_agmarknet_client(
        {"Onion": []}, timeout_on_commodity="Onion", max_retries=0
    )
    with TestSession() as db:
        AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db, commodities=("onion",), client=timeout_client
        )

    outage_data = api_client.post("/analysis/run", json=request_payload).json()["data"]
    _assert_legacy_pipeline_gated(outage_data)
    assert outage_data["search"]["searchStatus"] == "LIVE_PRICES_UNAVAILABLE"

    # Explicit demoMode=True unlocks legacy August 2026 scenario while livePriceComparison stays honest
    demo_data = api_client.post("/analysis/run", json={**request_payload, "demoMode": True}).json()["data"]
    assert demo_data["demoMode"] is True
    assert demo_data["dataProvenance"]["coverage"]["analysisMode"] == "DEMO"
    assert len(demo_data["nearbyMandis"]) >= 2
    assert demo_data["nearbyMandis"][0]["dataClassification"]["price"] == "SEEDED"
    assert demo_data["forecast"] is not None
    assert demo_data["decision"]["finalRecommendation"] == "SELL_EARLY_DUE_TO_RISK"
    assert demo_data["livePriceComparison"]["comparisonAvailable"] is False

    # 2. One stale quote (reported 2026-12-02 vs clock 2026-12-06)
    stale_only = [{**PUNE_ONION_RECORDS[1], "arrival_date": "02/12/2026"}]
    with TestSession() as db:
        AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db, commodities=("onion",), client=_make_mock_agmarknet_client({"Onion": stale_only})
        )
    one_stale_data = api_client.post("/analysis/run", json=request_payload).json()["data"]
    _assert_legacy_pipeline_gated(one_stale_data)
    assert one_stale_data["livePriceComparison"]["comparisonAvailable"] is False

    # Clear the 2026-12-02 row so Case 3 tests purely one current quote on 2026-12-06
    with TestSession() as db:
        db.query(MandiPriceModel).filter(MandiPriceModel.source != "SEEDED").delete()
        db.commit()

    # 3. One current quote (Pimpri on 2026-12-06)
    with TestSession() as db:
        AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion",),
            client=_make_mock_agmarknet_client({"Onion": [PUNE_ONION_RECORDS[0]]}),
        )
    one_current_data = api_client.post("/analysis/run", json=request_payload).json()["data"]
    _assert_legacy_pipeline_gated(one_current_data)
    assert one_current_data["livePriceComparison"]["comparisonAvailable"] is False

    # 4. Two comparable current quotes (APMC Pune + Pune(Pimpri) on 2026-12-06)
    with TestSession() as db:
        AgmarknetRefreshService.refresh_pune_spot_prices(
            db=db,
            commodities=("onion",),
            client=_make_mock_agmarknet_client({"Onion": PUNE_ONION_RECORDS[:2]}),
        )
    two_comparable_data = api_client.post("/analysis/run", json=request_payload).json()["data"]
    _assert_no_legacy_synthetic_cards(two_comparable_data)
    assert two_comparable_data["search"]["searchStatus"] == "LIVE_SUPPORTED_DECISION"
    assert two_comparable_data["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
    assert two_comparable_data["liveMarketDecision"]["decisionSupported"] is True
    assert two_comparable_data["livePriceComparison"]["comparisonAvailable"] is True
    assert two_comparable_data["livePriceComparison"]["comparableMandiCount"] == 2

    # Pipe all 5 exact backend /analysis/run JSON payloads into real React ResultsDashboardPage SSR
    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    test_script = frontend_dir / "tests" / "dashboardOutage.test.mjs"
    node_bin = shutil.which("node")
    assert node_bin is not None, "Node runtime required for full dashboard verification"
    assert (frontend_dir / "node_modules").exists(), "frontend/node_modules required for SSR test"

    payload_file = tmp_path / "dashboard_payloads.json"
    payload_file.write_text(
        json.dumps(
            {
                "outageResult": outage_data,
                "oneStaleResult": one_stale_data,
                "oneCurrentResult": one_current_data,
                "liveResult": two_comparable_data,
                "demoResult": demo_data,
            }
        ),
        encoding="utf-8",
    )

    proc = subprocess.run(
        [node_bin, str(test_script), "--json-file", str(payload_file)],
        cwd=str(frontend_dir),
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"Dashboard verification failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    assert "FRONTEND DASHBOARD & FORM TESTS PASSED" in proc.stdout


def test_postgres_url_normalization_and_migration_sql_compatibility(monkeypatch):
    """
    Verify Render PostgreSQL readiness:
    - Legacy `postgres://` URLs normalize to `postgresql://`.
    - All ORM tables compile cleanly under PostgreSQL DDL.
    - Schema compatibility migration generates valid PostgreSQL `ALTER TABLE` + `TIMESTAMP`
      and `CREATE UNIQUE INDEX IF NOT EXISTS` statements.
    """
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    assert (
        db_session_module.normalize_database_url("postgres://u:p@dpg-1.render.com:5432/fasal")
        == "postgresql://u:p@dpg-1.render.com:5432/fasal"
    )
    assert (
        db_session_module.normalize_database_url("sqlite:///./fasal_disha.db")
        == "sqlite:///./fasal_disha.db"
    )

    pg_dialect = postgresql.dialect()
    compiled_tables = {
        tbl.name: str(CreateTable(tbl).compile(dialect=pg_dialect))
        for tbl in db_session_module.Base.metadata.sorted_tables
    }
    assert "mandi_prices" in compiled_tables
    assert "market_refresh_runs" in compiled_tables

    executed_sql: List[str] = []

    class _DummyDialect:
        name = "postgresql"

    class _DummyConn:
        dialect = _DummyDialect()

        def execute(self, stmt):
            executed_sql.append(str(stmt))
            return None

    def _legacy_cols(_conn, table_name: str):
        if table_name == "districts":
            return {"district_id", "state_id", "district_name", "active", "source_classification"}
        if table_name == "mandi_prices":
            return {
                "price_id",
                "mandi_id",
                "commodity_id",
                "price_date",
                "min_price",
                "modal_price",
                "max_price",
                "source_classification",
            }
        return set()

    monkeypatch.setattr(db_session_module, "_column_names", _legacy_cols)
    db_session_module._apply_schema_compatibility_migration(_DummyConn())

    joined = "\n".join(executed_sql)
    assert "ALTER TABLE mandi_prices ADD COLUMN fetched_at TIMESTAMP" in joined
    assert "ALTER TABLE districts ADD COLUMN latitude FLOAT" in joined
    assert "CREATE UNIQUE INDEX IF NOT EXISTS uq_mandi_price_observation" in joined
    assert "CREATE INDEX IF NOT EXISTS idx_price_live_lookup" in joined


def test_refresh_cli_distinguishes_imported_zero_usable_failed_and_missing_key(
    isolated_env, monkeypatch, capsys
):
    """
    Verify `scripts.refresh_mandi_prices.main()` reads runtime key, uses the same DB,
    redacts secrets, preserves prior cache on failure, and distinguishes:
    1) IMPORTED_QUOTES (exit 0)
    2) ZERO_USABLE_QUOTES (exit 0, quotes_stored=0, cache preserved)
    3) FAILED (exit 1, cache preserved)
    4) SKIPPED_MISSING_CONFIG (exit 1)
    """
    from scripts import refresh_mandi_prices as cli_mod

    TestSession = isolated_env["SessionLocal"]
    monkeypatch.setattr(cli_mod, "engine", isolated_env["engine"])
    monkeypatch.setattr(cli_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(cli_mod, "init_db", db_session_module.init_db)
    monkeypatch.setattr(cli_mod, "seed_database", seed_data_module.seed_database)

    secret_val = "SECRET_RUNTIME_DG_KEY_888"

    # 1. Missing DATA_GOV_API_KEY -> SKIPPED_MISSING_CONFIG, exit 1
    monkeypatch.setattr(ag_mod.settings, "DATA_GOV_API_KEY", "")
    rc_missing = cli_mod.main(["--commodities", "onion", "tomato"])
    out_missing = json.loads(capsys.readouterr().out)
    assert rc_missing == 1
    assert out_missing["status"] == "SKIPPED"
    assert out_missing["result_classification"] == "SKIPPED_MISSING_CONFIG"
    assert out_missing["database_dialect"] == "sqlite"

    # 2. Successful import -> IMPORTED_QUOTES, exit 0
    monkeypatch.setattr(ag_mod.settings, "DATA_GOV_API_KEY", secret_val)
    monkeypatch.setattr(
        ag_mod,
        "AgmarknetClient",
        lambda **kwargs: _make_mock_agmarknet_client(
            {"Onion": PUNE_ONION_RECORDS, "Tomato": PUNE_TOMATO_RECORDS},
            api_key=secret_val,
        ),
    )
    rc_ok = cli_mod.main(["--commodities", "onion", "tomato"])
    raw_ok = capsys.readouterr().out
    out_ok = json.loads(raw_ok)
    assert rc_ok == 0
    assert out_ok["status"] == "SUCCESS"
    assert out_ok["result_classification"] == "IMPORTED_QUOTES"
    assert out_ok["quotes_stored"] == 6
    assert secret_val not in raw_ok

    # 3. Upstream 200 OK with only Onion Green / unmapped rows -> ZERO_USABLE_QUOTES, exit 0, cache intact
    monkeypatch.setattr(
        ag_mod,
        "AgmarknetClient",
        lambda **kwargs: _make_mock_agmarknet_client(
            {"Onion": [PUNE_ONION_RECORDS[3]], "Tomato": []},
            api_key=secret_val,
        ),
    )
    rc_zero = cli_mod.main(["--states", "maharashtra", "--district", "Pune", "--commodities", "onion", "tomato"])
    out_zero = json.loads(capsys.readouterr().out)
    assert rc_zero == 0
    assert out_zero["status"] == "SUCCESS"
    assert out_zero["result_classification"] == "ZERO_USABLE_QUOTES"
    assert out_zero["quotes_stored"] == 0
    assert out_zero["quotes_skipped"] == 1

    # 4. Upstream timeout -> FAILED, exit 1, no key leaked, prior 6 quotes preserved
    monkeypatch.setattr(
        ag_mod,
        "AgmarknetClient",
        lambda **kwargs: _make_mock_agmarknet_client(
            {"Onion": []},
            timeout_on_commodity="Onion",
            max_retries=0,
            api_key=secret_val,
        ),
    )
    rc_fail = cli_mod.main(["--commodities", "onion", "tomato"])
    raw_fail = capsys.readouterr().out
    out_fail = json.loads(raw_fail)
    assert rc_fail == 1
    assert out_fail["status"] == "FAILED"
    assert out_fail["result_classification"] == "FAILED"
    assert secret_val not in raw_fail

    with TestSession() as db:
        preserved = db.query(MandiPriceModel).filter(MandiPriceModel.source != "SEEDED").count()
        assert preserved == 6


class _LogRecordCapture(logging.Handler):
    """Capture formatted log messages alongside raw LogRecord objects for secret inspection."""

    def __init__(self) -> None:
        super().__init__(level=logging.INFO)
        self.records: List[logging.LogRecord] = []
        self.messages: List[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)
        self.messages.append(self.format(record))

    def clear(self) -> None:
        self.records.clear()
        self.messages.clear()


def test_httpx_info_logging_redacts_api_key_while_request_carries_it_and_preserves_unrelated_logs(
    monkeypatch,
):
    """
    Verify HTTPX INFO request logs redact `api-key` values at the `httpx` logger source:
    - Outgoing AGMARKNET requests sent via `AgmarknetClient` still carry the real `api-key` param.
    - `httpx` INFO logs (both directly and propagated to root) emit `api-key=REDACTED` and never
      contain the dummy key in formatted text or `record.args`.
    - Unrelated HTTPX requests without `api-key` continue logging normally at INFO.
    """
    httpx_logger = logging.getLogger("httpx")
    root_logger = logging.getLogger()
    prev_httpx_level = httpx_logger.level
    prev_root_level = root_logger.level
    httpx_capture = _LogRecordCapture()
    root_capture = _LogRecordCapture()

    httpx_logger.addHandler(httpx_capture)
    root_logger.addHandler(root_capture)
    httpx_logger.setLevel(logging.INFO)
    root_logger.setLevel(logging.INFO)

    dummy_key = "DUMMY_SYNTHETIC_HTTPX_KEY_909"
    monkeypatch.setattr(ag_mod.settings, "DATA_GOV_API_KEY", "")

    observed_agmarknet_urls: List[httpx.URL] = []

    def _agmarknet_handler(request: httpx.Request) -> httpx.Response:
        observed_agmarknet_urls.append(request.url)
        return httpx.Response(
            200,
            json={
                "total": len(PUNE_ONION_RECORDS),
                "count": len(PUNE_ONION_RECORDS),
                "records": PUNE_ONION_RECORDS,
            },
            request=request,
        )

    def _unrelated_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True}, request=request)

    try:
        # Installing the filter again stays idempotent on the HTTPX source logger
        install_httpx_log_redaction_filter()
        filter_count = sum(
            1 for flt in httpx_logger.filters if isinstance(flt, HttpxSecretRedactionFilter)
        )
        assert filter_count == 1

        ag_http = httpx.Client(transport=httpx.MockTransport(_agmarknet_handler))
        ag_client = AgmarknetClient(
            api_key=dummy_key,
            http_client=ag_http,
            sleep_fn=lambda _: None,
        )
        batch = ag_client.fetch_spot_records("Onion")
        assert len(batch.records) == len(PUNE_ONION_RECORDS)
        assert len(observed_agmarknet_urls) == 1
        assert observed_agmarknet_urls[0].params.get("api-key") == dummy_key

        with httpx.Client(transport=httpx.MockTransport(_unrelated_handler)) as public_client:
            resp = public_client.get(
                "https://example.invalid/mandi-feed",
                params={"district": "pune", "crop": "onion"},
            )
            assert resp.status_code == 200

        for capture in (httpx_capture, root_capture):
            ag_logs = [m for m in capture.messages if "api.data.gov.in" in m]
            assert len(ag_logs) == 1
            assert "HTTP Request: GET " in ag_logs[0]
            assert "api-key=REDACTED" in ag_logs[0]
            assert dummy_key not in "\n".join(capture.messages)
            for rec in capture.records:
                assert dummy_key not in rec.getMessage()
                assert dummy_key not in repr(rec.args)

            unrelated_logs = [
                m
                for m in capture.messages
                if "https://example.invalid/mandi-feed?district=pune&crop=onion" in m
            ]
            assert len(unrelated_logs) == 1
            assert "HTTP Request: GET " in unrelated_logs[0]
    finally:
        httpx_logger.removeHandler(httpx_capture)
        root_logger.removeHandler(root_capture)
        httpx_logger.setLevel(prev_httpx_level)
        root_logger.setLevel(prev_root_level)


def test_startup_background_refresh_opt_in_disabled_by_default_and_handles_success_and_failure(
    tmp_path, monkeypatch
):
    """
    Verify opt-in `AGMARKNET_REFRESH_ON_STARTUP`:
    1. Off by default (`False`): startup does not invoke AGMARKNET.
    2. When `True` and upstream responds cleanly: runs in background AFTER DB init, does not block
       `/health`, logs outcome + HTTPX INFO requests without leaking `DATA_GOV_API_KEY`, and
       populates live quotes for normal farmer flow without seeded fallback.
    3. When `True` and upstream fails/times out: app still boots cleanly (`/health` 200), logs
       sanitized error without `DATA_GOV_API_KEY`, and normal farmer flow stays free of seeded fallback.
    """
    import threading
    import time
    from app import main as app_main_module

    api_capture = _LogRecordCapture()
    httpx_capture = _LogRecordCapture()
    httpx_logger = logging.getLogger("httpx")
    prev_httpx_level = httpx_logger.level

    app_main_module.logger.addHandler(api_capture)
    httpx_logger.addHandler(httpx_capture)
    httpx_logger.setLevel(logging.INFO)

    secret_key = "SUPER_SECRET_STARTUP_KEY_777"

    def _setup_isolated_db(name: str):
        db_file = tmp_path / f"{name}.db"
        eng = create_engine(
            f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True
        )
        LocalSess = sessionmaker(autocommit=False, autoflush=False, bind=eng)
        monkeypatch.setattr(db_session_module, "engine", eng)
        monkeypatch.setattr(db_session_module, "SessionLocal", LocalSess)
        monkeypatch.setattr(seed_data_module, "SessionLocal", LocalSess)
        monkeypatch.setattr(ag_mod, "SessionLocal", LocalSess)
        monkeypatch.setattr(md_mod, "_current_ist_date", lambda: date(2026, 12, 6))

        def _override_get_db():
            db = LocalSess()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[db_session_module.get_db] = _override_get_db
        return eng

    def _wait_task_done(task, timeout_s: float = 5.0):
        deadline = time.monotonic() + timeout_s
        while task is not None and not task.done() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert task is not None and task.done(), "Startup refresh background task did not finish cleanly"

    try:
        # Case 1: Default off -> no startup refresh task scheduled
        called_count = {"calls": 0}
        eng1 = _setup_isolated_db("startup_off")
        try:
            monkeypatch.setattr(app_main_module.settings, "AGMARKNET_REFRESH_ON_STARTUP", False)
            monkeypatch.setattr(
                ag_mod,
                "AgmarknetClient",
                lambda **kw: called_count.__setitem__("calls", called_count["calls"] + 1),
            )
            with TestClient(app) as client:
                assert client.get("/health").status_code == 200
                assert app.state.startup_refresh_task is None
                assert called_count["calls"] == 0
        finally:
            app.dependency_overrides.pop(db_session_module.get_db, None)
            eng1.dispose()

        # Case 2: Enabled + slow upstream -> /health succeeds before fetch completes; background import populates quotes
        api_capture.clear()
        httpx_capture.clear()
        eng2 = _setup_isolated_db("startup_success")
        fetch_started = threading.Event()
        release_fetch = threading.Event()
        observed_request_keys: List[str | None] = []
        try:
            def _gated_handler(request: httpx.Request) -> httpx.Response:
                observed_request_keys.append(request.url.params.get("api-key"))
                fetch_started.set()
                assert release_fetch.wait(timeout=5.0), "Test timeout waiting to release mock transport"
                commodity = request.url.params.get("filters[commodity]", "")
                recs = (
                    PUNE_ONION_RECORDS
                    if commodity == "Onion"
                    else (PUNE_TOMATO_RECORDS if commodity == "Tomato" else [])
                )
                return httpx.Response(
                    200,
                    json={"total": len(recs), "count": len(recs), "records": recs},
                    request=request,
                )

            gated_http = httpx.Client(transport=httpx.MockTransport(_gated_handler))
            monkeypatch.setattr(app_main_module.settings, "AGMARKNET_REFRESH_ON_STARTUP", True)
            monkeypatch.setattr(app_main_module.settings, "DATA_GOV_API_KEY", secret_key)
            monkeypatch.setattr(
                ag_mod,
                "AgmarknetClient",
                lambda **kw: AgmarknetClient(
                    api_key=secret_key, http_client=gated_http, sleep_fn=lambda _: None
                ),
            )

            with TestClient(app) as client:
                # App starts & answers /health BEFORE upstream fetch completes
                assert fetch_started.wait(timeout=2.0)
                assert client.get("/health").status_code == 200
                task = app.state.startup_refresh_task
                assert task is not None and not task.done()

                release_fetch.set()
                _wait_task_done(task)

                res = client.post(
                    "/analysis/run",
                    json={
                        "stateId": "maharashtra",
                        "districtId": "pune",
                        "latitude": 18.5204,
                        "longitude": 73.8567,
                        "commodityId": "onion",
                        "quantityQuintals": 20.0,
                        "radiusKm": 100.0,
                    },
                )
                assert res.status_code == 200
                data = res.json()["data"]
                _assert_no_legacy_synthetic_cards(data)
                assert data["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
                assert data["liveMarketDecision"]["decisionSupported"] is True
                assert data["livePriceComparison"]["comparisonAvailable"] is True
                assert data["livePriceComparison"]["comparableMandiCount"] == 3
                assert data["livePriceComparison"]["refreshStatus"]["status"] == "SUCCESS"

                assert len(observed_request_keys) >= 2
                assert all(key == secret_key for key in observed_request_keys)

                joined_api_logs = "\n".join(api_capture.messages)
                assert "IMPORTED_QUOTES" in joined_api_logs
                assert secret_key not in joined_api_logs

                agmarknet_httpx_logs = [m for m in httpx_capture.messages if "api-key=" in m]
                assert len(agmarknet_httpx_logs) >= 2
                assert all("HTTP Request: GET " in m for m in agmarknet_httpx_logs)
                assert all("api-key=REDACTED" in m for m in agmarknet_httpx_logs)
                assert any("/health" in m for m in httpx_capture.messages)
                assert secret_key not in "\n".join(httpx_capture.messages)
                for rec in httpx_capture.records:
                    assert secret_key not in rec.getMessage()
                    assert secret_key not in repr(rec.args)
        finally:
            release_fetch.set()
            app.dependency_overrides.pop(db_session_module.get_db, None)
            eng2.dispose()

        # Case 3: Enabled + upstream failure -> app boots normally, sanitized error logged, zero seeded prices shown
        api_capture.clear()
        httpx_capture.clear()
        eng3 = _setup_isolated_db("startup_fail")
        try:
            failing_client = _make_mock_agmarknet_client(
                {"Onion": []},
                timeout_on_commodity="Onion",
                max_retries=0,
                api_key=secret_key,
            )
            monkeypatch.setattr(app_main_module.settings, "AGMARKNET_REFRESH_ON_STARTUP", True)
            monkeypatch.setattr(app_main_module.settings, "DATA_GOV_API_KEY", secret_key)
            monkeypatch.setattr(ag_mod, "AgmarknetClient", lambda **kw: failing_client)

            with TestClient(app) as client:
                assert client.get("/health").status_code == 200
                _wait_task_done(app.state.startup_refresh_task)

                res = client.post(
                    "/analysis/run",
                    json={
                        "stateId": "maharashtra",
                        "districtId": "pune",
                        "latitude": 18.5204,
                        "longitude": 73.8567,
                        "commodityId": "onion",
                        "quantityQuintals": 20.0,
                        "radiusKm": 100.0,
                    },
                )
                assert res.status_code == 200
                data = res.json()["data"]
                _assert_legacy_pipeline_gated(data)
                assert data["search"]["searchStatus"] == "LIVE_PRICES_UNAVAILABLE"
                assert data["livePriceComparison"]["comparisonAvailable"] is False
                assert data["livePriceComparison"]["refreshStatus"]["status"] == "FAILED"
                for obs in data["livePriceComparison"]["observations"]:
                    assert obs["modalPrice"] is None
                    assert obs["reportedDate"] != "2026-08-21"
                joined_api_logs = "\n".join(api_capture.messages)
                assert "FAILED" in joined_api_logs
                assert secret_key not in joined_api_logs
                assert secret_key not in "\n".join(httpx_capture.messages)
                for rec in httpx_capture.records:
                    assert secret_key not in rec.getMessage()
                    assert secret_key not in repr(rec.args)
                assert secret_key not in json.dumps(data)
        finally:
            app.dependency_overrides.pop(db_session_module.get_db, None)
            eng3.dispose()
    finally:
        app_main_module.logger.removeHandler(api_capture)
        httpx_logger.removeHandler(httpx_capture)
        httpx_logger.setLevel(prev_httpx_level)
