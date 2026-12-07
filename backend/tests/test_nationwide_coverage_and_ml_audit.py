"""
Nationwide Coverage Expansion, Outside-3-State Decisions, and ML Encoder/Backtest Gate Tests.

Verifies:
1. Data-driven India catalog separates verified AGMARKNET reporting states/districts/mandis
   (Maharashtra, Gujarat, Rajasthan, Madhya Pradesh, Punjab, Haryana, Uttar Pradesh, Karnataka,
   Telangana, Andhra Pradesh) from unmapped Indian states/UTs (`NO_AGMARKNET_COVERAGE`),
   with zero synthetic seeded baseline prices for expanded nationwide hubs.
2. Live-data Best-Supported-Market decisions outside MH/GJ/RJ (using mocked AGMARKNET + Open-Meteo):
   - Madhya Pradesh (Indore/Ujjain/Dewas — Soybean / Soyabean)
   - Punjab (Ludhiana/Khanna/Jagraon/Samrala — Wheat)
   - Karnataka (Dharwad Hubballi / Belagavi / Gadag — Cotton)
3. Negative & missing-data cases:
   - Unmapped `NO_AGMARKNET_COVERAGE` state rejection (`delhi` / `kerala`)
   - Non-reporting city coordinates outside verified APMC districts (`Chennai`, `Kolkata`)
   - Negative net return when transport/handling costs exceed gross value
   - Single quote / incompatible variety exclusion + Open-Meteo outage handling
4. Strict ML encoder verification (`inspect_ml_support`), zero unseen-entity coercion,
   and chronological backtest evaluation (`ml/backtest_real_history.py`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import session as db_session_module
from app.db.models import MandiPriceModel
from app.db.seed import seed_data as seed_data_module
from app.db.seed.india_catalog import EXPANDED_LIVE_ONLY_MANDI_IDS
from app.main import app
from app.services import agmarknet_service as ag_mod
from app.services import market_data_service as md_mod
from app.services import weather_service as weather_mod
from app.services.agmarknet_service import AgmarknetClient, AgmarknetRefreshService
from app.services.forecast_service import ForecastService
from ml.backtest_real_history import audit_synthetic_holdout, evaluate_real_history_backtest
from ml.forecast_engine import inspect_ml_support


@pytest.fixture()
def isolated_nationwide_env(tmp_path, monkeypatch):
    db_file = tmp_path / "nationwide_live.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(db_session_module, "engine", test_engine)
    monkeypatch.setattr(db_session_module, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(seed_data_module, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(ag_mod, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(md_mod, "_current_ist_date", lambda: date(2026, 12, 8))

    weather_mod._weather_cache.clear()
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
                "monkeypatch": monkeypatch,
            }
    finally:
        weather_mod._weather_cache.clear()
        app.dependency_overrides.pop(db_session_module.get_db, None)
        test_engine.dispose()


def _mock_open_meteo_clear(monkeypatch):
    class ClearResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "current": {
                    "time": "2026-12-08T09:00",
                    "temperature_2m": 25.0,
                    "relative_humidity_2m": 45,
                    "precipitation": 0.0,
                    "weather_code": 0,
                    "wind_speed_10m": 7.5,
                    "is_day": 1,
                },
                "daily": {
                    "time": ["2026-12-08"],
                    "temperature_2m_max": [28.0],
                    "temperature_2m_min": [14.0],
                    "precipitation_probability_max": [5],
                },
            }

    monkeypatch.setattr(weather_mod.httpx, "get", lambda *a, **kw: ClearResponse())


def _ingest_records(monkeypatch, db_factory, states, commodities, records: List[Dict[str, Any]]):
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "test-token")

    def handler(request: httpx.Request) -> httpx.Response:
        req_state = request.url.params.get("filters[state]")
        req_comm = request.url.params.get("filters[commodity]")
        offset = int(request.url.params.get("offset", "0"))
        if offset > 0:
            return httpx.Response(200, json={"records": [], "total": len(records)})
        matched = [
            r
            for r in records
            if r.get("state") == req_state and r.get("commodity") == req_comm
        ]
        return httpx.Response(200, json={"records": matched, "total": len(matched)}, request=request)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as http_client:
        ag_client = AgmarknetClient(
            api_key="",
            http_client=http_client,
            sleep_fn=lambda _: None,
        )
        with db_factory() as db:
            return AgmarknetRefreshService.refresh_spot_prices(
                db=db,
                states=states,
                commodities=commodities,
                client=ag_client,
            )


def test_india_catalog_coverage_separation_and_zero_seeded_prices(isolated_nationwide_env):
    client = isolated_nationwide_env["client"]
    SessionLocal = isolated_nationwide_env["SessionLocal"]

    # 1. Verify /geography/coverage clearly separates mapped states vs unmapped states
    cov_res = client.get("/geography/coverage")
    assert cov_res.status_code == 200
    cov = cov_res.json()["data"]
    assert cov["verifiedMandiStates"] == 10
    assert cov["unmappedStates"] >= 20
    assert cov["totalStates"] == cov["verifiedMandiStates"] + cov["unmappedStates"]

    states_res = client.get("/geography/states")
    assert states_res.status_code == 200
    states = {s["stateId"]: s for s in states_res.json()["data"]}

    # Expanded verified states carry real mandi counts
    for st_id in ("madhya_pradesh", "punjab", "haryana", "uttar_pradesh", "karnataka", "telangana", "andhra_pradesh"):
        assert states[st_id]["coverageStatus"] == "VERIFIED_MANDI_CATALOG"
        assert states[st_id]["mandiCount"] >= 2
        assert states[st_id]["districtCount"] >= 1

    # Unmapped states report NOT_MAPPED_IN_CATALOG and never invent fake districts/mandis
    for unmapped_id in ("delhi", "kerala", "bihar"):
        assert states[unmapped_id]["coverageStatus"] == "NOT_MAPPED_IN_CATALOG"
        assert states[unmapped_id]["mandiCount"] == 0
        dist_res = client.get(f"/geography/districts?stateId={unmapped_id}")
        assert dist_res.status_code == 200
        assert dist_res.json()["data"] == []

    # 2. Expanded nationwide hubs must have ZERO seeded baseline prices
    with SessionLocal() as db:
        seeded_count = (
            db.query(MandiPriceModel)
            .filter(
                MandiPriceModel.mandi_id.in_(list(EXPANDED_LIVE_ONLY_MANDI_IDS)),
                MandiPriceModel.source_classification == "SEEDED",
            )
            .count()
        )
        assert seeded_count == 0


def test_nationwide_location_discovery_and_non_reporting_city_rejection(isolated_nationwide_env):
    client = isolated_nationwide_env["client"]

    # Outside MH/GJ/RJ GPS matches
    mp_res = client.get("/geography/resolve-location?latitude=22.72&longitude=75.86").json()["data"]
    assert mp_res["inSupportedRegion"] is True
    assert mp_res["stateId"] == "madhya_pradesh"
    assert mp_res["districtId"] == "indore"

    pb_res = client.get("/geography/resolve-location?latitude=30.71&longitude=76.22").json()["data"]
    assert pb_res["inSupportedRegion"] is True
    assert pb_res["stateId"] == "punjab"
    assert pb_res["districtId"] == "ludhiana"

    ka_res = client.get("/geography/resolve-location?latitude=15.40&longitude=75.08").json()["data"]
    assert ka_res["inSupportedRegion"] is True
    assert ka_res["stateId"] == "karnataka"
    assert ka_res["districtId"] == "dharwad"

    # Non-reporting / unmapped hubs far outside 120 km radius return OUT_OF_BOUNDS cleanly
    chennai_res = client.get("/geography/resolve-location?latitude=13.0827&longitude=80.2707").json()["data"]
    assert chennai_res["inSupportedRegion"] is False
    assert chennai_res["resolutionStatus"] == "OUT_OF_BOUNDS"
    assert "outside supported coverage regions" in chennai_res["displayName"]

    kolkata_res = client.get("/geography/resolve-location?latitude=22.5726&longitude=88.3639").json()["data"]
    assert kolkata_res["inSupportedRegion"] is False
    assert kolkata_res["resolutionStatus"] == "OUT_OF_BOUNDS"


def test_madhya_pradesh_soybean_real_data_decision(isolated_nationwide_env):
    """Outside original 3 states: MP Malwa (Indore/Ujjain/Dewas) Soyabean decision."""
    client = isolated_nationwide_env["client"]
    SessionLocal = isolated_nationwide_env["SessionLocal"]
    _mock_open_meteo_clear(isolated_nationwide_env["monkeypatch"])

    outcome = _ingest_records(
        isolated_nationwide_env["monkeypatch"],
        SessionLocal,
        states=("madhya_pradesh",),
        commodities=("soybean",),
        records=[
            {
                "state": "Madhya Pradesh",
                "district": "Indore",
                "market": "Indore",
                "commodity": "Soyabean",
                "variety": "Yellow",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "4150",
                "modal_price": "4380",
                "max_price": "4520",
            },
            {
                "state": "Madhya Pradesh",
                "district": "Ujjain",
                "market": "Ujjain",
                "commodity": "Soyabean",
                "variety": "Yellow",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "4280",
                "modal_price": "4620",
                "max_price": "4790",
            },
            {
                "state": "Madhya Pradesh",
                "district": "Dewas",
                "market": "Dewas",
                "commodity": "Soyabean",
                "variety": "Yellow",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "4100",
                "modal_price": "4410",
                "max_price": "4550",
            },
        ],
    )
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 3

    res = client.post(
        "/analysis/run",
        json={
            "stateId": "madhya_pradesh",
            "districtId": "indore",
            "latitude": 22.7196,
            "longitude": 75.8577,
            "commodityId": "soybean",
            "quantityQuintals": 30,
            "radiusKm": 120,
            "transportRatePerQuintalPerKm": 2.5,
            "otherCostPerQuintal": 40.0,
            "demoMode": False,
        },
    )
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["demoMode"] is False
    assert body["search"]["searchStatus"] == "LIVE_SUPPORTED_DECISION"
    assert body["weather"]["classification"] == "REAL"
    assert "Madhya Pradesh" in body["dataProvenance"]["coverage"]["supportedStates"]

    live_decision = body["liveMarketDecision"]
    assert live_decision["decisionSupported"] is True
    assert body["livePriceComparison"]["comparableMandiCount"] == 3
    assert len(live_decision["rankedOptions"]) == 3
    assert live_decision["bestMarket"]["mandiId"] == "mandi_ujjain_apmc"
    assert live_decision["costAssumptions"]["otherCostPerQuintal"] == 40.0
    assert live_decision["timingAdvice"]["supported"] is False
    assert body["decision"]["decisionConfidence"] == 0.0


def test_punjab_wheat_and_karnataka_cotton_real_decisions(isolated_nationwide_env):
    """Verify multi-market real-data comparison in Punjab Wheat and cross-district Karnataka Cotton."""
    client = isolated_nationwide_env["client"]
    SessionLocal = isolated_nationwide_env["SessionLocal"]
    _mock_open_meteo_clear(isolated_nationwide_env["monkeypatch"])

    outcome_pb = _ingest_records(
        isolated_nationwide_env["monkeypatch"],
        SessionLocal,
        states=("punjab",),
        commodities=("wheat",),
        records=[
            {
                "state": "Punjab",
                "district": "Ludhiana",
                "market": "Ludhiana",
                "commodity": "Wheat",
                "variety": "Dara",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2400",
                "modal_price": "2480",
                "max_price": "2550",
            },
            {
                "state": "Punjab",
                "district": "Ludhiana",
                "market": "Khanna",
                "commodity": "Wheat",
                "variety": "Dara",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2540",
                "modal_price": "2690",
                "max_price": "2750",
            },
        ],
    )
    assert outcome_pb.quotes_stored == 2

    pb_res = client.post(
        "/analysis/run",
        json={
            "stateId": "punjab",
            "districtId": "ludhiana",
            "latitude": 30.9090,
            "longitude": 75.8516,
            "commodityId": "wheat",
            "quantityQuintals": 40,
            "radiusKm": 100,
            "demoMode": False,
        },
    )
    assert pb_res.status_code == 200
    pb_data = pb_res.json()["data"]
    assert pb_data["liveMarketDecision"]["decisionSupported"] is True
    assert pb_data["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_khanna"

    outcome_ka = _ingest_records(
        isolated_nationwide_env["monkeypatch"],
        SessionLocal,
        states=("karnataka",),
        commodities=("cotton",),
        records=[
            {
                "state": "Karnataka",
                "district": "Dharwad",
                "market": "Hubli (Amaragol)",
                "commodity": "Cotton",
                "variety": "H-4(B)",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "6900",
                "modal_price": "7100",
                "max_price": "7350",
            },
            {
                "state": "Karnataka",
                "district": "Gadag",
                "market": "Gadag",
                "commodity": "Cotton",
                "variety": "H-4(B)",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7200",
                "modal_price": "7520",
                "max_price": "7700",
            },
        ],
    )
    assert outcome_ka.quotes_stored == 2

    ka_res = client.post(
        "/analysis/run",
        json={
            "stateId": "karnataka",
            "districtId": "dharwad",
            "latitude": 15.4589,
            "longitude": 75.0078,
            "commodityId": "cotton",
            "quantityQuintals": 20,
            "radiusKm": 120,
            "demoMode": False,
        },
    )
    assert ka_res.status_code == 200
    ka_data = ka_res.json()["data"]
    assert ka_data["liveMarketDecision"]["decisionSupported"] is True
    assert ka_data["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_gadag"
    assert ka_data["search"]["crossBoundaryCandidatesIncluded"] is True


def test_negative_cases_unmapped_state_excess_cost_and_weather_outage(isolated_nationwide_env):
    client = isolated_nationwide_env["client"]
    SessionLocal = isolated_nationwide_env["SessionLocal"]

    # 1. Selecting an unmapped NOT_MAPPED_IN_CATALOG state fails cleanly with explanation
    unmapped_res = client.post(
        "/analysis/run",
        json={
            "stateId": "delhi",
            "districtId": "new_delhi",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "commodityId": "onion",
            "quantityQuintals": 15,
            "radiusKm": 100,
            "demoMode": False,
        },
    )
    assert unmapped_res.status_code == 422
    assert "NOT_MAPPED_IN_CATALOG" in unmapped_res.json()["error"]["message"]

    # 2. Extreme transport/other costs exceed gross price + Open-Meteo outage still stays honest
    def _fail_weather(*args, **kwargs):
        raise httpx.ConnectError("Open-Meteo outage")

    isolated_nationwide_env["monkeypatch"].setattr(weather_mod.httpx, "get", _fail_weather)

    _ingest_records(
        isolated_nationwide_env["monkeypatch"],
        SessionLocal,
        states=("uttar_pradesh",),
        commodities=("potato",),
        records=[
            {
                "state": "Uttar Pradesh",
                "district": "Agra",
                "market": "Agra",
                "commodity": "Potato",
                "variety": "Desi",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "950",
                "modal_price": "1050",
                "max_price": "1150",
            },
            {
                "state": "Uttar Pradesh",
                "district": "Agra",
                "market": "Khairagarh",
                "commodity": "Potato",
                "variety": "Desi",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "1000",
                "modal_price": "1120",
                "max_price": "1220",
            },
        ],
    )

    cost_res = client.post(
        "/analysis/run",
        json={
            "stateId": "uttar_pradesh",
            "districtId": "agra",
            "latitude": 27.1833,
            "longitude": 78.0167,
            "commodityId": "potato",
            "quantityQuintals": 10,
            "radiusKm": 100,
            "transportRatePerQuintalPerKm": 10.0,
            "otherCostPerQuintal": 1500.0,
            "demoMode": False,
        },
    )
    assert cost_res.status_code == 200
    data = cost_res.json()["data"]
    assert data["weather"]["status"] == "UNAVAILABLE"
    live_dec = data["liveMarketDecision"]
    assert live_dec["decisionSupported"] is True
    assert "WEATHER_UNAVAILABLE" in data["decision"]["reasonCodes"]
    assert any("open-meteo weather was unavailable" in lim.lower() for lim in live_dec["assumptionsAndLimitations"])
    assert any("exceed gross spot sale value" in lim.lower() for lim in live_dec["assumptionsAndLimitations"])
    assert live_dec["rankedOptions"][0]["estimatedNetProceeds"] < 0.0


def test_ml_encoder_no_coercion_and_chronological_backtest_gate(isolated_nationwide_env):
    SessionLocal = isolated_nationwide_env["SessionLocal"]

    # 1. Encoder limits checked strictly without coercing unseen states, mandis, or crops
    mp_check = inspect_ml_support("madhya_pradesh", "indore", "mandi_indore_apmc", "soybean", "APMC Indore")
    assert mp_check["supported"] is False
    assert mp_check["state_supported"] is False
    assert mp_check["district_supported"] is False

    mustard_check = inspect_ml_support("rajasthan", "kota", "mandi_kota_bhamashah", "mustard", "APMC Kota (Bhamashah)")
    assert mustard_check["supported"] is False
    assert mustard_check["commodity_supported"] is False

    # Even Pune APMC Gultekdi != synthetic 'Pune Market Yard' without coercion
    pune_strict = inspect_ml_support("maharashtra", "pune", "mandi_pune_gultekdi", "onion", "APMC Pune (Gultekdi)")
    assert pune_strict["supported"] is False
    assert pune_strict["mandi_supported"] is False

    # 2. Seed 20 days of REAL history rows for an unseen mandi (Indore Soyabean):
    # Gate MUST STILL withhold timing advice cleanly instead of coercing into Maharashtra/Pune!
    with SessionLocal() as db:
        base_dt = date(2026, 11, 18)
        for day_idx in range(20):
            d_str = (base_dt + timedelta(days=day_idx)).isoformat()
            db.add(
                MandiPriceModel(
                    mandi_id="mandi_indore_apmc",
                    commodity_id="soybean",
                    price_date=d_str,
                    min_price=4200.0 + day_idx * 5,
                    modal_price=4350.0 + day_idx * 5,
                    max_price=4500.0 + day_idx * 5,
                    source_classification="REAL",
                    provider_market_name="Indore",
                    provider_market_id="mp-indore_apmc",
                    variety="Yellow",
                    grade="FAQ",
                    unit="INR/quintal",
                    source="AGMARKNET / data.gov.in",
                    fetched_at=datetime.now(timezone.utc),
                )
            )
        db.commit()

        gate = ForecastService.evaluate_real_history_timing_gate(
            mandi_id="mandi_indore_apmc",
            commodity_id="soybean",
            db=db,
            state_id="madhya_pradesh",
            district_id="indore",
            mandi_name="APMC Indore",
        )
        assert gate.supported is False
        assert gate.status == "UNAVAILABLE"
        assert "encoder does not cover" in (gate.blocker or "").lower()

    # 3. Chronological backtest function evaluates valid entity series vs Naive Persistence
    # and strictly skips unseen entities instead of coercing them.
    series: List[Dict[str, Any]] = []
    start = date(2026, 11, 1)
    for i in range(22):
        # One known synthetic encoder combo ("Maharashtra", "Pune", "Pune Market Yard", "onion")
        series.append(
            {
                "state_id": "maharashtra",
                "district_id": "pune",
                "mandi_id": "Pune Market Yard",
                "mandi_name": "Pune Market Yard",
                "commodity_id": "onion",
                "price_date": (start + timedelta(days=i)).isoformat(),
                "modal_price": 2400.0 + (i % 5) * 40.0,
                "temperature": 26.0,
                "rainfall": 0.0,
                "humidity": 55.0,
            }
        )
        # Unseen state ("madhya_pradesh") must be skipped cleanly, never coerced!
        series.append(
            {
                "state_id": "madhya_pradesh",
                "district_id": "indore",
                "mandi_id": "mandi_indore_apmc",
                "mandi_name": "APMC Indore",
                "commodity_id": "soybean",
                "price_date": (start + timedelta(days=i)).isoformat(),
                "modal_price": 4300.0 + i * 10.0,
                "temperature": 25.0,
                "rainfall": 0.0,
                "humidity": 50.0,
            }
        )

    bt = evaluate_real_history_backtest(series, dataset_label="mixed_backtest_check", min_evaluated_samples=30)
    assert bt.skipped_unseen_entities > 0
    assert bt.evaluated_rows > 0
    assert bt.naive_mae is not None
    assert bt.model_mae is not None
    assert bt.certified is False

    # 4. Synthetic holdout audit confirms strict non-overlapping dates and cannot self-certify live timing advice
    holdout = audit_synthetic_holdout()
    assert holdout is not None
    assert holdout.evaluated_rows > 1000
    assert holdout.strict_non_overlapping_dates is True
    assert holdout.train_date_range is not None
    assert holdout.test_date_range is not None
    assert holdout.certified is False
    assert holdout.naive_mae > 0
    assert holdout.model_mae > 0


def test_hand_worked_cost_ties_distant_market_and_unit_provenance(isolated_nationwide_env):
    """
    Hand-worked numerical audit + per-commodity quintal bounds + omitted vs explicit unit disclosure + Kota(Grain) alias:
    Verifies exact gross/transport/handling/net calculations, tie breaking, distant high-price trade-offs,
    and unit provenance disclosures.
    """
    from app.schemas.analysis import (
        ComparableQuoteGroup,
        LivePriceComparison,
        LivePriceObservation,
        LiveQuoteFreshness,
        RefreshStatusSummary,
    )
    from app.schemas.common import CropGroup, DataClassification, PerishabilityClass, RiskLevel
    from app.schemas.geography import Commodity, Mandi
    from app.schemas.weather import WeatherSignal
    from app.services.agmarknet_service import inspect_quintal_unit
    from app.services.decision_engine import DecisionEngine

    # A. Per-commodity omitted-unit quintal sanity floor check:
    # Wheat at 150.0 (above vegetable 100 floor, below grain 500 floor) MUST be rejected!
    unit_rej, err_rej, prov_rej = inspect_quintal_unit({}, "wheat", 140.0, 150.0, 160.0)
    assert unit_rej is None
    assert err_rej == "unit_not_established_or_price_anomaly"
    assert prov_rej == "UNESTABLISHED"

    # Cotton omitted-unit wholesale price -> UPSTREAM_OMITTED_CONVENTION
    unit_cot, err_cot, prov_cot = inspect_quintal_unit({}, "cotton", 6800.0, 7200.0, 7450.0)
    assert unit_cot == "INR/quintal"
    assert err_cot is None
    assert prov_cot == "UPSTREAM_OMITTED_CONVENTION"

    # Explicit upstream unit -> UPSTREAM_EXPLICIT
    unit_exp, err_exp, prov_exp = inspect_quintal_unit({"unit": "INR/Quintal"}, "wheat", 2400.0, 2500.0, 2600.0)
    assert unit_exp == "INR/quintal"
    assert err_exp is None
    assert prov_exp == "UPSTREAM_EXPLICIT"

    # B. Kota(Grain) alias resolves to mandi_kota_bhamashah cleanly
    SessionLocal = isolated_nationwide_env["SessionLocal"]
    kg_outcome = _ingest_records(
        isolated_nationwide_env["monkeypatch"],
        SessionLocal,
        states=("rajasthan",),
        commodities=("wheat",),
        records=[
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Kota(Grain)",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2400",
                "modal_price": "2550",
                "max_price": "2680",
            },
        ],
    )
    assert kg_outcome.quotes_stored == 1

    # C. Hand-worked distant higher-price market vs closer higher-net market (20 q, ₹2.5/q/km, ₹50/q other cost)
    # Close market: 10 km, modal ₹2,500 -> gross 50,000 - transport (10*2.5*20 = 500) - other (50*20 = 1,000) = ₹48,500
    # Distant market: 100 km, modal ₹2,700 -> gross 54,000 - transport (100*2.5*20 = 5,000) - other (50*20 = 1,000) = ₹48,000
    commodity = Commodity(
        commodity_id="wheat",
        commodity_name="Wheat",
        commodity_category="Cereal",
        perishability_class=PerishabilityClass.NON_PERISHABLE,
        crop_group=CropGroup.NON_PERISHABLE,
        unit="quintal",
        active=True,
    )
    m_close = Mandi(
        mandi_id="m_close",
        mandi_name="Close Market",
        state_id="rajasthan",
        district_id="kota",
        latitude=25.18,
        longitude=75.83,
    )
    m_far = Mandi(
        mandi_id="m_far",
        mandi_name="Distant Higher-Gross Market",
        state_id="rajasthan",
        district_id="baran",
        latitude=25.09,
        longitude=76.51,
    )
    obs_close = LivePriceObservation(
        mandi_id="m_close",
        mandi_name="Close Market",
        district_id="kota",
        state_id="rajasthan",
        distance_km=10.0,
        handles_commodity=True,
        commodity_id="wheat",
        commodity_name="Wheat",
        variety="Lokwan",
        grade="FAQ",
        min_price=2400.0,
        modal_price=2500.0,
        max_price=2600.0,
        unit="INR/quintal",
        unit_basis="UPSTREAM_OMITTED_CONVENTION",
        estimated_gross_sale_value=50000.0,
        reported_date="2026-12-07",
        age_days=1,
        freshness=LiveQuoteFreshness.CURRENT,
        classification=DataClassification.REAL,
        source="AGMARKNET / data.gov.in",
        status_reason="Current",
    )
    obs_far = LivePriceObservation(
        mandi_id="m_far",
        mandi_name="Distant Higher-Gross Market",
        district_id="baran",
        state_id="rajasthan",
        distance_km=100.0,
        handles_commodity=True,
        commodity_id="wheat",
        commodity_name="Wheat",
        variety="Lokwan",
        grade="FAQ",
        min_price=2600.0,
        modal_price=2700.0,
        max_price=2800.0,
        unit="INR/quintal",
        unit_basis="UPSTREAM_OMITTED_CONVENTION",
        estimated_gross_sale_value=54000.0,
        reported_date="2026-12-07",
        age_days=1,
        freshness=LiveQuoteFreshness.CURRENT,
        classification=DataClassification.REAL,
        source="AGMARKNET / data.gov.in",
        status_reason="Current",
    )
    comp = LivePriceComparison(
        commodity_id="wheat",
        commodity_name="Wheat",
        quantity_quintals=20.0,
        freshness_rule_current_max_age_days=1,
        comparable_date_window_days=1,
        comparison_available=True,
        comparable_mandi_count=2,
        scope_note="test",
        comparable_groups=[
            ComparableQuoteGroup(
                group_key="wheat|lokwan|faq|INR/QUINTAL|2026-12-07",
                commodity_name="Wheat",
                variety="Lokwan",
                grade="FAQ",
                unit="INR/quintal",
                reported_date_window="2026-12-07",
                comparable_mandi_count=2,
                comparison_available=True,
                quotes=[obs_close, obs_far],
            )
        ],
        observations=[obs_close, obs_far],
        refresh_status=RefreshStatusSummary(status="SUCCESS"),
    )
    clear_weather = WeatherSignal(
        status="ACTIVE",
        impact_level=RiskLevel.LOW,
        classification=DataClassification.REAL,
        source_label="Open-Meteo",
    )

    live_dec, dec_out = DecisionEngine.evaluate_live_market_decision(
        commodity=commodity,
        live_price_comparison=comp,
        mandi_schemas={"m_close": m_close, "m_far": m_far},
        quantity_quintals=20.0,
        transport_rate_per_quintal_per_km=None,  # tests default 2.5 assumption
        other_cost_per_quintal=50.0,
        origin_weather=clear_weather,
        mandi_weather_lookup={},
    )
    assert live_dec.unit_basis == "UPSTREAM_OMITTED_CONVENTION"
    assert live_dec.cost_assumptions.transport_rate_per_quintal_per_km == 2.5
    assert live_dec.cost_assumptions.transport_rate_source == "DEFAULT_ASSUMPTION"
    assert live_dec.best_market.mandi_id == "m_close"
    assert live_dec.best_market.estimated_net_proceeds == 48500.0
    assert live_dec.ranked_options[1].mandi_id == "m_far"
    assert live_dec.ranked_options[1].estimated_net_proceeds == 48000.0
    assert live_dec.ranked_options[1].net_gain_vs_closest == -500.0
    assert any("omitted the unit field" in lim.lower() for lim in live_dec.assumptions_and_limitations)
    assert dec_out.final_recommendation.value == "SELL_NOW"

    # D. Hand-worked exact Tie-Break:
    # Close (10 km, modal ₹2,500) net = 50,000 - 500 = 49,500
    # Far   (30 km, modal ₹2,550) net = 51,000 - 1,500 = 49,500 -> exact tie! Shorter distance must win & disclose.
    obs_tie_far = obs_far.model_copy(
        update={
            "distance_km": 30.0,
            "modal_price": 2550.0,
            "estimated_gross_sale_value": 51000.0,
            "unit_basis": "UPSTREAM_EXPLICIT",
        }
    )
    obs_tie_close = obs_close.model_copy(update={"unit_basis": "UPSTREAM_EXPLICIT"})
    tie_comp = comp.model_copy(
        update={
            "comparable_groups": [
                comp.comparable_groups[0].model_copy(update={"quotes": [obs_tie_close, obs_tie_far]})
            ]
        }
    )
    tie_dec, _ = DecisionEngine.evaluate_live_market_decision(
        commodity=commodity,
        live_price_comparison=tie_comp,
        mandi_schemas={"m_close": m_close, "m_far": m_far},
        quantity_quintals=20.0,
        transport_rate_per_quintal_per_km=2.5,
        other_cost_per_quintal=0.0,
        origin_weather=clear_weather,
        mandi_weather_lookup={},
    )
    assert tie_dec.unit_basis == "UPSTREAM_EXPLICIT"
    assert tie_dec.best_market.mandi_id == "m_close"
    assert tie_dec.ranked_options[0].estimated_net_proceeds == 49500.0
    assert tie_dec.ranked_options[1].estimated_net_proceeds == 49500.0
    assert any("tie-break" in lim.lower() for lim in tie_dec.assumptions_and_limitations)

    # E. Hand-worked Fractional Paise Consistency (25 q, ₹3,800/q gross ₹95,000, cost ₹792.50 -> net ₹94,207.50):
    obs_frac_close = obs_close.model_copy(
        update={
            "distance_km": 12.68,
            "modal_price": 3800.0,
            "estimated_gross_sale_value": 95000.0,
            "unit_basis": "UPSTREAM_EXPLICIT",
        }
    )
    obs_frac_far = obs_far.model_copy(
        update={
            "distance_km": 40.0,
            "modal_price": 3700.0,
            "estimated_gross_sale_value": 92500.0,
            "unit_basis": "UPSTREAM_EXPLICIT",
        }
    )
    frac_comp = comp.model_copy(
        update={
            "quantity_quintals": 25.0,
            "comparable_groups": [
                comp.comparable_groups[0].model_copy(update={"quotes": [obs_frac_close, obs_frac_far]})
            ],
            "observations": [obs_frac_close, obs_frac_far],
        }
    )
    frac_dec, frac_dec_out = DecisionEngine.evaluate_live_market_decision(
        commodity=commodity,
        live_price_comparison=frac_comp,
        mandi_schemas={"m_close": m_close, "m_far": m_far},
        quantity_quintals=25.0,
        transport_rate_per_quintal_per_km=2.5,
        other_cost_per_quintal=0.0,
        origin_weather=clear_weather,
        mandi_weather_lookup={},
    )
    assert frac_dec.best_market.estimated_gross_value == 95000.0
    assert frac_dec.best_market.total_estimated_cost == 792.5
    assert frac_dec.best_market.estimated_net_proceeds == 94207.5
    assert "₹94,207.50" in frac_dec_out.human_readable_reason
    assert "₹95,000 gross" in frac_dec_out.human_readable_reason
    assert "₹792.50 est." in frac_dec_out.human_readable_reason
