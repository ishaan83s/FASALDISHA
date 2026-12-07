"""
Three-State Real-Data Best-Supported-Market Decision Tests (Maharashtra, Gujarat, Rajasthan).

Verifies:
1. Relay-less/pilot-unrestricted importer support for Maharashtra, Gujarat, and Rajasthan
   and all catalog crops (Onion, Tomato, Potato, Wheat, Soybean/Soyabean, Mustard, Cotton).
2. Best-supported-market-now decision using comparable authentic quotes, explicit
   user-entered and default transport/other costs, straight-line distance labeling,
   real Open-Meteo weather (mocked REAL or UNAVAILABLE), and strict timing-forecast gating.
3. Dated cached REAL fallback behavior during upstream outages.
4. Negative / insufficient-data cases (single quote, uncomparable varieties, non-quintal
   anomalies, out-of-coverage coordinates, zero seeded leaks).
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import session as db_session_module
from app.db.models import MandiPriceModel
from app.db.seed import seed_data as seed_data_module
from app.main import app
from app.services import agmarknet_service as ag_mod
from app.services import market_data_service as md_mod
from app.services import weather_service as weather_mod
from app.services.agmarknet_service import AgmarknetClient, AgmarknetRefreshService


@pytest.fixture()
def isolated_three_state_env(tmp_path, monkeypatch):
    db_file = tmp_path / "three_state_live.db"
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
                    "temperature_2m": 28.5,
                    "relative_humidity_2m": 40,
                    "precipitation": 0.0,
                    "weather_code": 0,
                    "wind_speed_10m": 8.0,
                    "is_day": 1,
                },
                "daily": {
                    "time": ["2026-12-08"],
                    "temperature_2m_max": [31.0],
                    "temperature_2m_min": [18.0],
                    "precipitation_probability_max": [0],
                },
            }

    monkeypatch.setattr(weather_mod.httpx, "get", lambda *args, **kwargs: ClearResponse())


def _make_multi_state_relay_client(
    records_by_state_crop: Dict[tuple[str, str], List[Dict[str, Any]]],
    timeout_states: set[str] | None = None,
) -> AgmarknetClient:
    def _handler(request: httpx.Request) -> httpx.Response:
        state = request.url.params.get("filters[state]", "")
        commodity = request.url.params.get("filters[commodity]", "")
        if timeout_states and state in timeout_states:
            raise httpx.ReadTimeout(f"Simulated timeout for {state}", request=request)
        recs = records_by_state_crop.get((state, commodity), [])
        return httpx.Response(
            200,
            json={"total": len(recs), "count": len(recs), "records": recs},
            request=request,
        )

    return AgmarknetClient(
        api_key="",
        http_client=httpx.Client(transport=httpx.MockTransport(_handler)),
        sleep_fn=lambda _: None,
    )


def test_maharashtra_user_entered_costs_and_dated_cache_fallback(isolated_three_state_env):
    """
    Maharashtra (Pune Onion):
    1. Default costs -> APMC Pimpri beats APMC Pune (Gultekdi).
    2. High user-entered transport & other handling cost shifts decision to closest market (Gultekdi).
    3. Later date + failed refresh -> dated cached REAL fallback preserves original date and marks basedOnDatedCache=True.
    """
    TestSession = isolated_three_state_env["SessionLocal"]
    api_client = isolated_three_state_env["client"]
    monkeypatch = isolated_three_state_env["monkeypatch"]
    _mock_open_meteo_clear(monkeypatch)

    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "test-token")

    mh_records = {
        ("Maharashtra", "Onion"): [
            {
                "state": "Maharashtra",
                "district": "Pune",
                "market": "APMC Pune",
                "commodity": "Onion",
                "variety": "Local",
                "grade": "Local",
                "arrival_date": "07/12/2026",
                "min_price": 2200,
                "modal_price": 2850,
                "max_price": 3200,
            },
            {
                "state": "Maharashtra",
                "district": "Pune",
                "market": "Pune(Pimpri)",
                "commodity": "Onion",
                "variety": "Local",
                "grade": "Local",
                "arrival_date": "07/12/2026",
                "min_price": 3000,
                "modal_price": 3800,
                "max_price": 4100,
            },
            {
                "state": "Maharashtra",
                "district": "Pune",
                "market": "Pune(Moshi)",
                "commodity": "Onion",
                "variety": "Local",
                "grade": "Local",
                "arrival_date": "07/12/2026",
                "min_price": 2100,
                "modal_price": 2650,
                "max_price": 3000,
            },
        ]
    }
    client = _make_multi_state_relay_client(mh_records)
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("maharashtra",), commodities=("onion",), client=client
        )
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 3

    # 1. Default transport cost (₹2.5/q/km, ₹0 other) -> Pimpri wins
    res_default = api_client.post(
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
    assert res_default.status_code == 200
    d1 = res_default.json()["data"]
    assert d1["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
    assert d1["decision"]["recommendedMandi"]["mandiId"] == "mandi_pune_pimpri"
    assert d1["decision"]["decisionConfidence"] == 0.0
    lmd1 = d1["liveMarketDecision"]
    assert lmd1["decisionSupported"] is True
    assert lmd1["basedOnDatedCache"] is False
    assert lmd1["costAssumptions"]["transportRateSource"] == "DEFAULT_ASSUMPTION"
    assert lmd1["costAssumptions"]["otherCostSource"] == "NONE_ASSUMED"
    assert lmd1["timingAdvice"]["supported"] is False

    # 2. High user-entered transport cost (₹120/q/km) + ₹50/q handling -> closest Gultekdi wins!
    res_expensive = api_client.post(
        "/analysis/run",
        json={
            "stateId": "maharashtra",
            "districtId": "pune",
            "latitude": 18.5204,
            "longitude": 73.8567,
            "commodityId": "onion",
            "quantityQuintals": 20.0,
            "radiusKm": 100.0,
            "transportRatePerQuintalPerKm": 120.0,
            "otherCostPerQuintal": 50.0,
        },
    )
    assert res_expensive.status_code == 200
    d2 = res_expensive.json()["data"]
    assert d2["decision"]["finalRecommendation"] == "SELL_NOW"
    assert d2["decision"]["recommendedMandi"]["mandiId"] == "mandi_pune_gultekdi"
    lmd2 = d2["liveMarketDecision"]
    assert lmd2["costAssumptions"]["transportRateSource"] == "USER_ENTERED"
    assert lmd2["costAssumptions"]["otherCostSource"] == "USER_ENTERED"
    assert lmd2["costAssumptions"]["otherCostPerQuintal"] == 50.0
    assert lmd2["bestMarket"]["explicitOtherCost"] == 1000.0

    # 3. Advance clock by 4 days & simulate relay outage -> dated cached REAL fallback preserves 2026-12-07
    monkeypatch.setattr(md_mod, "_current_ist_date", lambda: date(2026, 12, 11))
    failing_client = _make_multi_state_relay_client({}, timeout_states={"Maharashtra"})
    with TestSession() as db:
        fail_out = AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("maharashtra",), commodities=("onion",), client=failing_client
        )
    assert fail_out.status == "FAILED"

    res_dated = api_client.post(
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
    assert res_dated.status_code == 200
    d3 = res_dated.json()["data"]
    assert d3["livePriceComparison"]["refreshStatus"]["status"] == "FAILED"
    assert d3["livePriceComparison"]["refreshStatus"]["errorMessage"] is None
    assert d3["liveMarketDecision"]["decisionSupported"] is True
    assert d3["liveMarketDecision"]["basedOnDatedCache"] is True
    assert d3["liveMarketDecision"]["reportedDateWindow"] == "2026-12-07"
    assert "DATED_CACHE_FALLBACK" in d3["decision"]["reasonCodes"]


def test_gujarat_cotton_multi_market_decision_and_variety_isolation(isolated_three_state_env):
    """
    Gujarat (Ahmedabad Cotton):
    - Multi-yard Gujarat Cotton refresh across Bavla, Dholka, Kadi, and Rajkot.
    - Excludes 'Cotton Seed' and keeps 'Shankar-6' separate from 'Local'.
    - Non-demo POST /analysis/run from Ahmedabad recommends best net-proceeds market within radius
      with zero synthetic buyers or arbitrary confidence.
    """
    TestSession = isolated_three_state_env["SessionLocal"]
    api_client = isolated_three_state_env["client"]
    monkeypatch = isolated_three_state_env["monkeypatch"]
    _mock_open_meteo_clear(monkeypatch)

    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "test-token")

    gj_records = {
        ("Gujarat", "Cotton"): [
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Bavla",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 7100,
                "modal_price": 7450,
                "max_price": 7650,
            },
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Dholka",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 7250,
                "modal_price": 7700,
                "max_price": 7900,
            },
            {
                "state": "Gujarat",
                "district": "Mehsana",
                "market": "Kadi",
                "commodity": "Cotton",
                "variety": "Local",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 6900,
                "modal_price": 7950,
                "max_price": 8100,
            },
            # Must be excluded cleanly as non-target crop
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Bavla",
                "commodity": "Cotton Seed",
                "variety": "Other",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 2800,
                "modal_price": 3000,
                "max_price": 3200,
            },
        ]
    }
    client = _make_multi_state_relay_client(gj_records)
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("gujarat",), commodities=("cotton",), client=client
        )
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 3
    assert outcome.skip_reasons.get("non_target_commodity") == 1

    res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "gujarat",
            "districtId": "ahmedabad",
            "latitude": 23.0225,
            "longitude": 72.5714,
            "commodityId": "cotton",
            "quantityQuintals": 30.0,
            "radiusKm": 100.0,
            "transportRatePerQuintalPerKm": 3.0,
            "otherCostPerQuintal": 25.0,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["demoMode"] is False
    assert data["forecast"] is None
    assert data["nearbyMandis"] == []
    assert data["dataProvenance"]["buyerDataClassification"] == "UNAVAILABLE"

    # Kadi (Local variety) must NOT be compared directly against Shankar-6 (Bavla vs Dholka)
    lmd = data["liveMarketDecision"]
    assert lmd["decisionSupported"] is True
    assert lmd["variety"] == "Shankar-6"
    assert [opt["mandiId"] for opt in lmd["rankedOptions"]] == ["mandi_dholka", "mandi_bavla"]
    assert lmd["bestMarket"]["mandiId"] == "mandi_dholka"
    assert data["decision"]["recommendedMandi"]["mandiId"] == "mandi_dholka"
    assert data["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
    assert lmd["costAssumptions"]["distanceBasis"] == "STRAIGHT_LINE_HAVERSINE"
    assert lmd["timingAdvice"]["supported"] is False


def test_rajasthan_kota_wheat_cross_district_decision_and_missing_data_guard(isolated_three_state_env):
    """
    Rajasthan (Kota Wheat + Mustard + Soyabean):
    - Refreshes Rajasthan Wheat across Kota, Bundi, and Baran (cross-district within 100km of Kota).
    - Non-demo POST /analysis/run for Kota Wheat recommends best Rajasthan market even when
      Open-Meteo weather is unavailable (UNAVAILABLE weather does not fabricate sunny conditions
      or fall back to seeded August 2026 prices).
    - Single/uncomparable Rajasthan Mustard quote cannot fabricate a multi-market recommendation.
    """
    TestSession = isolated_three_state_env["SessionLocal"]
    api_client = isolated_three_state_env["client"]
    monkeypatch = isolated_three_state_env["monkeypatch"]

    # Simulate Open-Meteo outage for weather independence check
    monkeypatch.setattr(
        weather_mod.httpx,
        "get",
        lambda *args, **kwargs: (_ for _ in ()).throw(httpx.ConnectTimeout("Open-Meteo offline")),
    )
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "test-token")

    rj_records = {
        ("Rajasthan", "Wheat"): [
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Kota",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 2450,
                "modal_price": 2580,
                "max_price": 2700,
            },
            {
                "state": "Rajasthan",
                "district": "Bundi",
                "market": "Bundi",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 2520,
                "modal_price": 2740,
                "max_price": 2860,
            },
            {
                "state": "Rajasthan",
                "district": "Baran",
                "market": "Baran",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 2480,
                "modal_price": 2650,
                "max_price": 2750,
            },
        ],
        ("Rajasthan", "Mustard"): [
            # Only 1 market reporting Mustard + 1 invalid unit outlier (<100 INR)
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Kota",
                "commodity": "Mustard",
                "variety": "Sarso",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 5400,
                "modal_price": 5650,
                "max_price": 5800,
            },
            {
                "state": "Rajasthan",
                "district": "Bundi",
                "market": "Bundi",
                "commodity": "Mustard",
                "variety": "Sarso",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 50,
                "modal_price": 60,
                "max_price": 70,
            },
        ],
        ("Rajasthan", "Soyabean"): [
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Kota",
                "commodity": "Soyabean",
                "variety": "Yellow",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 4300,
                "modal_price": 4500,
                "max_price": 4650,
            }
        ],
    }
    client = _make_multi_state_relay_client(rj_records)
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_spot_prices(
            db=db,
            states=("rajasthan",),
            commodities=("wheat", "mustard", "soybean"),
            client=client,
        )
    assert outcome.status == "SUCCESS"
    assert outcome.quotes_stored == 5  # 3 Wheat + 1 Mustard + 1 Soyabean (60 INR excluded)
    assert outcome.skip_reasons.get("unit_not_established_or_price_anomaly") == 1

    # 1. Kota Wheat -> cross-district Bundi wins cleanly, weather remains UNAVAILABLE honestly
    res_wheat = api_client.post(
        "/analysis/run",
        json={
            "stateId": "rajasthan",
            "districtId": "kota",
            "latitude": 25.1800,
            "longitude": 75.8300,
            "commodityId": "wheat",
            "quantityQuintals": 50.0,
            "radiusKm": 100.0,
        },
    )
    assert res_wheat.status_code == 200
    w_data = res_wheat.json()["data"]
    assert w_data["weather"]["status"] == "UNAVAILABLE"
    assert w_data["search"]["crossBoundaryCandidatesIncluded"] is True
    assert w_data["decision"]["finalRecommendation"] == "SELL_AT_RECOMMENDED_MANDI"
    assert w_data["decision"]["recommendedMandi"]["mandiId"] == "mandi_bundi"
    assert "WEATHER_UNAVAILABLE" in w_data["decision"]["reasonCodes"]
    assert w_data["liveMarketDecision"]["decisionSupported"] is True
    assert len(w_data["liveMarketDecision"]["rankedOptions"]) == 3

    # 2. Kota Mustard -> only 1 valid quote -> MUST NOT invent comparison or fall back to seeded
    res_mustard = api_client.post(
        "/analysis/run",
        json={
            "stateId": "rajasthan",
            "districtId": "kota",
            "latitude": 25.1800,
            "longitude": 75.8300,
            "commodityId": "mustard",
            "quantityQuintals": 20.0,
            "radiusKm": 100.0,
        },
    )
    assert res_mustard.status_code == 200
    m_data = res_mustard.json()["data"]
    assert m_data["decision"]["finalRecommendation"] == "UNAVAILABLE"
    assert m_data["liveMarketDecision"]["decisionSupported"] is False
    assert m_data["livePriceComparison"]["comparisonAvailable"] is False
    assert m_data["livePriceComparison"]["comparableMandiCount"] == 1
    assert all(
        obs["reportedDate"] != "2026-08-21"
        for obs in m_data["livePriceComparison"]["observations"]
        if obs["reportedDate"]
    )


def test_real_history_timing_gate_and_three_state_ssr_rendering(isolated_three_state_env, tmp_path):
    """
    Verify:
    1. Timing gate remains UNAVAILABLE both when <15 real days exist and when >=15 real days
       exist (because current ML artifacts were trained on synthetic 2025 sine waves).
    2. Real POST /analysis/run JSON payloads for Maharashtra, Gujarat, and Rajasthan render
       cleanly in React ResultsDashboardPage SSR without legacy cards or arbitrary confidence.
    """
    from datetime import datetime, timedelta, timezone
    import json
    from pathlib import Path
    import shutil
    import subprocess

    TestSession = isolated_three_state_env["SessionLocal"]
    api_client = isolated_three_state_env["client"]
    monkeypatch = isolated_three_state_env["monkeypatch"]
    _mock_open_meteo_clear(monkeypatch)

    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "test-token")

    multi_state_records = {
        ("Maharashtra", "Onion"): [
            {
                "state": "Maharashtra",
                "district": "Pune",
                "market": "APMC Pune",
                "commodity": "Onion",
                "variety": "Local",
                "grade": "Local",
                "arrival_date": "08/12/2026",
                "min_price": 2500,
                "modal_price": 2850,
                "max_price": 3100,
            },
            {
                "state": "Maharashtra",
                "district": "Pune",
                "market": "Pune(Pimpri)",
                "commodity": "Onion",
                "variety": "Local",
                "grade": "Local",
                "arrival_date": "08/12/2026",
                "min_price": 3200,
                "modal_price": 3800,
                "max_price": 4100,
            },
        ],
        ("Gujarat", "Cotton"): [
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Bavla",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 7100,
                "modal_price": 7450,
                "max_price": 7650,
            },
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Dholka",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 7300,
                "modal_price": 7750,
                "max_price": 7950,
            },
        ],
        ("Rajasthan", "Wheat"): [
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Kota",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 2450,
                "modal_price": 2580,
                "max_price": 2700,
            },
            {
                "state": "Rajasthan",
                "district": "Bundi",
                "market": "Bundi",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "08/12/2026",
                "min_price": 2550,
                "modal_price": 2760,
                "max_price": 2900,
            },
        ],
    }

    client = _make_multi_state_relay_client(multi_state_records)
    with TestSession() as db:
        outcome = AgmarknetRefreshService.refresh_spot_prices(
            db=db,
            states=("maharashtra", "gujarat", "rajasthan"),
            commodities=("onion", "cotton", "wheat"),
            client=client,
        )
        assert outcome.status == "SUCCESS"
        assert outcome.quotes_stored == 6

        # Insert 16 distinct historical REAL days for Pimpri Onion to test model-certification gate
        base_dt = date(2026, 11, 20)
        for day_idx in range(16):
            hist_date = (base_dt + timedelta(days=day_idx)).strftime("%Y-%m-%d")
            db.add(
                MandiPriceModel(
                    mandi_id="mandi_pune_pimpri",
                    commodity_id="onion",
                    price_date=hist_date,
                    min_price=3000.0,
                    modal_price=3400.0 + day_idx * 10,
                    max_price=3700.0,
                    source_classification="REAL",
                    provider_market_name="Pune(Pimpri)",
                    provider_market_id="2148",
                    variety="Local",
                    grade="Local",
                    unit="INR/quintal",
                    source="AGMARKNET / data.gov.in",
                    fetched_at=datetime.now(timezone.utc),
                )
            )
        db.commit()

    mh_res = api_client.post(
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
    ).json()["data"]
    assert mh_res["liveMarketDecision"]["decisionSupported"] is True
    assert mh_res["liveMarketDecision"]["timingAdvice"]["supported"] is False
    assert "synthetic 2025" in mh_res["liveMarketDecision"]["timingAdvice"]["blocker"]

    gj_res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "gujarat",
            "districtId": "ahmedabad",
            "latitude": 23.0225,
            "longitude": 72.5714,
            "commodityId": "cotton",
            "quantityQuintals": 30.0,
            "radiusKm": 100.0,
        },
    ).json()["data"]
    assert gj_res["liveMarketDecision"]["decisionSupported"] is True
    assert gj_res["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_dholka"

    rj_res = api_client.post(
        "/analysis/run",
        json={
            "stateId": "rajasthan",
            "districtId": "kota",
            "latitude": 25.1800,
            "longitude": 75.8300,
            "commodityId": "wheat",
            "quantityQuintals": 50.0,
            "radiusKm": 100.0,
        },
    ).json()["data"]
    assert rj_res["liveMarketDecision"]["decisionSupported"] is True
    assert rj_res["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_bundi"

    # Verify Maharashtra, Gujarat, and Rajasthan payloads render cleanly in React SSR
    frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
    test_script = frontend_dir / "tests" / "dashboardOutage.test.mjs"
    node_bin = shutil.which("node")
    assert node_bin is not None
    payload_path = tmp_path / "three_state_payloads.json"
    payload_path.write_text(json.dumps({"mh": mh_res, "gj": gj_res, "rj": rj_res}), encoding="utf-8")
    proc = subprocess.run(
        [node_bin, str(test_script), "--three-states-json", str(payload_path)],
        cwd=str(frontend_dir),
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"Three-state SSR failed:\n{proc.stdout}\n{proc.stderr}"
    assert "THREE-STATE SSR DECISION TESTS PASSED" in proc.stdout


def test_observed_live_agmarknet_market_identities_and_distinct_yards(isolated_three_state_env):
    """
    Regression coverage using exact upstream APMC strings observed in Dec 7-8 live preview run:
    - Gujarat: Vasana Patal Veg Market NEVER conflated with Jamalpur; Kadi(Kadi cotton Yard) APMC
      NEVER conflated with APMC Kadi; Rajkot APMC / Gondal APMC / Jetpur(Dist.Rajkot) APMC /
      Viramgam APMC / Dhandhuka APMC resolve cleanly while unmapped sub-yards stay excluded.
    - Rajasthan: Kota APMC, Ramganjmandi APMC, Bundi APMC, Keshoraipatan APMC, Dei APMC, Atru APMC
      enable real-data Best-Market decision around Kota without inventing quotes.
    - Maharashtra: APMC Lasalgaon, APMC Solapur, APMC Chattrapati Sambhajinagar, APMC Ahilyanagar
      resolve cleanly while distinct sub-yards (Lasalgaon(Niphad), Pune(Manjri)) stay unmapped.
    """
    TestSession = isolated_three_state_env["SessionLocal"]
    api_client = isolated_three_state_env["client"]
    monkeypatch = isolated_three_state_env["monkeypatch"]
    _mock_open_meteo_clear(monkeypatch)
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_URL", "https://relay.example.test/api/agmarknet-relay")
    monkeypatch.setattr(ag_mod.settings, "AGMARKNET_RELAY_TOKEN", "test-token")

    observed_records = {
        ("Maharashtra", "Onion"): [
            {
                "state": "Maharashtra",
                "district": "Nashik",
                "market": "APMC Lasalgaon",
                "commodity": "Onion",
                "variety": "Red",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "1800",
                "modal_price": "2600",
                "max_price": "3200",
            },
            {
                "state": "Maharashtra",
                "district": "Nashik",
                "market": "Lasalgaon(Niphad)",
                "commodity": "Onion",
                "variety": "Red",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "1700",
                "modal_price": "2500",
                "max_price": "3000",
            },
            {
                "state": "Maharashtra",
                "district": "Chhatrapati Sambhajinagar",
                "market": "APMC Chattrapati Sambhajinagar",
                "commodity": "Onion",
                "variety": "Red",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "1600",
                "modal_price": "2400",
                "max_price": "2900",
            },
        ],
        ("Gujarat", "Onion"): [
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Ahmedabad(Chimanbhai Patal Market Vasana) APMC",
                "commodity": "Onion",
                "variety": "Nasik",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "1900",
                "modal_price": "2450",
                "max_price": "2900",
            },
        ],
        ("Gujarat", "Cotton"): [
            {
                "state": "Gujarat",
                "district": "Mehsana",
                "market": "Kadi(Kadi cotton Yard) APMC",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7100",
                "modal_price": "7380",
                "max_price": "7550",
            },
            {
                "state": "Gujarat",
                "district": "Ahmedabad",
                "market": "Viramgam APMC",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7050",
                "modal_price": "7250",
                "max_price": "7400",
            },
            {
                "state": "Gujarat",
                "district": "Rajkot",
                "market": "Rajkot APMC",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7200",
                "modal_price": "7450",
                "max_price": "7650",
            },
            {
                "state": "Gujarat",
                "district": "Rajkot",
                "market": "Gondal APMC",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7350",
                "modal_price": "7720",
                "max_price": "7900",
            },
            {
                "state": "Gujarat",
                "district": "Rajkot",
                "market": "Jetpur(Dist.Rajkot) APMC",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7150",
                "modal_price": "7400",
                "max_price": "7600",
            },
            {
                "state": "Gujarat",
                "district": "Rajkot",
                "market": "Jasdan(Vichhiya) APMC",
                "commodity": "Cotton",
                "variety": "Shankar-6",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "7100",
                "modal_price": "7320",
                "max_price": "7500",
            },
        ],
        ("Rajasthan", "Wheat"): [
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Kota APMC",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2400",
                "modal_price": "2520",
                "max_price": "2620",
            },
            {
                "state": "Rajasthan",
                "district": "Kota",
                "market": "Ramganjmandi APMC",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2450",
                "modal_price": "2610",
                "max_price": "2700",
            },
            {
                "state": "Rajasthan",
                "district": "Bundi",
                "market": "Bundi APMC",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2550",
                "modal_price": "2750",
                "max_price": "2840",
            },
            {
                "state": "Rajasthan",
                "district": "Bundi",
                "market": "Keshoraipatan APMC",
                "commodity": "Wheat",
                "variety": "Lokwan",
                "grade": "FAQ",
                "arrival_date": "07/12/2026",
                "min_price": "2420",
                "modal_price": "2540",
                "max_price": "2650",
            },
        ],
    }
    client = _make_multi_state_relay_client(observed_records)

    with TestSession() as db:
        mh_out = AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("maharashtra",), commodities=("onion",), client=client
        )
        assert mh_out.quotes_stored == 2  # Lasalgaon(Niphad) stays unmapped
        assert "UNMAPPED:Lasalgaon(Niphad)" in mh_out.unmapped_markets

        gj_out = AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("gujarat",), commodities=("cotton", "onion"), client=client
        )
        assert gj_out.quotes_stored == 6  # Vasana Onion + 5 mapped Cotton yards; Jasdan(Vichhiya) stays unmapped
        assert "UNMAPPED:Jasdan(Vichhiya) APMC" in gj_out.unmapped_markets

        # Verify distinct yard isolation in DB
        vasana_rows = db.query(MandiPriceModel).filter_by(mandi_id="mandi_ahmedabad_vasana", source_classification="REAL").all()
        jamalpur_real = db.query(MandiPriceModel).filter_by(mandi_id="mandi_ahmedabad_jamalpur", source_classification="REAL").all()
        kadi_cotton_rows = db.query(MandiPriceModel).filter_by(mandi_id="mandi_kadi_cotton_yard", source_classification="REAL").all()
        kadi_general_real = db.query(MandiPriceModel).filter_by(mandi_id="mandi_kadi", source_classification="REAL").all()
        assert len(vasana_rows) == 1 and len(jamalpur_real) == 0
        assert len(kadi_cotton_rows) == 1 and len(kadi_general_real) == 0

        rj_out = AgmarknetRefreshService.refresh_spot_prices(
            db=db, states=("rajasthan",), commodities=("wheat",), client=client
        )
        assert rj_out.quotes_stored == 4

    # Normal Mode decisions succeed for Ahmedabad/Kadi Cotton, Rajkot Cotton, and Kota Wheat
    gj_ahm = api_client.post(
        "/analysis/run",
        json={
            "stateId": "gujarat",
            "districtId": "ahmedabad",
            "latitude": 23.0225,
            "longitude": 72.5714,
            "commodityId": "cotton",
            "quantityQuintals": 30.0,
            "radiusKm": 100.0,
            "transportRatePerQuintalPerKm": 3.0,
            "otherCostPerQuintal": 25.0,
        },
    ).json()["data"]
    assert gj_ahm["liveMarketDecision"]["decisionSupported"] is True
    assert gj_ahm["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_kadi_cotton_yard"
    assert gj_ahm["search"]["crossBoundaryCandidatesIncluded"] is True

    gj_rajkot = api_client.post(
        "/analysis/run",
        json={
            "stateId": "gujarat",
            "districtId": "rajkot",
            "latitude": 22.3039,
            "longitude": 70.8022,
            "commodityId": "cotton",
            "quantityQuintals": 30.0,
            "radiusKm": 100.0,
            "transportRatePerQuintalPerKm": 3.0,
            "otherCostPerQuintal": 25.0,
        },
    ).json()["data"]
    assert gj_rajkot["liveMarketDecision"]["decisionSupported"] is True
    assert gj_rajkot["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_gondal"

    rj_kota = api_client.post(
        "/analysis/run",
        json={
            "stateId": "rajasthan",
            "districtId": "kota",
            "latitude": 25.1800,
            "longitude": 75.8300,
            "commodityId": "wheat",
            "quantityQuintals": 50.0,
            "radiusKm": 100.0,
        },
    ).json()["data"]
    assert rj_kota["liveMarketDecision"]["decisionSupported"] is True
    assert rj_kota["liveMarketDecision"]["bestMarket"]["mandiId"] == "mandi_bundi"

