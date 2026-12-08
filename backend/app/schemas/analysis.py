"""
Analysis Request and Response Schemas.
SSOT Reference: 03_DECISION_ENGINE_SSOT.md, 05_API_CONTRACT.md, 13_JUDGE_PROOF_AND_P0_ACCEPTANCE.md
"""
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import Field
from app.schemas.common import (
    BaseSchema,
    DataClassification,
    BaseDecision,
    FinalRecommendation,
    RiskLevel,
    DemandLevel,
)
from app.schemas.geography import Commodity, Mandi
from app.schemas.forecast import ForecastOutput
from app.schemas.weather import WeatherSignal


class AnalysisRequest(BaseSchema):
    """Canonical Request for POST /analysis/run."""
    state_id: str
    district_id: str
    latitude: float = Field(ge=-90.0, le=90.0, description="Farmer Latitude (-90 to 90)")
    longitude: float = Field(ge=-180.0, le=180.0, description="Farmer Longitude (-180 to 180)")
    commodity_id: str
    quantity_quintals: float = Field(gt=0, description="Quantity in quintals")
    radius_km: float = Field(default=100.0, ge=1.0, le=300.0)
    transport_rate_per_quintal_per_km: Optional[float] = Field(
        default=None,
        gt=0.0,
        description="Optional custom transport rate override in INR/quintal/km",
    )
    other_cost_per_quintal: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="Optional explicit mandi/handling/loading cost in INR/quintal",
    )
    demo_mode: bool = Field(
        default=False,
        description="Explicit opt-in to use legacy seeded demo baselines when live market quotes are absent",
    )


class FarmerContext(BaseSchema):
    state_id: str
    district_id: str
    latitude: float
    longitude: float
    quantity_quintals: float
    radius_km: float
    transport_rate_per_quintal_per_km: Optional[float] = None
    other_cost_per_quintal: Optional[float] = None


class SearchMetadata(BaseSchema):
    candidate_count: int
    search_status: str = "OK"  # "OK" | "NO_ELIGIBLE_MANDI_IN_RADIUS"
    cross_boundary_candidates_included: bool = False


class BuyerSignal(BaseSchema):
    active_buyer_count: int = 0
    demand_level: DemandLevel = DemandLevel.MEDIUM
    offer_strength: float = 50.0
    reliability: float = 50.0
    buyer_signal_score: float = 50.0
    classification: DataClassification = DataClassification.SYNTHETIC
    source_label: str = "Synthetic demo dataset"


class RankingBreakdown(BaseSchema):
    normalized_risk_adjusted_return: float
    buyer_signal_score: float
    data_quality_score: float
    top_factors: List[str] = []
    ranking_score: float


class CandidateMandi(BaseSchema):
    rank: int
    mandi: Mandi
    distance_km: float
    commodity_available: bool = True
    current_price: float
    forecast: ForecastOutput
    transport_cost_per_quintal: float
    total_transport_cost: float
    expected_revenue: float
    net_return: float
    risk_score: float
    risk_level: RiskLevel
    risk_adjusted_return: float
    buyer_signal: BuyerSignal
    weather_impact: WeatherSignal
    ranking_breakdown: RankingBreakdown
    ranking_score: float
    data_classification: Dict[str, Any] = {}


class RiskSummary(BaseSchema):
    overall_risk_score: float = 0.0
    risk_level: RiskLevel = RiskLevel.LOW
    data_completeness: float = 1.0
    risk_factors: List[str] = []


class DataProvenance(BaseSchema):
    coverage: Dict[str, Any] = {}
    buyer_data_classification: DataClassification = DataClassification.SYNTHETIC


class DecisionOutput(BaseSchema):
    base_decision: BaseDecision = BaseDecision.SELL_NOW
    final_recommendation: FinalRecommendation = FinalRecommendation.SELL_NOW
    risk_override_applied: bool = False
    recommended_mandi: Optional[Mandi] = None
    reason_codes: List[str] = []
    human_readable_reason: str = ""
    decision_confidence: float = 0.0


class LiveQuoteFreshness(str, Enum):
    CURRENT = "CURRENT"
    DATED_LAST_KNOWN = "DATED_LAST_KNOWN"
    UNAVAILABLE = "UNAVAILABLE"


class LivePriceObservation(BaseSchema):
    mandi_id: str
    mandi_name: str
    district_id: str
    state_id: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    distance_km: float
    provider_market_name: Optional[str] = None
    provider_market_id: Optional[str] = None
    handles_commodity: bool = True
    commodity_id: str
    commodity_name: str
    variety: Optional[str] = None
    grade: Optional[str] = None
    min_price: Optional[float] = None
    modal_price: Optional[float] = None
    max_price: Optional[float] = None
    unit: Optional[str] = None
    unit_basis: Optional[str] = None
    estimated_gross_sale_value: Optional[float] = None
    reported_date: Optional[str] = None
    age_days: Optional[int] = None
    freshness: LiveQuoteFreshness
    classification: DataClassification
    source: Optional[str] = None
    fetched_at: Optional[str] = None
    status_reason: str


