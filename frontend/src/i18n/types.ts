/**
 * TypeScript Type Definitions for FasalDisha Internationalization (i18n).
 */

export type Language = 'en' | 'hi';

export type TranslationParams = Record<string, string | number>;

export interface TranslationDictionary {
  // Navigation & App Shell
  nav: {
    brandName: string;
    brandHindiSuffix: string;
    aiEngineBadge: string;
    tagline: string;
    newSearch: string;
    toggleTheme: string;
    languageAriaLabel: string;
    switchToEnglish: string;
    switchToHindi: string;
  };

  // Footer
  footer: {
    coreIntelligence: string;
    apmcPricing: string;
    mlForecasting: string;
    weatherOptimization: string;
  };

  // Input Form & Hero
  form: {
    badge: string;
    heroTitle: string;
    heroSubtitle: string;
    step1Title: string;
    step2Title: string;
    step3Title: string;
    step4Title: string;
    harvestQuantityLabel: string;
    harvestQuantityUnit: string;
    customTransportLabel: string;
    customTransportPlaceholder: string;
    otherCostLabel: string;
    otherCostPlaceholder: string;
    radiusLabel: string;
    maxRadiusNote: string;
    kmUnit: string;
    ctaButton: string;
    demoModeLabel: string;
    demoModeDesc: string;
    demoModeBadge: string;
    validations: {
      selectStateDistrictCrop: string;
      quantityPositive: string;
      failedCatalogs: string;
      failedDistricts: string;
      analysisFailed: string;
    };
  };

  // Geography Selector
  geography: {
    stateLabel: string;
    districtLabel: string;
    loadingStates: string;
    selectStatePrompt: string;
    loadingDistricts: string;
    selectDistrictPrompt: string;
    selectStateFirst: string;
    coordinateSearchNote: string;
    verifiedMandisShort: string;
    noMandiCoverageSelect: string;
    noDistrictsMappedPrompt: string;
    districtCoverageSummary: string;
    noMandiCoverageTitle: string;
    noMandiCoverageNotice: string;
  };

  // Location Picker & GPS
  location: {
    authorityCoordsLabel: string;
    useGps: string;
    acquiringGps: string;
    latLabel: string;
    lonLabel: string;
    latPlaceholder: string;
    lonPlaceholder: string;
    sourceGps: string;
    sourcePreset: string;
    sourceManual: string;
    tryPresetScenario: string;
    selectedBadge: string;
    readyBadge: string;
    loadedPrefix: string;
    gpsMatchedNotice: string;
    gpsOutOfBoundsError: string;
    gpsCatalogError: string;
    gpsDeniedError: string;
    gpsNotSupported: string;
    presets: {
      puneOnionTitle: string;
      puneOnionDesc: string;
      puneOnionBadge: string;
      nashikTomatoTitle: string;
      nashikTomatoDesc: string;
      nashikTomatoBadge: string;
      kotaWheatTitle: string;
      kotaWheatDesc: string;
      kotaWheatBadge: string;
      ahmedabadOnionTitle: string;
      ahmedabadOnionDesc: string;
      ahmedabadOnionBadge: string;
    };
  };

  // Commodity Selector & Perishability
  commodity: {
    label: string;
    loadingCatalog: string;
    selectPrompt: string;
    perishability: {
      highlyPerishable: string;
      moderatelyPerishable: string;
      nonPerishable: string;
      standard: string;
      highlyPerishableDesc: string;
      moderatelyPerishableDesc: string;
      nonPerishableDesc: string;
    };
  };

  // Loading Progress Modal
  loading: {
    analyzingTitle: string;
    subtitle: string;
    step1: string;
    step2: string;
    step3: string;
    step4: string;
    step5: string;
    footerNote: string;
  };

  // Results Dashboard - Top Context Bar
  contextBar: {
    changeInputs: string;
    bestDayPill: string;
    timingWithheldPill: string;
    quintals: string;
    kmRadius: string;
  };

