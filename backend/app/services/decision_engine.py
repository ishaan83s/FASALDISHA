"""
Explainable Decision Engine with Risk Overrides.
SSOT Reference: 03_DECISION_ENGINE_SSOT.md, 13_JUDGE_PROOF_AND_P0_ACCEPTANCE.md
"""
from typing import Dict, List, Optional, Tuple
from app.schemas.geography import Commodity, Mandi
from app.schemas.analysis import (
    CandidateMandi,
    CostAssumptions,
    DecisionOutput,
    LiveMarketDecision,
    LivePriceComparison,
    LiveQuoteFreshness,
    MarketNetOption,
    RiskSummary,
    TimingAdviceStatus,
)
from app.schemas.common import (
    BaseDecision,
    DataClassification,
    FinalRecommendation,
    PerishabilityClass,
    RiskLevel,
)
from app.schemas.weather import WeatherSignal
from app.config.constants import (
    TRAVEL_SIGNIFICANCE_THRESHOLD,
    HOLD_SIGNIFICANCE_THRESHOLD,
    HIGH_RISK_OVERRIDE_THRESHOLD,
)
from app.services.transport_service import TransportService


def _format_inr_amount(value: float) -> str:
    """Format INR consistently to whole rupees when exact, or 2 decimals when fractional paise exist."""
    rounded = round(float(value), 2)
    if abs(rounded - round(rounded)) < 0.005:
        return f"{int(round(rounded)):,}"
    return f"{rounded:,.2f}"