class ComparableQuoteGroup(BaseSchema):
    group_key: str
    commodity_name: str
    variety: Optional[str] = None
    grade: Optional[str] = None
    unit: str
    reported_date_window: str
    comparable_mandi_count: int
    comparison_available: bool
    quotes: List[LivePriceObservation] = []
    unavailable_reason: Optional[str] = None


class RefreshStatusSummary(BaseSchema):
    status: str = "NEVER_RUN"  # SUCCESS | FAILED | SKIPPED | NEVER_RUN
    last_attempt_at: Optional[str] = None
    last_success_at: Optional[str] = None
    error_message: Optional[str] = None


class LivePriceComparison(BaseSchema):
    title: str = "Reported Mandi Price Comparison"
    commodity_id: str
    commodity_name: str
    quantity_quintals: float
    freshness_rule_current_max_age_days: int
    comparable_date_window_days: int
    comparison_available: bool
    comparable_mandi_count: int = 0
    unavailable_reason: Optional[str] = None
    scope_note: str
    comparable_groups: List[ComparableQuoteGroup] = []
    observations: List[LivePriceObservation] = []
    refresh_status: RefreshStatusSummary


class CostAssumptions(BaseSchema):
    distance_basis: str = "STRAIGHT_LINE_HAVERSINE"
    distance_note: str
    transport_rate_per_quintal_per_km: float
    transport_rate_source: str  # USER_ENTERED | DEFAULT_ASSUMPTION
    other_cost_per_quintal: float = 0.0
    other_cost_source: str  # USER_ENTERED | NONE_ASSUMED
    unit: str = "INR/quintal"


class MarketNetOption(BaseSchema):
    rank: int
    mandi_id: str
    mandi_name: str
    district_id: str
    state_id: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    provider_market_name: Optional[str] = None
    provider_market_id: Optional[str] = None
    distance_km: float
    distance_basis: str = "STRAIGHT_LINE_HAVERSINE"
    variety: Optional[str] = None
    grade: Optional[str] = None
    unit: str
    reported_date: str
    age_days: int
    freshness: LiveQuoteFreshness
    price_classification: DataClassification
    source: str
    modal_price: float
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    estimated_gross_value: float
    transport_cost_per_quintal: float
    estimated_transport_cost: float
    explicit_other_cost: float
    total_estimated_cost: float
    estimated_net_proceeds: float
    net_gain_vs_closest: Optional[float] = None
    is_best_supported: bool = False
    is_closest_comparable: bool = False
    weather_impact: Optional[WeatherSignal] = None


class TimingAdviceStatus(BaseSchema):
    supported: bool = False
    status: str = "UNAVAILABLE"  # UNAVAILABLE | SUPPORTED
    basis: str
    blocker: Optional[str] = None


class LiveMarketDecision(BaseSchema):
    decision_supported: bool
    recommendation_type: str  # BEST_SUPPORTED_MARKET_NOW | UNAVAILABLE
    based_on_dated_cache: bool = False
    comparable_group_key: Optional[str] = None
    commodity_name: str
    variety: Optional[str] = None
    grade: Optional[str] = None
    unit: Optional[str] = None
    unit_basis: Optional[str] = None
    reported_date_window: Optional[str] = None
    quantity_quintals: float
    best_market: Optional[MarketNetOption] = None
    closest_comparable_market: Optional[MarketNetOption] = None
    ranked_options: List[MarketNetOption] = []
    cost_assumptions: CostAssumptions
    timing_advice: TimingAdviceStatus
    weather_caution: Optional[str] = None
    assumptions_and_limitations: List[str] = []
    unavailable_reason: Optional[str] = None


class AnalysisResult(BaseSchema):
    """
    Canonical Top-level Response for POST /analysis/run.
    Frozen response schema for backend and frontend integration.
    """
    demo_mode: bool = False
    commodity: Commodity
    farmer_context: FarmerContext
    search: SearchMetadata
    local_mandi: Optional[Mandi] = None
    forecast: Optional[ForecastOutput] = None
    weather: WeatherSignal
    risk_summary: RiskSummary
    nearby_mandis: List[CandidateMandi] = []
    data_provenance: DataProvenance
    decision: DecisionOutput
    live_price_comparison: Optional[LivePriceComparison] = None
    live_market_decision: Optional[LiveMarketDecision] = None