  // Decision Hero Card (Level 1 & 2)
  decisionHero: {
    bestDecisionEyebrow: string;
    analysisConfidence: string;
    riskOverrideTag: string;
    recommendedMarketTag: string;
    optimalRoutingTag: string;
    strategicHoldTag: string;
    sellNowTag: string;
    unavailableTag: string;
    unavailableEyebrow: string;
    demoModeBannerTitle: string;
    demoModeBannerDesc: string;
    liveModeBoundaryTitle: string;
    liveModeBoundaryDesc: string;
    riskOverrideNotice: string;
    netReturnLabel: string;
    netReturnSubtext: string;
    bestSellingDay: string;
    dayLabel: string;
    expectedPeakPrice: string;
    targetMandi: string;
    kmAway: string;
    grossTransitFormula: string;
    pauseBackgroundMotion: string;
    playBackgroundMotion: string;
    liveModeTag: string;
    liveModeEyebrow: string;
    liveModeTitle: string;
    liveModeTitleNoDistrict: string;
    liveModeComparableSummary: string;
    liveModeUncomparedSummary: string;
    liveModeNoQuotesSummary: string;
    comparablePriceRangeLabel: string;
    noComparableGroupValue: string;
    liveWeatherCardLabel: string;
    feedFreshnessLabel: string;
    refreshStatusPrefix: string;
    perQuintalUnit: string;
    uncomparedCountNote: string;
    noReportedQuotesNote: string;
    liveDecisionTag: string;
    liveDecisionDatedTag: string;
    liveDecisionEyebrow: string;
    liveDecisionSellAtTitle: string;
    liveDecisionSellLocalTitle: string;
    liveDecisionNetProceedsLabel: string;
    liveDecisionNetSubtext: string;
    liveDecisionBestMarketLabel: string;
    liveDecisionStraightLineSubtext: string;
    liveDecisionTimingWeatherLabel: string;
    liveDecisionTimingWithheld: string;
    liveDecisionActiveBoundaryTitle: string;
    liveDecisionActiveBoundaryDesc: string;
    liveDecisionDatedSummaryNote: string;
  };

  // Forecast Trend Chart (Level 3)
  forecast: {
    title: string;
    subtitle: string;
    peakAlertBadge: string;
    peakExpectedBadge: string;
    steadyTrajectoryBadge: string;
    currentModalLabel: string;
    todayBaseline: string;
    day1Horizon: string;
    day3Horizon: string;
    day1Label: string;
    day3Label: string;
    day3Subtext: string;
    expectedPeakLabel: string;
    dailyTrajectoryHeading: string;
    modelReliability: string;
    dayLabel: string;
    basisPrefix: string;
    modelTypeLive: string;
    modelTypePrecomputed: string;
    sevenDayTitle: string;
    normalTrajectory: string;
    unavailableTitle: string;
    unavailableDesc: string;
  };

  // Mandi Rankings List & Card (Level 4)
  rankings: {
    sectionTitle: string;
    sectionSubtitle: string;
    crossDistrictActive: string;
    emptyTitle: string;
    emptySubtitle: string;
    unavailableSubtitle: string;
    recommendedBadge: string;
    bestChoiceBadge: string;
    kmAway: string;
    expectedNetReturn: string;
    riskAdjustedReturn: string;
    grossTransitBreakdown: string;
    grossTransportBreakdown: string;
    predictedPrice: string;
    currentPrice: string;
    sevenDayHorizon: string;
    buyerDemand: string;
    buyersCount: string;
    routeRisk: string;
    overallRankScore: string;
    whyThisRank: string;
    hideScoreBreakdown: string;
    returnScore70: string;
    buyerScore20: string;
    dataQuality10: string;
    keyDecisionDrivers: string;
    explainScore: string;
    hideScoreMath: string;
    transitCostNote: string;
  };

  // Spatial Proximity Scan Visualizer
  radar: {
    title: string;
    subtitle: string;
    decorativeBadge: string;
    pauseScan: string;
    playScan: string;
    marketsCount: string;
    yourFarm: string;
    bestBadge: string;
    recommendedRouteLegend: string;
    candidateRoutesLegend: string;
    disclaimer: string;
    marketPrice: string;
    transitImpact: string;
    netReturn: string;
    grossValue: string;
    reportedDateLabel: string;
    noQuoteShort: string;
    emptyState: string;
    radialLayoutNote: string;
    topRecommendationBadge: string;
    kmAway: string;
  };

  // Analysis Confidence Card (Level 5)
  confidence: {
    title: string;
    highConfidence: string;
    moderateConfidence: string;
    baselineHeuristic: string;
    compositeScoreDesc: string;
    decisionSignalsTitle: string;
    priceForecastSignal: string;
    modelReliabilitySub: string;
    marketDensitySignal: string;
    apmcCandidatesSub: string;
    weatherRouteSignal: string;
    riskMonitoredSub: string;
    dataQualitySignal: string;
    verifiedSub: string;
  };

  // Weather Impact Card & Alert (Level 7)
  weather: {
    title: string;
    subtitle: string;
    clearBadge: string;
    clearAdvice: string;
    moderateBadge: string;
    moderateAdvice: string;
    highImpactBadge: string;
    highImpactAdvice: string;
    farmerSellingImpact: string;
    activeAdvisory: string;
    sourcePrefix: string;
    unavailableTitle: string;
    unavailableDesc: string;
    unavailableStatusBadge: string;
    severeWeatherRoadAlert: string;
    moderateWeatherCaution: string;
    optimalConditions: string;
    noDisruptions: string;
    heavyRainAlert: string;
    liveSourceLabel: string;
    loadingLive: string;
    observedAtLabel: string;
    pointNotRadarNote: string;
    highLowTemp: string;
    humidityShort: string;
    windShort: string;
    precipShort: string;
    conditions: {
      clearSky: string;
      mainlyClear: string;
      partlyCloudy: string;
      overcast: string;
      fog: string;
      drizzle: string;
      rain: string;
      heavyRain: string;
      snow: string;
      showers: string;
      thunderstorm: string;
    };
  };

