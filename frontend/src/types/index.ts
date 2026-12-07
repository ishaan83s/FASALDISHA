/**
 * TypeScript Type Definitions for FasalDisha.
 * SSOT Reference: 05_API_CONTRACT.md, 06_FRONTEND_CONTRACT.md
 */

export type DataClassification =
  | 'REAL'
  | 'CACHED_REAL'
  | 'SEEDED'
  | 'SYNTHETIC'
  | 'DERIVED'
  | 'UNAVAILABLE';

export type PerishabilityClass =
  | 'HIGHLY_PERISHABLE'
  | 'MODERATELY_PERISHABLE'
  | 'NON_PERISHABLE';

export type CropGroup = 'PERISHABLE' | 'NON_PERISHABLE';

export type BaseDecision = 'SELL_NOW' | 'HOLD' | 'TRAVEL' | 'UNAVAILABLE';

export type FinalRecommendation =
  | 'SELL_NOW'
  | 'HOLD'
  | 'SELL_AT_RECOMMENDED_MANDI'
  | 'SELL_EARLY_DUE_TO_RISK'
  | 'AVOID_MANDI_OR_ROUTE'
  | 'UNAVAILABLE';

export type RiskLevel = 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL' | 'UNAVAILABLE';

export type DemandLevel = 'LOW' | 'MEDIUM' | 'HIGH';

export type ModelType = 'LIVE' | 'PRECOMPUTED';

export type ForecastScope = 'DIRECT_MODEL' | 'DERIVED_PROPAGATION';

export type LocationSource = 'MANUAL' | 'GPS' | 'PRESET';
export type LocationResolutionStatus = 'RESOLVED' | 'OUT_OF_BOUNDS' | 'UNRESOLVED';

export interface CanonicalLocation {
  stateId: string;
  districtId: string;
  latitude: number;
  longitude: number;
  displayName?: string;
  source: LocationSource;
  resolutionStatus?: LocationResolutionStatus;
  distanceKm?: number;
}

export interface ResolvedLocation {
  stateId?: string;
  stateName?: string;
  districtId?: string;
  districtName?: string;
  latitude: number;
  longitude: number;
  distanceKm?: number;
  inSupportedRegion: boolean;
  displayName: string;
  source: string;
  resolutionStatus: 'RESOLVED' | 'OUT_OF_BOUNDS';
}

export type CoverageStatus = 'VERIFIED_MANDI_CATALOG' | 'NOT_MAPPED_IN_CATALOG';

export interface State {
  stateId: string;
  stateName: string;
  active: boolean;
  sourceClassification: DataClassification;
  districtCount?: number;
  mandiCount?: number;
  liveQuoteCount?: number;
  coverageStatus?: CoverageStatus;
  coverageNote?: string | null;
}

export interface District {
  districtId: string;
  stateId: string;
  districtName: string;
  latitude?: number;
  longitude?: number;
  active: boolean;
  sourceClassification: DataClassification;
  mandiCount?: number;
  liveQuoteCount?: number;
  coverageStatus?: CoverageStatus;
}

export interface Commodity {
  commodityId: string;
  commodityName: string;
  commodityCategory: string;
  perishabilityClass: PerishabilityClass;
  cropGroup: CropGroup;
  unit: string;
  active: boolean;
}

export interface Mandi {
  mandiId: string;
  mandiName: string;
  stateId: string;
  districtId: string;
  latitude: floatNumber;
  longitude: floatNumber;
  active: boolean;
  locationClassification: DataClassification;
}

type floatNumber = number;

export interface DailyForecastPoint {
  day: number;
  predictedPrice: number;
  confidence?: number;
}

export interface ForecastOutput {
  currentPrice: number;
  forecast1Day: number;
  forecast3Day: number;
  forecast7Day: number;
  expectedPeakPrice: number;
  peakDay: number;
  peakAlert: boolean;
  dailyForecast: DailyForecastPoint[];
  forecastConfidence: number;
  modelType: ModelType;
  historyWindowDays: number;
  historyClassification: DataClassification;
  historySourceLabel: string;
  forecastScope: ForecastScope;
}