class DecisionEngine:
    @staticmethod
    def evaluate_decision(
        commodity: Commodity,
        local_mandi: Optional[CandidateMandi],
        ranked_candidates: List[CandidateMandi],
        risk_summary: RiskSummary,
        no_eligible_mandis_in_radius: bool = False,
        refresh_failed: bool = False,
        demo_mode: bool = False,
        has_live_quotes: bool = False,
    ) -> DecisionOutput:
        """
        Synthesizes Market Forecasts, Economics, Buyer Signals, and Risk Overrides
        only in explicit demo mode, or withholds sell-or-wait advice cleanly in live
        spot-price mode and when no verified quotes are available.
        """
        if not demo_mode or not ranked_candidates:
            if no_eligible_mandis_in_radius:
                reason_codes = ["NO_ELIGIBLE_MANDI_IN_RADIUS"]
                if not demo_mode:
                    reason_codes.append("LEGACY_RECOMMENDATION_DEMO_ONLY")
                reason_msg = (
                    "Sell-or-wait recommendation unavailable: no active mandis within the search radius "
                    f"handle {commodity.commodity_name}."
                )
            elif not demo_mode and has_live_quotes:
                reason_codes = ["LIVE_SPOT_COMPARISON_ONLY", "LEGACY_RECOMMENDATION_DEMO_ONLY"]
                reason_msg = (
                    "Normal mode displays verified reported AGMARKNET spot prices and estimated gross sale "
                    "value only. Legacy forecasts, synthetic buyer scores, sell-or-wait recommendations, and "
                    "take-home estimates are restricted to Demo Mode."
                )
            else:
                reason_codes = ["LIVE_PRICES_UNAVAILABLE"]
                if not demo_mode:
                    reason_codes.append("LEGACY_RECOMMENDATION_DEMO_ONLY")
                if refresh_failed:
                    reason_codes.append("FEED_REFRESH_FAILED")
                reason_msg = (
                    "Sell-or-wait recommendation and take-home estimates are unavailable because no verified "
                    f"live AGMARKNET prices are cached for nearby {commodity.commodity_name} markets. "
                    + (
                        "Latest feed refresh failed or timed out. "
                        if refresh_failed
                        else ""
                    )
                    + (
                        "Enable Seeded Demo Mode only if you intentionally want legacy August 2026 baseline scenarios."
                        if not demo_mode
                        else ""
                    )
                ).strip()

            return DecisionOutput(
                base_decision=BaseDecision.UNAVAILABLE,
                final_recommendation=FinalRecommendation.UNAVAILABLE,
                risk_override_applied=False,
                recommended_mandi=None,
                reason_codes=reason_codes,
                human_readable_reason=reason_msg,
                decision_confidence=0.0,
            )

        top_candidate = ranked_candidates[0]
        reason_codes: List[str] = []
        
        # Step 1: Evaluate Base Decision
        local_return = local_mandi.risk_adjusted_return if local_mandi else top_candidate.risk_adjusted_return
        top_return = top_candidate.risk_adjusted_return
        
        travel_margin = (top_return - local_return) / max(local_return, 1.0) if local_mandi else 0.0
        
        # Check forecast gain over current price (including peak horizon gain)
        curr_price = top_candidate.current_price
        expected_7d = top_candidate.forecast.forecast_7_day
        peak_price = top_candidate.forecast.expected_peak_price
        best_future_price = max(expected_7d, peak_price)
        forecast_gain = (best_future_price - curr_price) / max(curr_price, 1.0)

        is_perishable = commodity.perishability_class in [
            PerishabilityClass.HIGHLY_PERISHABLE,
            PerishabilityClass.MODERATELY_PERISHABLE,
        ]

        if local_mandi and top_candidate.mandi.mandi_id != local_mandi.mandi.mandi_id and travel_margin >= TRAVEL_SIGNIFICANCE_THRESHOLD:
            base_decision = BaseDecision.TRAVEL
            reason_codes.append("TRAVEL_GAIN_ABOVE_THRESHOLD")
        elif (forecast_gain >= HOLD_SIGNIFICANCE_THRESHOLD or top_candidate.forecast.peak_alert) and commodity.perishability_class != PerishabilityClass.HIGHLY_PERISHABLE:
            base_decision = BaseDecision.HOLD
            reason_codes.append("HOLD_GAIN_ABOVE_THRESHOLD")
        else:
            base_decision = BaseDecision.SELL_NOW
            reason_codes.append("SELL_NOW_DEFAULT")

        # Step 2: Evaluate Risk Override (SSOT 03 Section 10 & SSOT 13 Section A)
        risk_override_applied = False
        final_rec = FinalRecommendation.SELL_NOW
        human_reason = ""

        # Case A: Perishable crop with elevated weather/alert risk -> SELL_EARLY_DUE_TO_RISK
        if (base_decision == BaseDecision.HOLD or is_perishable) and (
            risk_summary.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]
            or risk_summary.overall_risk_score >= HIGH_RISK_OVERRIDE_THRESHOLD
        ):
            base_decision = BaseDecision.HOLD
            risk_override_applied = True
            final_rec = FinalRecommendation.SELL_EARLY_DUE_TO_RISK
            reason_codes.append("WEATHER_RISK_HIGH")
            reason_codes.append("RISK_OVERRIDE_SELL_EARLY")
            human_reason = (
                f"Holding {commodity.commodity_name} is overridden due to active severe weather/waterlogging alerts. "
                f"Recommended to SELL EARLY at {top_candidate.mandi.mandi_name} to prevent crop spoilage."
            )

        # Case B: TRAVEL with severe top mandi risk -> Find safer alternative or AVOID
        elif base_decision == BaseDecision.TRAVEL and top_candidate.risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]:
            # Look for a safer candidate
            safer_candidates = [c for c in ranked_candidates if c.risk_level in [RiskLevel.LOW, RiskLevel.MODERATE]]
            if safer_candidates:
                top_candidate = safer_candidates[0]
                risk_override_applied = True
                final_rec = FinalRecommendation.SELL_AT_RECOMMENDED_MANDI
                reason_codes.append("RISK_OVERRIDE_AVOID_ROUTE")
                human_reason = (
                    f"Higher return market had critical transit risk. "
                    f"Rerouted to safer alternative {top_candidate.mandi.mandi_name} "
                    f"offering ₹{top_candidate.risk_adjusted_return:,.0f} net return."
                )
            else:
                risk_override_applied = True
                final_rec = FinalRecommendation.AVOID_MANDI_OR_ROUTE
                reason_codes.append("RISK_OVERRIDE_AVOID_ROUTE")
                human_reason = "Elevated weather and transit risk across regional routes. Recommend avoiding long transit."

        # Case C: Standard TRAVEL execution
        elif base_decision == BaseDecision.TRAVEL:
            final_rec = FinalRecommendation.SELL_AT_RECOMMENDED_MANDI
            human_reason = (
                f"Transport-adjusted net return at {top_candidate.mandi.mandi_name} "
                f"(₹{top_candidate.net_return:,.0f}) exceeds local market by "
                f"+{round(travel_margin*100, 1)}%, backed by {top_candidate.buyer_signal.active_buyer_count} active buyers."
            )

        # Case D: Standard HOLD execution
        elif base_decision == BaseDecision.HOLD:
            final_rec = FinalRecommendation.HOLD
            human_reason = (
                f"Crop prices are projected to appreciate by +{round(forecast_gain*100, 1)}% over 7 days. "
                f"Low risk conditions allow holding for better returns at {top_candidate.mandi.mandi_name}."
            )

        # Case E: Standard SELL NOW execution
        else:
            final_rec = FinalRecommendation.SELL_NOW
            if is_perishable and commodity.perishability_class == PerishabilityClass.HIGHLY_PERISHABLE:
                reason_codes.append("PERISHABILITY_URGENCY_HIGH")
                human_reason = (
                    f"Commodity is highly perishable. Selling immediately at {top_candidate.mandi.mandi_name} "
                    f"maximizes realized value at ₹{top_candidate.current_price:,.0f}/quintal."
                )
            else:
                human_reason = (
                    f"Current spot price (₹{top_candidate.current_price:,.0f}/quintal) offers optimal certainty. "
                    f"Recommend immediate sale at {top_candidate.mandi.mandi_name}."
                )

        # Decision confidence derivation (evidence strength + data completeness)
        conf = 0.82
        if risk_override_applied:
            conf = 0.88
        elif travel_margin > 0.10:
            conf = 0.85
        elif is_perishable:
            conf = 0.80

        return DecisionOutput(
            base_decision=base_decision,
            final_recommendation=final_rec,
            risk_override_applied=risk_override_applied,
            recommended_mandi=top_candidate.mandi,
            reason_codes=reason_codes,
            human_readable_reason=human_reason,
            decision_confidence=conf,
        )

    @staticmethod
    def evaluate_live_market_decision(
        commodity: Commodity,
        live_price_comparison: LivePriceComparison,
        mandi_schemas: Dict[str, Mandi],
        quantity_quintals: float,
        transport_rate_per_quintal_per_km: Optional[float],
        other_cost_per_quintal: Optional[float],
        origin_weather: WeatherSignal,
        mandi_weather_lookup: Dict[str, WeatherSignal],
        no_eligible_mandis_in_radius: bool = False,
        timing_status_override: Optional[TimingAdviceStatus] = None,
    ) -> Tuple[LiveMarketDecision, DecisionOutput]:
        """
        Compute a strictly evidence-backed "Best Supported Market Now" decision from
        comparable authentic AGMARKNET quotes, verified distances, explicit transport/other
        cost inputs, and live Open-Meteo weather (with zero synthetic buyers or unvalidated ML timing).
        """
        rate_used, rate_source = TransportService.resolve_transport_rate(
            transport_rate_per_quintal_per_km
        )
        other_q = (
            round(float(other_cost_per_quintal), 2)
            if (other_cost_per_quintal is not None and other_cost_per_quintal >= 0)
            else 0.0
        )
        other_source = "USER_ENTERED" if other_cost_per_quintal is not None else "NONE_ASSUMED"

        cost_assumptions = CostAssumptions(
            distance_basis="STRAIGHT_LINE_HAVERSINE",
            distance_note=(
                "Distances use straight-line Haversine coordinates between your selected location "
                "and APMC market coordinates; road travel distance and tolls may be higher."
            ),
            transport_rate_per_quintal_per_km=rate_used,
            transport_rate_source=rate_source,
            other_cost_per_quintal=other_q,
            other_cost_source=other_source,
            unit="INR/quintal",
        )
        timing_status = timing_status_override or TimingAdviceStatus(
            supported=False,
            status="UNAVAILABLE",
            basis="Current comparable spot quotes only; sell-now vs wait timing advice is withheld.",
            blocker=(
                "Validated multi-day real AGMARKNET history is unavailable in cache and existing "
                "ML artifacts were trained on synthetic 2025 sine-wave data without real-history validation."
            ),
        )

        refresh_failed = live_price_comparison.refresh_status.status == "FAILED"
        has_live_quotes = any(
            obs.freshness != LiveQuoteFreshness.UNAVAILABLE
            for obs in live_price_comparison.observations
        )

        if (
            no_eligible_mandis_in_radius
            or not live_price_comparison.comparison_available
            or not live_price_comparison.comparable_groups
        ):
            reason_codes: List[str] = ["TIMING_FORECAST_UNAVAILABLE"]
            if no_eligible_mandis_in_radius:
                reason_codes.insert(0, "NO_ELIGIBLE_MANDI_IN_RADIUS")
                reason_msg = (
                    f"Best-market decision unavailable: no active catalog mandis within the search "
                    f"radius handle {commodity.commodity_name}."
                )
            elif has_live_quotes:
                reason_codes.insert(0, "UNCOMPARABLE_OR_SINGLE_QUOTE")
                reason_msg = (
                    live_price_comparison.unavailable_reason
                    or "Best-market comparison unavailable: at least 2 comparable markets are required."
                )
            else:
                reason_codes.insert(0, "LIVE_PRICES_UNAVAILABLE")
                if refresh_failed:
                    reason_codes.append("FEED_REFRESH_FAILED")
                reason_msg = (
                    live_price_comparison.unavailable_reason
                    or (
                        f"Best-market decision unavailable: no verified AGMARKNET spot quotes are cached "
                        f"for nearby {commodity.commodity_name} markets."
                    )
                )

            live_decision = LiveMarketDecision(
                decision_supported=False,
                recommendation_type="UNAVAILABLE",
                commodity_name=commodity.commodity_name,
                quantity_quintals=quantity_quintals,
                cost_assumptions=cost_assumptions,
                timing_advice=timing_status,
                unavailable_reason=reason_msg,
                assumptions_and_limitations=[
                    cost_assumptions.distance_note,
                    timing_status.blocker or timing_status.basis,
                    "Buyer demand signals are unavailable in normal mode (synthetic buyer scores excluded).",
                ],
            )
            decision_out = DecisionOutput(
                base_decision=BaseDecision.UNAVAILABLE,
                final_recommendation=FinalRecommendation.UNAVAILABLE,
                risk_override_applied=False,
                recommended_mandi=None,
                reason_codes=reason_codes,
                human_readable_reason=reason_msg,
                decision_confidence=0.0,
            )
            return live_decision, decision_out

        primary_group = live_price_comparison.comparable_groups[0]
        raw_options: List[MarketNetOption] = []

        for obs in primary_group.quotes:
            if obs.modal_price is None:
                continue
            gross = round(obs.modal_price * quantity_quintals, 2)
            t_per_q, total_transport, explicit_other, total_cost = (
                TransportService.calculate_explicit_costs(
                    distance_km=obs.distance_km,
                    quantity_quintals=quantity_quintals,
                    custom_rate=rate_used,
                    other_cost_per_quintal=other_q,
                )
            )
            net_proceeds = round(gross - total_cost, 2)
            m_weather = mandi_weather_lookup.get(obs.mandi_id, origin_weather)
            cand_mandi = mandi_schemas.get(obs.mandi_id)

            raw_options.append(
                MarketNetOption(
                    rank=1,
                    mandi_id=obs.mandi_id,
                    mandi_name=obs.mandi_name,
                    district_id=obs.district_id,
                    state_id=obs.state_id,
                    latitude=obs.latitude if obs.latitude is not None else (cand_mandi.latitude if cand_mandi else None),
                    longitude=obs.longitude if obs.longitude is not None else (cand_mandi.longitude if cand_mandi else None),
                    provider_market_name=obs.provider_market_name,
                    provider_market_id=obs.provider_market_id,
                    distance_km=obs.distance_km,
                    distance_basis="STRAIGHT_LINE_HAVERSINE",
                    variety=obs.variety,
                    grade=obs.grade,
                    unit=obs.unit or primary_group.unit,
                    reported_date=obs.reported_date or primary_group.reported_date_window,
                    age_days=obs.age_days if obs.age_days is not None else 0,
                    freshness=obs.freshness,
                    price_classification=obs.classification,
                    source=obs.source or "AGMARKNET / data.gov.in",
                    modal_price=obs.modal_price,
                    min_price=obs.min_price,
                    max_price=obs.max_price,
                    estimated_gross_value=gross,
                    transport_cost_per_quintal=t_per_q,
                    estimated_transport_cost=total_transport,
                    explicit_other_cost=explicit_other,
                    total_estimated_cost=total_cost,
                    estimated_net_proceeds=net_proceeds,
                    weather_impact=m_weather,
                )
            )

        if len(raw_options) < 2:
            fallback_msg = (
                "Best-market comparison unavailable: fewer than 2 valid comparable market quotes remain."
            )
            return (
                LiveMarketDecision(
                    decision_supported=False,
                    recommendation_type="UNAVAILABLE",
                    commodity_name=commodity.commodity_name,
                    quantity_quintals=quantity_quintals,
                    cost_assumptions=cost_assumptions,
                    timing_advice=timing_status,
                    unavailable_reason=fallback_msg,
                ),
                DecisionOutput(
                    base_decision=BaseDecision.UNAVAILABLE,
                    final_recommendation=FinalRecommendation.UNAVAILABLE,
                    risk_override_applied=False,
                    recommended_mandi=None,
                    reason_codes=["UNCOMPARABLE_OR_SINGLE_QUOTE", "TIMING_FORECAST_UNAVAILABLE"],
                    human_readable_reason=fallback_msg,
                    decision_confidence=0.0,
                ),
            )

        # Rank strictly by highest estimated net proceeds, then shorter distance, fresher quote, name
        raw_options.sort(
            key=lambda o: (-o.estimated_net_proceeds, o.distance_km, o.age_days, o.mandi_name)
        )
        closest_option = min(raw_options, key=lambda o: (o.distance_km, -o.estimated_net_proceeds))

        ranked_options: List[MarketNetOption] = []
        for idx, opt in enumerate(raw_options, start=1):
            is_best = idx == 1
            is_closest = opt.mandi_id == closest_option.mandi_id
            net_diff = round(opt.estimated_net_proceeds - closest_option.estimated_net_proceeds, 2)
            ranked_options.append(
                opt.model_copy(
                    update={
                        "rank": idx,
                        "is_best_supported": is_best,
                        "is_closest_comparable": is_closest,
                        "net_gain_vs_closest": net_diff,
                    }
                )
            )

        best_option = ranked_options[0]
        closest_updated = next(o for o in ranked_options if o.is_closest_comparable)
        based_on_dated_cache = any(
            o.freshness == LiveQuoteFreshness.DATED_LAST_KNOWN for o in ranked_options
        )
        group_quotes_explicit_units = all(
            (q.unit_basis == "UPSTREAM_EXPLICIT")
            for q in primary_group.quotes
            if q.modal_price is not None
        )
        decision_unit_basis = (
            "UPSTREAM_EXPLICIT"
            if group_quotes_explicit_units
            else "UPSTREAM_OMITTED_CONVENTION"
        )
        has_tie_for_best = (
            len(ranked_options) >= 2
            and abs(ranked_options[0].estimated_net_proceeds - ranked_options[1].estimated_net_proceeds) < 0.01
        )

        # Live weather caution assessment (no fabricated alerts)
        best_weather = best_option.weather_impact or origin_weather
        weather_caution: Optional[str] = None
        is_perishable = commodity.perishability_class in (
            PerishabilityClass.HIGHLY_PERISHABLE,
            PerishabilityClass.MODERATELY_PERISHABLE,
        )
        if best_weather.status == "ACTIVE" and best_weather.impact_level in (
            RiskLevel.HIGH,
            RiskLevel.CRITICAL,
        ):
            cond = best_weather.condition_label or best_weather.impact_level.value
            if is_perishable:
                weather_caution = (
                    f"Live Open-Meteo point alert ({cond}): elevated spoilage risk for "
                    f"{commodity.commodity_name}; avoid dispatch delays, protect produce from moisture, and check local road conditions separately."
                )
            else:
                weather_caution = (
                    f"Live Open-Meteo point alert ({cond}): moderate/high weather caution near this location; "
                    "verify tarpaulin/storage protection and check local road conditions separately."
                )

        limitations: List[str] = [
            cost_assumptions.distance_note,
            (
                f"Transport cost assumes ₹{rate_used:g}/quintal/km ({'user-entered rate' if rate_source == 'USER_ENTERED' else 'editable default assumption'}). "
                f"Other mandi/handling charges: ₹{other_q:g}/quintal ({'user-entered' if other_source == 'USER_ENTERED' else 'none assumed unless entered'})."
            ),
            timing_status.basis,
            "Buyer demand and real-time arrival queues are unavailable (synthetic buyer scores are excluded in normal mode).",
        ]
        if based_on_dated_cache:
            limitations.insert(
                0,
                f"Comparison uses dated cached REAL AGMARKNET quotes from {primary_group.reported_date_window} "
                f"(up to {max(o.age_days for o in ranked_options)} day(s) old); confirm current yard rates before dispatch.",
            )
        if best_weather.status == "UNAVAILABLE" or origin_weather.status == "UNAVAILABLE":
            limitations.append(
                "Live Open-Meteo weather was unavailable for part or all of this route; transit weather risk could not be verified."
            )
        if best_option.estimated_net_proceeds <= 0:
            limitations.append(
                "Estimated transport and handling costs exceed gross spot sale value at these quotes; review transport assumptions or local sale."
            )
        if decision_unit_basis != "UPSTREAM_EXPLICIT":
            limitations.append(
                "Upstream AGMARKNET feed omitted the unit field; INR/quintal convention is applied using per-commodity wholesale sanity bounds rather than explicit upstream units."
            )
        if has_tie_for_best:
            limitations.append(
                "Tie-break: multiple markets yield identical estimated net proceeds; shorter straight-line distance broke the tie."
            )

        best_mandi_schema = mandi_schemas.get(best_option.mandi_id)
        is_travel = best_option.mandi_id != closest_updated.mandi_id
        base_dec = BaseDecision.TRAVEL if is_travel else BaseDecision.SELL_NOW
        final_rec = (
            FinalRecommendation.SELL_AT_RECOMMENDED_MANDI if is_travel else FinalRecommendation.SELL_NOW
        )

        reason_codes: List[str] = [
            "BEST_SUPPORTED_MARKET_NOW",
            "COMPARABLE_REAL_QUOTES",
            "STRAIGHT_LINE_DISTANCE_ESTIMATE",
            "TIMING_FORECAST_UNAVAILABLE",
        ]
        if rate_source == "USER_ENTERED" or other_source == "USER_ENTERED":
            reason_codes.append("USER_ENTERED_COSTS")
        if based_on_dated_cache:
            reason_codes.append("DATED_CACHE_FALLBACK")
        if weather_caution:
            reason_codes.append("LIVE_WEATHER_CAUTION")
        if best_weather.status == "UNAVAILABLE" or origin_weather.status == "UNAVAILABLE":
            reason_codes.append("WEATHER_UNAVAILABLE")

        variety_spec = " / ".join(filter(None, [primary_group.variety, primary_group.grade]))
        spec_clause = f" ({variety_spec})" if variety_spec else ""
        date_clause = (
            f"dated cached quotes from {primary_group.reported_date_window}"
            if based_on_dated_cache
            else f"reported quotes on {primary_group.reported_date_window}"
        )
        gain_clause = (
            f" (+₹{_format_inr_amount(best_option.net_gain_vs_closest or 0.0)} vs closest comparable {closest_updated.mandi_name})"
            if is_travel and (best_option.net_gain_vs_closest or 0.0) > 0
            else " (closest comparable market also yields highest estimated net proceeds)"
        )
        human_reason = (
            f"Best supported market now among {len(ranked_options)} comparable {commodity.commodity_name}{spec_clause} "
            f"markets using {date_clause}: {best_option.mandi_name} at ₹{_format_inr_amount(best_option.modal_price)}/quintal "
            f"(est. net proceeds ₹{_format_inr_amount(best_option.estimated_net_proceeds)} = ₹{_format_inr_amount(best_option.estimated_gross_value)} gross "
            f"- ₹{_format_inr_amount(best_option.total_estimated_cost)} est. straight-line transport/handling){gain_clause}. "
            "7-day sell-now vs wait timing advice is withheld pending validated multi-day historical forecasts."
        )

        live_decision = LiveMarketDecision(
            decision_supported=True,
            recommendation_type="BEST_SUPPORTED_MARKET_NOW",
            based_on_dated_cache=based_on_dated_cache,
            comparable_group_key=primary_group.group_key,
            commodity_name=commodity.commodity_name,
            variety=primary_group.variety,
            grade=primary_group.grade,
            unit=primary_group.unit,
            unit_basis=decision_unit_basis,
            reported_date_window=primary_group.reported_date_window,
            quantity_quintals=quantity_quintals,
            best_market=best_option,
            closest_comparable_market=closest_updated,
            ranked_options=ranked_options,
            cost_assumptions=cost_assumptions,
            timing_advice=timing_status,
            weather_caution=weather_caution,
            assumptions_and_limitations=limitations,
        )
        decision_out = DecisionOutput(
            base_decision=base_dec,
            final_recommendation=final_rec,
            risk_override_applied=False,
            recommended_mandi=best_mandi_schema,
            reason_codes=reason_codes,
            human_readable_reason=human_reason,
            decision_confidence=0.0,
        )
        return live_decision, decision_out