  // Why Recommendation Drawer & Reasoning Panel (Level 6)
  audit: {
    drawerTitle: string;
    drawerSubtitle: string;
    viewAuditTrail: string;
    collapseDetails: string;
    hideAuditTrail: string;
    pillar1Title: string;
    pillar1Desc: string;
    pillar1Formula: string;
    netReturnSubscore: string;
    buyerSignalSubscore: string;
    dataQualitySubscore: string;
    compositeFinalScore: string;
    pillar2Title: string;
    pillar2Desc: string;
    pillar2Formula: string;
    activeVerifiedBuyers: string;
    demandCategory: string;
    offerReliabilityIndex: string;
    classification: string;
    pillar3Title: string;
    pillar3Desc: string;
    baseAlgorithmDecision: string;
    riskOverrideTriggered: string;
    overrideYes: string;
    overrideNo: string;
    finalActionableAdvice: string;
    pillar4Title: string;
    pillar4Desc: string;
    modelEngineType: string;
    trainingDataBasis: string;
    dataSourceLabel: string;
    forecastScope: string;
    syntheticBaseline: string;
    seededBaseline: string;
    historicalBaseline: string;
    daySeries: string;
    systemAuditTitle: string;
    systemAuditDesc: string;
    bestLocationProofTitle: string;
    noCandidateInRadius: string;
    buyerIntelligenceTitle: string;
    noActiveBuyers: string;
    weatherSourceTitle: string;
    forcedSafeSelling: string;
    normalHoldSell: string;
    mlProvenanceTitle: string;
    peakPriceLabel: string;
    onDayLabel: string;
    peakAlertActive: string;
    peakAlertOff: string;
  };

  // Risk Panel (Auxiliary)
  riskPanel: {
    title: string;
    overallScore: string;
    activeOverrideNotice: string;
    weatherSignal: string;
    perishabilitySpoilage: string;
    cropClass: string;
    dataCompleteness: string;
    multiFactorSupport: string;
  };

  // Reported Live Spot Price Comparison
  livePrices: {
    sectionTitle: string;
    scopeBadge: string;
    scopeNote: string;
    batchGrossNote: string;
    marketColumn: string;
    varietyGradeColumn: string;
    modalPriceColumn: string;
    rangeUnitColumn: string;
    grossValueColumn: string;
    dateFreshnessColumn: string;
    sourceColumn: string;
    freshCurrent: string;
    freshDatedLastKnown: string;
    freshUnavailable: string;
    comparableGroupHeader: string;
    uncomparedHeader: string;
    missingMandisHeader: string;
    missingMandiActiveNote: string;
    refreshOutageNotice: string;
    rupeesPerQuintal: string;
    noPriceDash: string;
    ageDaysSuffix: string;
    unitOmittedNote: string;
  };

  // Real-Data Best Supported Market Now Decision
  liveDecision: {
    sectionTitle: string;
    sectionBadge: string;
    datedBadge: string;
    datedBannerTitle: string;
    datedBannerDesc: string;
    bestChoiceBadge: string;
    closestBaselineBadge: string;
    marketColumn: string;
    distanceColumn: string;
    modalPriceColumn: string;
    grossColumn: string;
    transportColumn: string;
    otherCostColumn: string;
    netProceedsColumn: string;
    vsClosestColumn: string;
    straightLineSuffix: string;
    gainPrefix: string;
    assumptionsTitle: string;
    distanceAssumptionLabel: string;
    transportAssumptionLabel: string;
    otherCostAssumptionLabel: string;
    timingStatusLabel: string;
    userEnteredTag: string;
    defaultAssumedTag: string;
    noneAssumedTag: string;
    timingUnavailableValue: string;
    weatherCautionPrefix: string;
    unitOmittedNote: string;
  };
}

export type TranslationKeyPath = string;

export interface LanguageContextValue {
  language: Language;
  setLanguage: (lang: Language) => void;
  toggleLanguage: () => void;
  t: (keyPath: string, params?: TranslationParams) => string;
  dict: TranslationDictionary;

  // Domain Helper Functions bound to current language
  translateCrop: (cropName: string) => string;
  translateCategory: (category: string) => string;
  translatePerishability: (pClass: string) => { label: string; desc: string };
  translateRiskLevel: (riskLevel: string) => string;
  translateDemand: (demand: string) => string;
  translateClassification: (classification: string) => string;
  translateState: (stateIdOrName: string) => string;
  translateDistrict: (districtIdOrName: string) => string;
  getLocalizedDecisionTitle: (
    rec: string,
    mandiName: string,
    cropName: string,
    isRiskOverride?: boolean
  ) => string;
  getLocalizedDecisionReason: (
    rec: string,
    rawReason: string,
    mandiName: string,
    cropName: string,
    isRiskOverride?: boolean
  ) => string;
  translateTopFactor: (factor: string) => string;
}