export interface WeatherEventDetail {
  eventId?: string;
  eventType: string;
  severity: RiskLevel;
  eventDate?: string;
  description?: string;
  classification: DataClassification;
  sourceLabel: string;
}

export interface WeatherSignal {
  status: 'ACTIVE' | 'UNAVAILABLE';
  impactLevel: RiskLevel;
  events: WeatherEventDetail[];
  classification: DataClassification;
  sourceLabel: string;
  temperatureC?: number | null;
  tempMaxC?: number | null;
  tempMinC?: number | null;
  weatherCode?: number | null;
  conditionLabel?: string | null;
  humidityPercent?: number | null;
  windSpeedKmh?: number | null;
  precipitationMm?: number | null;
  precipitationProbability?: number | null;
  locationName?: string | null;
  observedAt?: string | null;
  isDay?: boolean | null;
}

export interface BuyerSignal {
  activeBuyerCount: number;
  demandLevel: DemandLevel;
  offerStrength: number;
  reliability: number;
  buyerSignalScore: number;
  classification: DataClassification;
  sourceLabel: string;
}

export interface RankingBreakdown {
  normalizedRiskAdjustedReturn: number;
  buyerSignalScore: number;
  dataQualityScore: number;
  topFactors: string[];
  rankingScore: number;
}

export interface CandidateMandi {
  rank: number;
  mandi: Mandi;
  distanceKm: number;
  commodityAvailable: boolean;
  currentPrice: number;
  forecast: ForecastOutput;
  transportCostPerQuintal: number;
  totalTransportCost: number;
  expectedRevenue: number;
  netReturn: number;
  riskScore: number;
  riskLevel: RiskLevel;
  riskAdjustedReturn: number;
  buyerSignal: BuyerSignal;
  weatherImpact: WeatherSignal;
  rankingBreakdown: RankingBreakdown;
  rankingScore: number;
  dataClassification: Record<string, any>;
}

export interface FarmerContext {
  stateId: string;
  districtId: string;
  latitude: number;
  longitude: number;
  quantityQuintals: number;
  radiusKm: number;
  transportRatePerQuintalPerKm?: number | null;
  otherCostPerQuintal?: number | null;
}

export interface SearchMetadata {
  candidateCount: number;
  searchStatus: string;
  crossBoundaryCandidatesIncluded: boolean;
}

export interface RiskSummary {
  overallRiskScore: number;
  riskLevel: RiskLevel;
  dataCompleteness: number;
  riskFactors: string[];
}

export interface DataProvenance {
  coverage: Record<string, any>;
  buyerDataClassification: DataClassification;
}

export interface DecisionOutput {
  baseDecision: BaseDecision;
  finalRecommendation: FinalRecommendation;
  riskOverrideApplied: boolean;
  recommendedMandi?: Mandi;
  reasonCodes: string[];
  humanReadableReason: string;
  decisionConfidence: number;
}

export type LiveQuoteFreshness = 'CURRENT' | 'DATED_LAST_KNOWN' | 'UNAVAILABLE';

export interface LivePriceObservation {
  mandiId: string;
  mandiName: string;
  districtId: string;
  stateId: string;
  latitude?: number | null;
  longitude?: number | null;
  distanceKm: number;
  providerMarketName?: string | null;
  providerMarketId?: string | null;
  handlesCommodity: boolean;
  commodityId: string;
  commodityName: string;
  variety?: string | null;
  grade?: string | null;
  minPrice?: number | null;
  modalPrice?: number | null;
  maxPrice?: number | null;
  unit?: string | null;
  unitBasis?: string | null;
  estimatedGrossSaleValue?: number | null;
  reportedDate?: string | null;
  ageDays?: number | null;
  freshness: LiveQuoteFreshness;
  classification: DataClassification;
  source?: string | null;
  fetchedAt?: string | null;
  statusReason: string;
}

