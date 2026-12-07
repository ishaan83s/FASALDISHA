"""
Top-Level Analysis Orchestrator Service.
SSOT Reference: 01_SYSTEM_ARCHITECTURE.md, 03_DECISION_ENGINE_SSOT.md, 05_API_CONTRACT.md
"""
from typing import Optional, List, Dict, Any
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResult,
    FarmerContext,
    SearchMetadata,
    DataProvenance,
    CandidateMandi,
    LiveQuoteFreshness,
)
from app.schemas.common import DataClassification
from app.services.geography_service import GeographyService
from app.services.mandi_service import MandiService, haversine_distance
from app.services.market_data_service import MarketDataService
from app.services.forecast_service import ForecastService
from app.services.transport_service import TransportService
from app.services.weather_service import WeatherService
from app.services.buyer_service import BuyerService
from app.services.risk_service import RiskService
from app.services.ranking_service import RankingService
from app.services.decision_engine import DecisionEngine


class AnalysisService:
    @staticmethod
    def run_analysis(request: AnalysisRequest, db: Session) -> AnalysisResult:
        """
        End-to-End Analysis Pipeline:
        1. Validate & Canonicalize Location Context (Guards against contradictory coordinates/districts)
        2. Resolve Commodity Metadata
        3. Dynamic Coordinate-based Nearby Mandi Discovery (Cross-Boundary)
        4. Market Price, Forecast, Transport & Synthetic Buyer Aggregation
        5. Unified Weather, Perishability & Route Risk Calculation
        6. Quantity-aware Comparative Economics & Transparent Multi-Factor Ranking
        7. Explainable Decision Engine with Deterministic Risk Override Capability
        8. Returns Frozen AnalysisResult Contract
        """
        # Step 1: Validate Geographic Context & Consistency against Geography Catalog
        from app.db.seed.india_catalog import COVERAGE_VERIFIED, get_state_catalog_entry

        requested_state_id = request.state_id.lower().strip()
        state_entry = get_state_catalog_entry(requested_state_id)
        district = GeographyService.get_district_by_id(request.district_id, db)
        if not district:
            if state_entry and not state_entry.verified_mandi_coverage:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"NO_AGMARKNET_COVERAGE: State '{state_entry.state_name}' has no verified AGMARKNET "
                        f"mandi mappings in FasalDisha yet ({state_entry.coverage_note})."
                    ),
                )
            raise HTTPException(
                status_code=422,
                detail=f"Invalid district '{request.district_id}'. Please select a supported district from the geography catalog.",
            )

        if district.state_id != requested_state_id:
            raise HTTPException(
                status_code=422,
                detail=f"District '{district.district_name}' belongs to state '{district.state_id}', not '{request.state_id}'.",
            )

        # Resolve submitted coordinates against the single authoritative geography catalog
        resolved_loc = GeographyService.resolve_location(request.latitude, request.longitude, db)
        if not resolved_loc.in_supported_region or resolved_loc.resolution_status != "RESOLVED":
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Geographic coordinates ({request.latitude:.4f}°N, {request.longitude:.4f}°E) fall outside "
                    f"supported coverage regions with verified AGMARKNET districts and cannot be associated with district '{district.district_name}'."
                ),
            )

        if (
            resolved_loc.state_id != request.state_id.lower().strip()
            or resolved_loc.district_id != request.district_id.lower().strip()
        ):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Location consistency error: Submitted coordinates ({request.latitude:.4f}°N, {request.longitude:.4f}°E) "
                    f"resolve to district '{resolved_loc.district_name}' ({resolved_loc.state_name}), "
                    f"which does not match declared district '{district.district_name}' ({district.state_id.capitalize()})."
                ),
            )

        # Step 2: Resolve Commodity Metadata
        commodity = GeographyService.get_commodity_by_id(request.commodity_id, db)
        if not commodity:
            # Fallback commodity metadata if not in DB yet
            from app.schemas.common import PerishabilityClass, CropGroup
            commodity = GeographyService.get_commodities(db=db)[0] if GeographyService.get_commodities(db=db) else None
            if not commodity:
                from app.schemas.geography import Commodity
                commodity = Commodity(
                    commodity_id=request.commodity_id,
                    commodity_name=request.commodity_id.capitalize(),
                    commodity_category="Agriculture",
                    perishability_class=PerishabilityClass.MODERATELY_PERISHABLE,
                    crop_group=CropGroup.PERISHABLE,
                    unit="quintal",
                    active=True,
                )

        # Step 2: Discover Eligible Nearby Mandis within radius (authoritative coordinate search)
        nearby_matches = MandiService.find_nearby_mandis(
            latitude=request.latitude,
            longitude=request.longitude,
            commodity_id=request.commodity_id,
            radius_km=request.radius_km,
            db=db,
        )

        demo_mode = bool(request.demo_mode)

        # Farmer context
        farmer_context = FarmerContext(
            state_id=request.state_id,
            district_id=request.district_id,
            latitude=request.latitude,
            longitude=request.longitude,
            quantity_quintals=request.quantity_quintals,
            radius_km=request.radius_km,
            transport_rate_per_quintal_per_km=request.transport_rate_per_quintal_per_km,
            other_cost_per_quintal=request.other_cost_per_quintal,
        )

        # Step 3: Farmer Origin Weather & Risk Summary
        origin_weather = WeatherService.get_weather_signal(
            latitude=request.latitude,
            longitude=request.longitude,
            state_id=request.state_id,
            district_id=request.district_id,
            db=db,
            demo_mode=demo_mode,
        )

        # Step 3b: Strict Live Spot Price Comparison (excludes seeded demo rows & hardcoded fallback)
        live_price_comparison = MarketDataService.build_live_price_comparison(
            commodity=commodity,
            nearby_matches=nearby_matches,
            quantity_quintals=request.quantity_quintals,
            db=db,
        )

        has_live_quotes = any(
            obs.freshness != LiveQuoteFreshness.UNAVAILABLE
            for obs in live_price_comparison.observations
        )

        # Entire legacy recommendation pipeline (forecasts, synthetic buyers, transport net return,
        # multi-factor ranking) is gated behind explicit demo_mode=True.
        raw_candidates: List[Dict[str, Any]] = []
        ranked_candis: List[CandidateMandi] = []
        live_market_decision = None
        mandi_schemas = {
            m.mandi_id: MandiService.to_schema(m) for m, _ in nearby_matches
        }

        if demo_mode:
            for mandi_model, dist_km in nearby_matches:
                mandi_schema = mandi_schemas[mandi_model.mandi_id]
                current_price, price_class = MarketDataService.get_latest_price(
                    mandi_id=mandi_model.mandi_id,
                    commodity_id=request.commodity_id,
                    db=db,
                    allow_seeded_baseline=True,
                )
                if current_price is None:
                    continue
                forecast = ForecastService.get_forecast(
                    commodity_id=request.commodity_id,
                    mandi_id=mandi_model.mandi_id,
                    current_price_override=current_price,
                    state_id=mandi_model.state_id,
                    district_id=mandi_model.district_id,
                )
                transport_per_q, total_transport = TransportService.calculate_transport(
                    distance_km=dist_km,
                    quantity_quintals=request.quantity_quintals,
                    custom_rate=request.transport_rate_per_quintal_per_km,
                )
                buyer_sig = BuyerService.get_buyer_signal(
                    mandi_id=mandi_model.mandi_id,
                    commodity_id=request.commodity_id,
                    db=db,
                )
                mandi_weather = WeatherService.get_weather_signal(
                    latitude=mandi_model.latitude,
                    longitude=mandi_model.longitude,
                    state_id=mandi_model.state_id,
                    district_id=mandi_model.district_id,
                    db=db,
                    demo_mode=demo_mode,
                )
                risk_score, risk_lvl, _ = RiskService.calculate_mandi_risk(
                    weather_signal=mandi_weather,
                    distance_km=dist_km,
                    perishability_class=commodity.perishability_class,
                    forecast_confidence=forecast.forecast_confidence,
                    forecast=forecast,
                )

                raw_candidates.append({
                    "mandi": mandi_schema,
                    "distance_km": dist_km,
                    "current_price": current_price,
                    "price_classification": price_class.value,
                    "forecast": forecast,
                    "transport_cost_per_quintal": transport_per_q,
                    "total_transport_cost": total_transport,
                    "buyer_signal": buyer_sig,
                    "weather_impact": mandi_weather,
                    "risk_score": risk_score,
                    "risk_level": risk_lvl,
                })

            # Step 4: Process Economics & Multi-Criteria Ranking (Demo Mode only)
            ranked_candis = RankingService.process_and_rank_candidates(
                raw_candidates=raw_candidates,
                quantity_quintals=request.quantity_quintals,
            )
            cross_boundary = any(
                (c.mandi.district_id != request.district_id.lower().strip() or c.mandi.state_id != request.state_id.lower().strip())
                for c in ranked_candis
            )
        else:
            # Normal mode: evaluate real-data "best supported market now" from comparable quotes
            mandi_weather_lookup: Dict[str, Any] = {}
            if live_price_comparison.comparison_available and live_price_comparison.comparable_groups:
                primary_mandi_ids = {
                    q.mandi_id for q in live_price_comparison.comparable_groups[0].quotes
                }
                mandi_model_map = {m.mandi_id: (m, d) for m, d in nearby_matches}
                for m_id in primary_mandi_ids:
                    entry = mandi_model_map.get(m_id)
                    if not entry:
                        continue
                    m_model, m_dist = entry
                    # Share origin weather for nearby markets (<20km) or when Open-Meteo is offline
                    if m_dist <= 20.0 or origin_weather.status == "UNAVAILABLE":
                        mandi_weather_lookup[m_id] = origin_weather
                    else:
                        mandi_weather_lookup[m_id] = WeatherService.get_weather_signal(
                            latitude=m_model.latitude,
                            longitude=m_model.longitude,
                            state_id=m_model.state_id,
                            district_id=m_model.district_id,
                            db=db,
                            demo_mode=False,
                        )

            top_quote = (
                live_price_comparison.comparable_groups[0].quotes[0]
                if live_price_comparison.comparison_available and live_price_comparison.comparable_groups
                else None
            )
            timing_gate = ForecastService.evaluate_real_history_timing_gate(
                mandi_id=top_quote.mandi_id if top_quote else None,
                commodity_id=request.commodity_id,
                db=db,
                state_id=request.state_id,
                district_id=request.district_id,
                mandi_name=top_quote.mandi_name if top_quote else None,
            )

            live_market_decision, live_decision_out = DecisionEngine.evaluate_live_market_decision(
                commodity=commodity,
                live_price_comparison=live_price_comparison,
                mandi_schemas=mandi_schemas,
                quantity_quintals=request.quantity_quintals,
                transport_rate_per_quintal_per_km=request.transport_rate_per_quintal_per_km,
                other_cost_per_quintal=request.other_cost_per_quintal,
                origin_weather=origin_weather,
                mandi_weather_lookup=mandi_weather_lookup,
                no_eligible_mandis_in_radius=(len(nearby_matches) == 0),
                timing_status_override=timing_gate,
            )
            cross_boundary = any(
                (o.district_id != request.district_id.lower().strip() or o.state_id != request.state_id.lower().strip())
                for o in live_market_decision.ranked_options
            )

        if not nearby_matches:
            search_status = "NO_ELIGIBLE_MANDI_IN_RADIUS"
        elif not demo_mode:
            if live_market_decision and live_market_decision.decision_supported:
                search_status = "LIVE_SUPPORTED_DECISION"
            elif has_live_quotes:
                search_status = "LIVE_QUOTES_ONLY"
            else:
                search_status = "LIVE_PRICES_UNAVAILABLE"
        elif not ranked_candis:
            search_status = "LIVE_PRICES_UNAVAILABLE"
        else:
            search_status = "OK"

        search_meta = SearchMetadata(
            candidate_count=len(ranked_candis) if demo_mode else (
                len(live_market_decision.ranked_options) if live_market_decision else 0
            ),
            search_status=search_status,
            cross_boundary_candidates_included=cross_boundary,
        )

        # Step 5: Resolve Local Mandi
        local_mandi_schema = None
        local_candidate = None
        if ranked_candis:
            closest = min(ranked_candis, key=lambda c: c.distance_km)
            local_mandi_schema = closest.mandi
            local_candidate = closest
        elif (
            not demo_mode
            and live_market_decision
            and live_market_decision.closest_comparable_market is not None
        ):
            local_mandi_schema = mandi_schemas.get(
                live_market_decision.closest_comparable_market.mandi_id
            )

        # Legacy forecast only exposed in Demo Mode
        top_forecast = ranked_candis[0].forecast if (demo_mode and ranked_candis) else None

        # Step 6: Origin Risk Summary
        if top_forecast is not None:
            risk_summary = RiskService.build_risk_summary(
                weather_signal=origin_weather,
                perishability_class=commodity.perishability_class,
                forecast_confidence=top_forecast.forecast_confidence,
                forecast=top_forecast,
            )
        else:
            risk_summary = RiskService.build_risk_summary(
                weather_signal=origin_weather,
                perishability_class=commodity.perishability_class,
                forecast_confidence=0.0,
                forecast=None,
            )
            if not has_live_quotes:
                risk_summary.data_completeness = 0.0
            elif origin_weather.status == "UNAVAILABLE":
                risk_summary.data_completeness = 0.5
            else:
                risk_summary.data_completeness = 1.0
            risk_summary.risk_factors = [
                f for f in risk_summary.risk_factors if not f.startswith("Model uncertainty penalty")
            ]
            if not has_live_quotes:
                risk_summary.risk_factors.append("Live market price baseline unavailable")

        # Step 7: Evaluate Explainable Decision
        if demo_mode:
            decision_out = DecisionEngine.evaluate_decision(
                commodity=commodity,
                local_mandi=local_candidate,
                ranked_candidates=ranked_candis,
                risk_summary=risk_summary,
                no_eligible_mandis_in_radius=(len(nearby_matches) == 0),
                refresh_failed=(live_price_comparison.refresh_status.status == "FAILED"),
                demo_mode=True,
                has_live_quotes=has_live_quotes,
            )
        else:
            decision_out = live_decision_out

        # Step 8: Assemble Provenance Metadata
        catalog_states = GeographyService.get_states(db)
        verified_state_names = [
            s.state_name for s in catalog_states if s.coverage_status == COVERAGE_VERIFIED
        ]
        unmapped_state_count = sum(
            1 for s in catalog_states if s.coverage_status != COVERAGE_VERIFIED
        )
        provenance = DataProvenance(
            coverage={
                "supportedStates": verified_state_names,
                "unmappedStatesCount": unmapped_state_count,
                "activeCommodity": commodity.commodity_name,
                "radiusKm": request.radius_km,
                "eligibleMandisInRadius": len(nearby_matches),
                "candidatesFound": len(ranked_candis),
                "analysisMode": "DEMO" if demo_mode else "LIVE",
                "livePriceComparisonAvailable": live_price_comparison.comparison_available,
                "liveComparableMandis": live_price_comparison.comparable_mandi_count,
                "liveDecisionSupported": bool(live_market_decision and live_market_decision.decision_supported),
                "timingForecastSupported": False,
            },
            buyer_data_classification=(
                DataClassification.SYNTHETIC if ranked_candis else DataClassification.UNAVAILABLE
            ),
        )

        return AnalysisResult(
            demo_mode=demo_mode,
            commodity=commodity,
            farmer_context=farmer_context,
            search=search_meta,
            local_mandi=local_mandi_schema,
            forecast=top_forecast,
            weather=origin_weather,
            risk_summary=risk_summary,
            nearby_mandis=ranked_candis,
            data_provenance=provenance,
            decision=decision_out,
            live_price_comparison=live_price_comparison,
            live_market_decision=live_market_decision,
        )