export interface ComparableQuoteGroup {
  groupKey: string;
  commodityName: string;
  variety?: string | null;
  grade?: string | null;
  unit: string;
  reportedDateWindow: string;
  comparableMandiCount: number;
  comparisonAvailable: boolean;
  quotes: LivePriceObservation[];
  unavailableReason?: string | null;
}

export interface RefreshStatusSummary {
  status: string;
  lastAttemptAt?: string | null;
  lastSuccessAt?: string | null;
  errorMessage?: string | null;
}

export interface LivePriceComparison {
  title: string;
  commodityId: string;
  commodityName: string;
  quantityQuintals: number;
  freshnessRuleCurrentMaxAgeDays: number;
  comparableDateWindowDays: number;
  comparisonAvailable: boolean;
  comparableMandiCount: number;
  unavailableReason?: string | null;
  scopeNote: string;
  comparableGroups: ComparableQuoteGroup[];
  observations: LivePriceObservation[];
  refreshStatus: RefreshStatusSummary;
}

export interface CostAssumptions {
  distanceBasis: string;
  distanceNote: string;
  transportRatePerQuintalPerKm: number;
  transportRateSource: string;
  otherCostPerQuintal: number;
  otherCostSource: string;
  unit: string;
}

export interface MarketNetOption {
  rank: number;
  mandiId: string;
  mandiName: string;
  districtId: string;
  stateId: string;
  latitude?: number | null;
  longitude?: number | null;
  providerMarketName?: string | null;
  providerMarketId?: string | null;
  distanceKm: number;
  distanceBasis: string;
  variety?: string | null;
  grade?: string | null;
  unit: string;
  reportedDate: string;
  ageDays: number;
  freshness: LiveQuoteFreshness;
  priceClassification: DataClassification;
  source: string;
  modalPrice: number;
  minPrice?: number | null;
  maxPrice?: number | null;
  estimatedGrossValue: number;
  transportCostPerQuintal: number;
  estimatedTransportCost: number;
  explicitOtherCost: number;
  totalEstimatedCost: number;
  estimatedNetProceeds: number;
  netGainVsClosest?: number | null;
  isBestSupported: boolean;
  isClosestComparable: boolean;
  weatherImpact?: WeatherSignal | null;
}

export interface TimingAdviceStatus {
  supported: boolean;
  status: string;
  basis: string;
  blocker?: string | null;
}

export interface LiveMarketDecision {
  decisionSupported: boolean;
  recommendationType: string;
  basedOnDatedCache: boolean;
  comparableGroupKey?: string | null;
  commodityName: string;
  variety?: string | null;
  grade?: string | null;
  unit?: string | null;
  unitBasis?: string | null;
  reportedDateWindow?: string | null;
  quantityQuintals: number;
  bestMarket?: MarketNetOption | null;
  closestComparableMarket?: MarketNetOption | null;
  rankedOptions: MarketNetOption[];
  costAssumptions: CostAssumptions;
  timingAdvice: TimingAdviceStatus;
  weatherCaution?: string | null;
  assumptionsAndLimitations: string[];
  unavailableReason?: string | null;
}

export interface AnalysisResult {
  demoMode?: boolean;
  commodity: Commodity;
  farmerContext: FarmerContext;
  search: SearchMetadata;
  localMandi?: Mandi;
  forecast: ForecastOutput | null;
  weather: WeatherSignal;
  riskSummary: RiskSummary;
  nearbyMandis: CandidateMandi[];
  dataProvenance: DataProvenance;
  decision: DecisionOutput;
  livePriceComparison?: LivePriceComparison | null;
  liveMarketDecision?: LiveMarketDecision | null;
}

export interface AnalysisRequest {
  stateId: string;
  districtId: string;
  latitude: number;
  longitude: number;
  commodityId: string;
  quantityQuintals: number;
  radiusKm: number;
  transportRatePerQuintalPerKm?: number;
  otherCostPerQuintal?: number;
  demoMode?: boolean;
}

export interface ErrorDetail {
  code: string;
  message: string;
}

export interface APIEnvelope<T> {
  success: boolean;
  data: T | null;
  error: ErrorDetail | null;
}
