/**
 * Dashboard & Analysis Flow UI Verification Test.
 *
 * Usage:
 *   npm test                     (runs standalone fixture assertions on real components)
 *   node tests/dashboardOutage.test.mjs --stdin-json
 *                                (reads `{ outageResult, liveResult, demoResult }` from stdin)
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');

function buildStandaloneFixtures() {
  const baseWeather = {
    status: 'ACTIVE',
    impactLevel: 'HIGH',
    classification: 'SEEDED',
    sourceLabel: 'Deterministic seeded severe weather scenario for judge demo',
    events: [
      {
        eventType: 'HEAVY_RAIN_AND_WATERLOGGING',
        severity: 'HIGH',
        classification: 'SEEDED',
        sourceLabel: 'Deterministic seeded severe weather scenario for judge demo',
      },
    ],
  };

  const baseCommodity = {
    commodityId: 'onion',
    commodityName: 'Onion',
    commodityCategory: 'Vegetable',
    perishabilityClass: 'MODERATELY_PERISHABLE',
    cropGroup: 'PERISHABLE',
    unit: 'quintal',
    active: true,
  };

  const baseFarmer = {
    stateId: 'maharashtra',
    districtId: 'pune',
    latitude: 18.5204,
    longitude: 73.8567,
    quantityQuintals: 25,
    radiusKm: 100,
  };

  const outageResult = {
    demoMode: false,
    commodity: baseCommodity,
    farmerContext: baseFarmer,
    search: {
      candidateCount: 0,
      searchStatus: 'LIVE_PRICES_UNAVAILABLE',
      crossBoundaryCandidatesIncluded: false,
    },
    localMandi: null,
    forecast: null,
    weather: baseWeather,
    riskSummary: {
      overallRiskScore: 55,
      riskLevel: 'HIGH',
      dataCompleteness: 0,
      riskFactors: ['High weather risk', 'Live market price baseline unavailable'],
    },
    nearbyMandis: [],
    dataProvenance: {
      coverage: {
        supportedStates: ['Rajasthan', 'Gujarat', 'Maharashtra'],
        activeCommodity: 'Onion',
        radiusKm: 100,
        eligibleMandisInRadius: 3,
        candidatesFound: 0,
        analysisMode: 'LIVE',
        livePriceComparisonAvailable: false,
        liveComparableMandis: 0,
      },
      buyerDataClassification: 'UNAVAILABLE',
    },
    decision: {
      baseDecision: 'UNAVAILABLE',
      finalRecommendation: 'UNAVAILABLE',
      riskOverrideApplied: false,
      recommendedMandi: null,
      reasonCodes: ['LIVE_PRICES_UNAVAILABLE', 'FEED_REFRESH_FAILED'],
      humanReadableReason:
        'Sell-or-wait recommendation and take-home estimates are unavailable because no verified live AGMARKNET prices are cached for nearby Onion markets.',
      decisionConfidence: 0,
    },
    livePriceComparison: {
      title: 'Reported Mandi Price Comparison',
      commodityId: 'onion',
      commodityName: 'Onion',
      quantityQuintals: 25,
      freshnessRuleCurrentMaxAgeDays: 1,
      comparableDateWindowDays: 0,
      comparisonAvailable: false,
      comparableMandiCount: 0,
      unavailableReason:
        'Comparison unavailable: the latest AGMARKNET refresh failed/timed out and no previously cached real quotes exist for nearby mandis. Seeded demo prices are excluded.',
      scopeNote:
        'Reported spot price comparison from verified market observations only.',
      comparableGroups: [],
      observations: [
        {
          mandiId: 'mandi_pune_gultekdi',
          mandiName: 'APMC Pune (Gultekdi)',
          districtId: 'pune',
          stateId: 'maharashtra',
          distanceKm: 2.7,
          handlesCommodity: true,
          commodityId: 'onion',
          commodityName: 'Onion',
          freshness: 'UNAVAILABLE',
          classification: 'UNAVAILABLE',
          statusReason: 'Latest feed refresh failed and no prior real quote is cached.',
        },
        {
          mandiId: 'mandi_pune_pimpri',
          mandiName: 'APMC Pimpri Sub-Market, Pune',
          districtId: 'pune',
          stateId: 'maharashtra',
          distanceKm: 13.0,
          handlesCommodity: true,
          commodityId: 'onion',
          commodityName: 'Onion',
          freshness: 'UNAVAILABLE',
          classification: 'UNAVAILABLE',
          statusReason: 'Latest feed refresh failed and no prior real quote is cached.',
        },
      ],
      refreshStatus: {
        status: 'FAILED',
        lastAttemptAt: '2026-12-06T08:15:00+00:00',
        errorMessage: 'Simulated AGMARKNET timeout',
      },
    },
  };

  const liveForecast = {
    commodityId: 'onion',
    mandiId: 'mandi_pune_pimpri',
    currentPrice: 3100,
    forecast1Day: 3120,
    forecast3Day: 3150,
    forecast7Day: 3200,
    expectedPeakPrice: 3220,
    peakDay: 5,
    peakAlert: false,
    forecastConfidence: 0.78,
    modelType: 'LIVE',
    forecastScope: 'DIRECT_MODEL',
    historyWindowDays: 60,
    historyClassification: 'SYNTHETIC',
    historySourceLabel: 'Synthetic training baseline',
    dailyForecast: [
      { dayOffset: 1, forecastDate: '2026-12-07', predictedPrice: 3120 },
      { dayOffset: 2, forecastDate: '2026-12-08', predictedPrice: 3140 },
    ],
  };

  const baseLiveObsPimpri = {
    mandiId: 'mandi_pune_pimpri',
    mandiName: 'APMC Pimpri Sub-Market, Pune',
    districtId: 'pune',
    stateId: 'maharashtra',
    distanceKm: 13.0,
    providerMarketName: 'Pune(Pimpri)',
    providerMarketId: '2148',
    handlesCommodity: true,
    commodityId: 'onion',
    commodityName: 'Onion',
    variety: 'Local',
    grade: 'Local',
    minPrice: 2400,
    modalPrice: 3100,
    maxPrice: 3800,
    unit: 'INR/quintal',
    estimatedGrossSaleValue: 77500,
    reportedDate: '2026-12-06',
    ageDays: 0,
    freshness: 'CURRENT',
    classification: 'REAL',
    source: 'AGMARKNET / data.gov.in',
    statusReason: 'Current quote',
  };

  const baseLiveObsGultekdi = {
    mandiId: 'mandi_pune_gultekdi',
    mandiName: 'APMC Pune (Gultekdi)',
    districtId: 'pune',
    stateId: 'maharashtra',
    distanceKm: 2.7,
    providerMarketName: 'APMC Pune',
    providerMarketId: '164',
    handlesCommodity: true,
    commodityId: 'onion',
    commodityName: 'Onion',
    variety: 'Local',
    grade: 'Local',
    minPrice: 1000,
    modalPrice: 2800,
    maxPrice: 4600,
    unit: 'INR/quintal',
    estimatedGrossSaleValue: 70000,
    reportedDate: '2026-12-06',
    ageDays: 0,
    freshness: 'CURRENT',
    classification: 'REAL',
    source: 'AGMARKNET / data.gov.in',
    statusReason: 'Current quote',
  };

  const oneStaleResult = {
    ...outageResult,
    search: { candidateCount: 0, searchStatus: 'LIVE_QUOTES_ONLY', crossBoundaryCandidatesIncluded: false },
    livePriceComparison: {
      ...outageResult.livePriceComparison,
      comparisonAvailable: false,
      comparableMandiCount: 1,
      unavailableReason: 'Comparison unavailable: only 1 verified quote is available.',
      comparableGroups: [],
      observations: [
        {
          ...baseLiveObsGultekdi,
          reportedDate: '2026-12-02',
          ageDays: 4,
          freshness: 'DATED_LAST_KNOWN',
          classification: 'CACHED_REAL',
          statusReason: 'Dated last-known quote preserved from 2026-12-02 (4 days old).',
        },
      ],
    },
  };

  const oneCurrentResult = {
    ...outageResult,
    search: { candidateCount: 0, searchStatus: 'LIVE_QUOTES_ONLY', crossBoundaryCandidatesIncluded: false },
    livePriceComparison: {
      ...outageResult.livePriceComparison,
      comparisonAvailable: false,
      comparableMandiCount: 1,
      unavailableReason: 'Comparison unavailable: only 1 verified quote is available.',
      refreshStatus: { status: 'SUCCESS' },
      comparableGroups: [],
      observations: [baseLiveObsPimpri],
    },
  };

  const liveResult = {
    ...outageResult,
    search: { candidateCount: 2, searchStatus: 'LIVE_SUPPORTED_DECISION', crossBoundaryCandidatesIncluded: false },
    decision: {
      baseDecision: 'TRAVEL',
      finalRecommendation: 'SELL_AT_RECOMMENDED_MANDI',
      riskOverrideApplied: false,
      recommendedMandi: {
        mandiId: 'mandi_pune_pimpri',
        mandiName: 'APMC Pimpri Sub-Market, Pune',
        stateId: 'maharashtra',
        districtId: 'pune',
        latitude: 18.6239,
        longitude: 73.8005,
        active: true,
        locationClassification: 'REAL',
      },
      reasonCodes: ['BEST_SUPPORTED_MARKET_NOW', 'COMPARABLE_REAL_QUOTES', 'TIMING_FORECAST_UNAVAILABLE'],
      humanReadableReason:
        'Best supported market now among 2 comparable Onion (Local / Local) markets using reported quotes on 2026-12-06: APMC Pimpri Sub-Market, Pune at ₹3,100/quintal.',
      decisionConfidence: 0,
    },
    livePriceComparison: {
      ...outageResult.livePriceComparison,
      comparisonAvailable: true,
      comparableMandiCount: 2,
      unavailableReason: null,
      refreshStatus: { status: 'SUCCESS' },
      comparableGroups: [
        {
          groupKey: 'onion|local|local|INR/QUINTAL|2026-12-06',
          commodityName: 'Onion',
          variety: 'Local',
          grade: 'Local',
          unit: 'INR/quintal',
          reportedDateWindow: '2026-12-06',
          comparableMandiCount: 2,
          comparisonAvailable: true,
          quotes: [baseLiveObsGultekdi, baseLiveObsPimpri],
        },
      ],
      observations: [baseLiveObsGultekdi, baseLiveObsPimpri],
    },
    liveMarketDecision: {
      decisionSupported: true,
      recommendationType: 'BEST_SUPPORTED_MARKET_NOW',
      basedOnDatedCache: false,
      comparableGroupKey: 'onion|local|local|INR/QUINTAL|2026-12-06',
      commodityName: 'Onion',
      variety: 'Local',
      grade: 'Local',
      unit: 'INR/quintal',
      reportedDateWindow: '2026-12-06',
      quantityQuintals: 25,
      bestMarket: {
        rank: 1,
        mandiId: 'mandi_pune_pimpri',
        mandiName: 'APMC Pimpri Sub-Market, Pune',
        districtId: 'pune',
        stateId: 'maharashtra',
        distanceKm: 13.0,
        distanceBasis: 'STRAIGHT_LINE_HAVERSINE',
        variety: 'Local',
        grade: 'Local',
        unit: 'INR/quintal',
        reportedDate: '2026-12-06',
        ageDays: 0,
        freshness: 'CURRENT',
        priceClassification: 'REAL',
        source: 'AGMARKNET / data.gov.in',
        modalPrice: 3100,
        estimatedGrossValue: 77500,
        transportCostPerQuintal: 32.5,
        estimatedTransportCost: 812.5,
        explicitOtherCost: 0,
        totalEstimatedCost: 812.5,
        estimatedNetProceeds: 76687.5,
        netGainVsClosest: 6856.25,
        isBestSupported: true,
        isClosestComparable: false,
      },
      closestComparableMarket: {
        rank: 2,
        mandiId: 'mandi_pune_gultekdi',
        mandiName: 'APMC Pune (Gultekdi)',
        districtId: 'pune',
        stateId: 'maharashtra',
        distanceKm: 2.7,
        distanceBasis: 'STRAIGHT_LINE_HAVERSINE',
        variety: 'Local',
        grade: 'Local',
        unit: 'INR/quintal',
        reportedDate: '2026-12-06',
        ageDays: 0,
        freshness: 'CURRENT',
        priceClassification: 'REAL',
        source: 'AGMARKNET / data.gov.in',
        modalPrice: 2800,
        estimatedGrossValue: 70000,
        transportCostPerQuintal: 6.75,
        estimatedTransportCost: 168.75,
        explicitOtherCost: 0,
        totalEstimatedCost: 168.75,
        estimatedNetProceeds: 69831.25,
        netGainVsClosest: 0,
        isBestSupported: false,
        isClosestComparable: true,
      },
      rankedOptions: [
        {
          rank: 1,
          mandiId: 'mandi_pune_pimpri',
          mandiName: 'APMC Pimpri Sub-Market, Pune',
          districtId: 'pune',
          stateId: 'maharashtra',
          distanceKm: 13.0,
          distanceBasis: 'STRAIGHT_LINE_HAVERSINE',
          variety: 'Local',
          grade: 'Local',
          unit: 'INR/quintal',
          reportedDate: '2026-12-06',
          ageDays: 0,
          freshness: 'CURRENT',
          priceClassification: 'REAL',
          source: 'AGMARKNET / data.gov.in',
          modalPrice: 3100,
          estimatedGrossValue: 77500,
          transportCostPerQuintal: 32.5,
          estimatedTransportCost: 812.5,
          explicitOtherCost: 0,
          totalEstimatedCost: 812.5,
          estimatedNetProceeds: 76687.5,
          netGainVsClosest: 6856.25,
          isBestSupported: true,
          isClosestComparable: false,
        },
        {
          rank: 2,
          mandiId: 'mandi_pune_gultekdi',
          mandiName: 'APMC Pune (Gultekdi)',
          districtId: 'pune',
          stateId: 'maharashtra',
          distanceKm: 2.7,
          distanceBasis: 'STRAIGHT_LINE_HAVERSINE',
          variety: 'Local',
          grade: 'Local',
          unit: 'INR/quintal',
          reportedDate: '2026-12-06',
          ageDays: 0,
          freshness: 'CURRENT',
          priceClassification: 'REAL',
          source: 'AGMARKNET / data.gov.in',
          modalPrice: 2800,
          estimatedGrossValue: 70000,
          transportCostPerQuintal: 6.75,
          estimatedTransportCost: 168.75,
          explicitOtherCost: 0,
          totalEstimatedCost: 168.75,
          estimatedNetProceeds: 69831.25,
          netGainVsClosest: 0,
          isBestSupported: false,
          isClosestComparable: true,
        },
      ],
      costAssumptions: {
        distanceBasis: 'STRAIGHT_LINE_HAVERSINE',
        distanceNote: 'Distances use straight-line Haversine coordinates.',
        transportRatePerQuintalPerKm: 2.5,
        transportRateSource: 'DEFAULT_ASSUMPTION',
        otherCostPerQuintal: 0,
        otherCostSource: 'NONE_ASSUMED',
        unit: 'INR/quintal',
      },
      timingAdvice: {
        supported: false,
        status: 'UNAVAILABLE',
        basis: 'Current comparable spot quotes only; sell-now vs wait timing advice is withheld.',
        blocker: 'No validated historical series.',
      },
      assumptionsAndLimitations: ['Distances use straight-line Haversine coordinates.'],
    },
  };

  const demoResult = {
    ...outageResult,
    demoMode: true,
    search: { candidateCount: 1, searchStatus: 'OK', crossBoundaryCandidatesIncluded: false },
    forecast: liveForecast,
    riskSummary: { ...outageResult.riskSummary, dataCompleteness: 1.0 },
    nearbyMandis: [
      {
        rank: 1,
        mandi: {
          mandiId: 'mandi_pune_pimpri',
          mandiName: 'APMC Pimpri Sub-Market, Pune',
          stateId: 'maharashtra',
          districtId: 'pune',
          latitude: 18.6239,
          longitude: 73.8005,
          active: true,
          locationClassification: 'REAL',
        },
        distanceKm: 13.0,
        commodityAvailable: true,
        currentPrice: 3100,
        forecast: liveForecast,
        transportCostPerQuintal: 32.5,
        totalTransportCost: 812.5,
        expectedRevenue: 80000,
        netReturn: 79187.5,
        riskScore: 55,
        riskLevel: 'HIGH',
        riskAdjustedReturn: 70476.88,
        buyerSignal: {
          activeBuyerCount: 3,
          demandLevel: 'MEDIUM',
          offerStrength: 73,
          reliability: 80,
          buyerSignalScore: 68.2,
          classification: 'SYNTHETIC',
          sourceLabel: 'Synthetic demo dataset',
        },
        weatherImpact: baseWeather,
        rankingBreakdown: {
          normalizedRiskAdjustedReturn: 100,
          buyerSignalScore: 68.2,
          dataQualityScore: 90,
          topFactors: ['High risk-adjusted net return'],
          rankingScore: 92.6,
        },
        rankingScore: 92.6,
        dataClassification: { price: 'SEEDED', forecast: 'LIVE', buyers: 'SYNTHETIC', weather: 'SEEDED' },
      },
    ],
    decision: {
      baseDecision: 'HOLD',
      finalRecommendation: 'SELL_EARLY_DUE_TO_RISK',
      riskOverrideApplied: true,
      recommendedMandi: {
        mandiId: 'mandi_pune_pimpri',
        mandiName: 'APMC Pimpri Sub-Market, Pune',
        stateId: 'maharashtra',
        districtId: 'pune',
        latitude: 18.6239,
        longitude: 73.8005,
        active: true,
        locationClassification: 'REAL',
      },
      reasonCodes: ['WEATHER_RISK_HIGH', 'RISK_OVERRIDE_SELL_EARLY'],
      humanReadableReason: 'Holding Onion is overridden due to active severe weather alerts.',
      decisionConfidence: 0.88,
    },
    livePriceComparison: outageResult.livePriceComparison,
  };

  return { outageResult, oneStaleResult, oneCurrentResult, liveResult, demoResult };
}

const LEGACY_CARD_MARKERS = [
  'Your Best Decision',
  'Expected Net Return (Take-Home)',
  'Expected Price Trend (Day 1 → Day 7 Horizon)',
  '7-Day Price Forecast',
  'Best Markets Near You',
  'Confidence of Our Analysis',
  'Analysis Confidence:',
  'Why We Recommend This',
  'Sell Early at',
  'Hold Onion for Expected Peak Price',
  'Recommended #1',
  'Best Day:',
  '₹2,350',
  'Legacy Demo Mode Active',
];

function assertNoLegacyCards(html, label, expectSupportedDecision = false) {
  const expectedBoundaryMarker = expectSupportedDecision
    ? 'Evidence-Backed Market Comparison Active (Timing Forecasts Withheld)'
    : 'Reported Spot-Price Mode Active (Recommendation Pipeline Disabled)';
  assert(
    html.includes(expectedBoundaryMarker),
    `${label}: missing live-mode boundary notice`
  );
  for (const forbidden of LEGACY_CARD_MARKERS) {
    assert(!html.includes(forbidden), `${label}: leaked legacy card/marker: ${forbidden}`);
  }
}

function assertOutageDashboard(html) {
  for (const required of [
    'Reported Mandi Price Comparison',
    'New mandi prices are temporarily unavailable. Please try again later.',
    'No Reported Quote',
    'APMC Pune (Gultekdi)',
  ]) {
    assert(html.includes(required), `Outage dashboard missing required text: ${required}`);
  }
  assert(!html.includes('Simulated AGMARKNET timeout'), 'Outage dashboard exposed the refresh error');
  assertNoLegacyCards(html, 'Empty cache dashboard');
}

function assertOneStaleDashboard(html) {
  for (const required of [
    'Reported Mandi Price Comparison',
    'Last Known (Dated)',
    '4d old',
    '2026-12-02',
    'Estimated Gross Sale Value',
    '₹2,800',
    'AGMARKNET / data.gov.in',
  ]) {
    assert(html.includes(required), `One-stale dashboard missing required text: ${required}`);
  }
  assertNoLegacyCards(html, 'One-stale dashboard');
}

function assertOneCurrentDashboard(html) {
  for (const required of [
    'Reported Mandi Price Comparison',
    'Current Quote',
    '2026-12-06',
    'Estimated Gross Sale Value',
    '₹3,100',
    'APMC Pimpri Sub-Market, Pune',
    'AGMARKNET / data.gov.in',
  ]) {
    assert(html.includes(required), `One-current dashboard missing required text: ${required}`);
  }
  assertNoLegacyCards(html, 'One-current dashboard');
}

function assertLiveDashboard(html) {
  for (const required of [
    'Reported Mandi Price Comparison',
    'Best Supported Market Comparison',
    'BEST SUPPORTED MARKET NOW',
    'Sell at APMC Pimpri Sub-Market, Pune',
    'Timing: Hold/Wait Withheld',
    '₹/quintal',
    'Estimated Gross Sale Value',
    'Current Quote',
    '₹2,800',
    '₹3,100',
    'APMC Pune (Gultekdi)',
    'APMC Pimpri Sub-Market, Pune',
    '2026-12-06',
    'AGMARKNET / data.gov.in',
    'data-region="maharashtra"',
  ]) {
    assert(html.includes(required), `Two-comparable dashboard missing required text: ${required}`);
  }
  assertNoLegacyCards(html, 'Two-comparable live dashboard', true);
}

function assertDemoDashboard(html) {
  for (const required of [
    'Legacy Demo Mode Active (Not Live Market Quotes)',
    'Reported Mandi Price Comparison',
    'Expected Price Trend (Day 1 → Day 7 Horizon)',
    'Best Markets Near You',
    'Why We Recommend This',
  ]) {
    assert(html.includes(required), `Demo dashboard missing expected section: ${required}`);
  }
}

const fileFlagIdx = process.argv.indexOf('--json-file');
const threeStatesFlagIdx = process.argv.indexOf('--three-states-json');
const useStdin = process.argv.includes('--stdin-json');

async function loadPayloads() {
  if (threeStatesFlagIdx !== -1 && process.argv[threeStatesFlagIdx + 1]) {
    return {
      mode: 'three-states',
      threeStates: JSON.parse(fs.readFileSync(process.argv[threeStatesFlagIdx + 1], 'utf8')),
    };
  }
  if (fileFlagIdx !== -1 && process.argv[fileFlagIdx + 1]) {
    return JSON.parse(fs.readFileSync(process.argv[fileFlagIdx + 1], 'utf8'));
  }
  if (useStdin) {
    const chunks = [];
    for await (const chunk of process.stdin) {
      chunks.push(chunk);
    }
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  }
  return buildStandaloneFixtures();
}

const payloads = await loadPayloads();

const server = await createServer({
  root: frontendRoot,
  server: { middlewareMode: true },
  appType: 'custom',
  logLevel: 'silent',
});

try {
  const { LanguageProvider } = await server.ssrLoadModule('/src/i18n/LanguageContext.tsx');
  const { ResultsDashboardPage } = await server.ssrLoadModule('/src/pages/ResultsDashboardPage.tsx');
  const { AnalysisFormPage } = await server.ssrLoadModule('/src/pages/AnalysisFormPage.tsx');

  const renderPage = (Component, props) =>
    renderToStaticMarkup(
      React.createElement(LanguageProvider, null, React.createElement(Component, props))
    );

  if (payloads.mode === 'three-states') {
    for (const [key, region, expectedMandi] of [
      ['mh', 'maharashtra', 'APMC Pimpri Sub-Market, Pune'],
      ['gj', 'gujarat', 'APMC Dholka'],
      ['rj', 'rajasthan', 'APMC Bundi'],
    ]) {
      const html = renderPage(ResultsDashboardPage, {
        result: payloads.threeStates[key],
        onModifySearch: () => {},
      });
      assert(html.includes(`data-region="${region}"`), `Missing region ${region}`);
      assert(html.includes('BEST SUPPORTED MARKET NOW'), `Missing decision hero tag for ${region}`);
      assert(html.includes(expectedMandi), `Missing recommended mandi ${expectedMandi}`);
      assert(html.includes('Timing: Hold/Wait Withheld'), `Missing timing withheld label for ${region}`);
      assert(!html.includes('Analysis Confidence:'), `Arbitrary confidence leaked for ${region}`);
      assert(!html.includes('Legacy Demo Mode Active'), `Demo banner leaked for ${region}`);
    }
    console.log('THREE-STATE SSR DECISION TESTS PASSED');
    process.exitCode = 0;
  } else {

  // 1. Default form must render Demo Mode opt-in toggle UNCHECKED and other cost input
  const formHtml = renderPage(AnalysisFormPage, { onAnalysisComplete: () => {} });
  assert(formHtml.includes('id="demo-mode-toggle"'), 'Form missing #demo-mode-toggle');
  assert(formHtml.includes('id="other-cost-input"'), 'Form missing #other-cost-input');
  assert(
    !formHtml.includes('id="demo-mode-toggle" checked=""'),
    'Demo mode toggle must default to unchecked'
  );
  assert(!formHtml.includes('Risk Override'), 'Normal-mode form selector must not advertise Risk Override');
  assert(!formHtml.includes('Standard Hold'), 'Normal-mode form selector must not advertise Standard Hold');
  assert(formHtml.includes('Live Spot Compare'), 'Normal-mode form selector missing Live Spot Compare badge');
  assert(formHtml.includes('Grain Cluster'), 'Normal-mode form selector missing Grain Cluster badge');

  // 2. Empty cache (outage) -> Reported comparison unavailable, zero legacy cards
  const outageHtml = renderPage(ResultsDashboardPage, {
    result: payloads.outageResult,
    onModifySearch: () => {},
  });
  assertOutageDashboard(outageHtml);

  // 3. One stale quote -> Dated last-known quote + unavailable comparison, zero legacy cards
  if (payloads.oneStaleResult) {
    const staleHtml = renderPage(ResultsDashboardPage, {
      result: payloads.oneStaleResult,
      onModifySearch: () => {},
    });
    assertOneStaleDashboard(staleHtml);
  }

  // 4. One current quote -> Current quote + unavailable comparison, zero legacy cards
  if (payloads.oneCurrentResult) {
    const singleCurrentHtml = renderPage(ResultsDashboardPage, {
      result: payloads.oneCurrentResult,
      onModifySearch: () => {},
    });
    assertOneCurrentDashboard(singleCurrentHtml);
  }

  // 5. Two+ comparable current quotes -> Price comparison visible, zero legacy decision cards
  const liveHtml = renderPage(ResultsDashboardPage, {
    result: payloads.liveResult,
    onModifySearch: () => {},
  });
  assertLiveDashboard(liveHtml);

  // 6. Explicit demoMode: true -> Legacy decision cards active beneath explicit Demo banner
  const demoHtml = renderPage(ResultsDashboardPage, {
    result: payloads.demoResult,
    onModifySearch: () => {},
  });
  assertDemoDashboard(demoHtml);

  // 7. Live Open-Meteo weather telemetry renders independently in Normal Mode
  const liveWithOpenMeteo = {
    ...payloads.liveResult,
    weather: {
      status: 'ACTIVE',
      impactLevel: 'LOW',
      events: [],
      classification: 'REAL',
      sourceLabel: 'Open-Meteo Live Forecast API',
      temperatureC: 29.4,
      tempMaxC: 31.0,
      tempMinC: 18.2,
      weatherCode: 0,
      conditionLabel: 'Clear Sky',
      humidityPercent: 34,
      windSpeedKmh: 6.5,
      precipitationMm: 0,
      observedAt: '2026-12-08T01:00',
      isDay: true,
    },
  };
  const liveWeatherHtml = renderPage(ResultsDashboardPage, {
    result: liveWithOpenMeteo,
    onModifySearch: () => {},
  });
  assert(liveWeatherHtml.includes('29°'), 'Normal mode should display live Open-Meteo temperature');
  assert(
    liveWeatherHtml.includes('Observed: 2026-12-08T01:00'),
    'Weather card should display observedAt timestamp when telemetry is present'
  );
  assert(
    liveWeatherHtml.includes('Point forecast only (not precipitation radar)'),
    'Weather card should clarify Open-Meteo telemetry is point forecast, not live radar'
  );
  assert(
    liveWeatherHtml.includes('Open-Meteo Live Forecast'),
    'Normal mode should display Open-Meteo provenance'
  );
  assert(
    liveWeatherHtml.includes('data-weather="sunny"'),
    'Regional hero should reflect live Open-Meteo sunny weather'
  );
  assert(
    liveWeatherHtml.includes('CLEAR POINT WEATHER'),
    'Weather card should display CLEAR POINT WEATHER badge'
  );
  assert(
    liveWeatherHtml.includes('cannot verify road conditions'),
    'Weather card should explain local weather cannot verify road conditions'
  );
  assert(
    !liveWeatherHtml.includes('Safe road transit'),
    'Weather card must not claim Safe road transit from point Open-Meteo data'
  );
  assert(
    !liveWeatherHtml.includes('Regional weather radar'),
    'Weather card must not claim Regional weather radar'
  );
  assertNoLegacyCards(liveWeatherHtml, 'Live weather normal dashboard', true);

  // 8. Explicit UNAVAILABLE weather renders neutral visual state without fabricating sunny/cloudy risk
  const unavailableWeatherResult = {
    ...payloads.liveResult,
    weather: {
      status: 'UNAVAILABLE',
      impactLevel: 'UNAVAILABLE',
      events: [],
      classification: 'UNAVAILABLE',
      sourceLabel: 'Open-Meteo Live Forecast API (Unavailable)',
    },
  };
  const unavailableWeatherHtml = renderPage(ResultsDashboardPage, {
    result: unavailableWeatherResult,
    onModifySearch: () => {},
  });
  assert(
    unavailableWeatherHtml.includes('data-weather="unavailable"'),
    'Unavailable weather must render neutral data-weather="unavailable" state'
  );
  assert(
    unavailableWeatherHtml.includes('WEATHER UNAVAILABLE'),
    'Weather card must display WEATHER UNAVAILABLE badge'
  );
  assert(
    !unavailableWeatherHtml.includes('CLEAR POINT WEATHER') &&
      !unavailableWeatherHtml.includes('CLEAR TRANSIT CONDITIONS'),
    'Unavailable weather must never claim CLEAR POINT WEATHER or CLEAR TRANSIT CONDITIONS'
  );

  // 9. Hindi language rendering in Normal Mode (including translated units & weather conditions)
  const { LanguageContext } = await server.ssrLoadModule('/src/i18n/context.ts');
  const { hi } = await server.ssrLoadModule('/src/i18n/locales/hi.ts');
  const translators = await server.ssrLoadModule('/src/i18n/translators.ts');
  const hiValue = {
    language: 'hi',
    setLanguage: () => {},
    toggleLanguage: () => {},
    dict: hi,
    t: (keyPath, params) => {
      const parts = keyPath.split('.');
      let val = hi;
      for (const p of parts) val = val?.[p];
      if (typeof val !== 'string') return keyPath;
      return params
        ? Object.entries(params).reduce((acc, [k, v]) => acc.replace(`{${k}}`, String(v)), val)
        : val;
    },
    translateCrop: (c) => translators.translateCrop(c, 'hi'),
    translateCategory: (c) => translators.translateCategory(c, 'hi'),
    translatePerishability: (p) => translators.translatePerishability(p, 'hi'),
    translateRiskLevel: (r) => translators.translateRiskLevel(r, 'hi'),
    translateDemand: (d) => translators.translateDemand(d, 'hi'),
    translateClassification: (c) => translators.translateClassification(c, 'hi'),
    translateState: (s) => translators.translateState(s, 'hi'),
    translateDistrict: (d) => translators.translateDistrict(d, 'hi'),
    translateTopFactor: (f) => translators.translateTopFactor(f, 'hi'),
    getLocalizedDecisionTitle: (...args) => translators.getLocalizedDecisionTitle(...args, 'hi'),
    getLocalizedDecisionReason: (...args) => translators.getLocalizedDecisionReason(...args, 'hi'),
  };
  const hiHtml = renderToStaticMarkup(
    React.createElement(
      LanguageContext.Provider,
      { value: hiValue },
      React.createElement(ResultsDashboardPage, {
        result: { ...liveWithOpenMeteo, weather: unavailableWeatherResult.weather },
        onModifySearch: () => {},
      })
    )
  );
  assert(hiHtml.includes('अभी सर्वोत्तम समर्थित मंडी'), 'Hindi supported-decision tag missing');
  assert(hiHtml.includes('मौसम संकेत अनुपलब्ध'), 'Hindi unavailable weather title missing');
  assert(hiHtml.includes('₹/क्विंटल'), 'Hindi translated unit ₹/क्विंटल missing');
  assert(hiHtml.includes('समय सलाह: रोक/प्रतीक्षा बंद'), 'Hindi timing withheld note missing');

  // 10. Gujarat & Rajasthan regional theme rendering and Dated Cache fallback banner
  const gujaratDatedResult = {
    ...payloads.liveResult,
    farmerContext: { ...payloads.liveResult.farmerContext, stateId: 'gujarat', districtId: 'ahmedabad' },
    liveMarketDecision: {
      ...payloads.liveResult.liveMarketDecision,
      basedOnDatedCache: true,
      reportedDateWindow: '2026-12-05',
    },
  };
  const gjHtml = renderPage(ResultsDashboardPage, {
    result: gujaratDatedResult,
    onModifySearch: () => {},
  });
  assert(gjHtml.includes('data-region="gujarat"'), 'Gujarat regional theme missing');
  assert(gjHtml.includes('DATED CACHE MARKET COMPARISON'), 'Dated cache badge missing');

  const rajasthanResult = {
    ...payloads.liveResult,
    farmerContext: { ...payloads.liveResult.farmerContext, stateId: 'rajasthan', districtId: 'kota' },
  };
  const rjHtml = renderPage(ResultsDashboardPage, {
    result: rajasthanResult,
    onModifySearch: () => {},
  });
  assert(rjHtml.includes('data-region="rajasthan"'), 'Rajasthan regional theme missing');

  const hiLiveWeatherHtml = renderToStaticMarkup(
    React.createElement(
      LanguageContext.Provider,
      { value: hiValue },
      React.createElement(ResultsDashboardPage, {
        result: liveWithOpenMeteo,
        onModifySearch: () => {},
      })
    )
  );
  assert(hiLiveWeatherHtml.includes('साफ़ आसमान'), 'Hindi translated weather condition missing');
  assert(
    hiLiveWeatherHtml.includes('मंडी दूरी एवं शुद्ध लाभ स्कैन'),
    'Hindi spatial proximity scan title missing in Normal Mode'
  );
  assert(
    hiLiveWeatherHtml.includes('सजावटी दूरी स्कैन • लाइव मौसम रडार नहीं'),
    'Hindi decorative vs radar disclosure missing'
  );

  // 11. Nationwide GeographySelector coverage boundary (verified expanded states vs NOT_MAPPED_IN_CATALOG)
  const { GeographySelector } = await server.ssrLoadModule('/src/components/GeographySelector.tsx');
  const { LiveMarketDecisionCard } = await server.ssrLoadModule('/src/components/LiveMarketDecisionCard.tsx');
  const sampleStates = [
    {
      stateId: 'maharashtra',
      stateName: 'Maharashtra',
      active: true,
      sourceClassification: 'REAL',
      districtCount: 7,
      mandiCount: 15,
      liveQuoteCount: 6,
      coverageStatus: 'VERIFIED_MANDI_CATALOG',
    },
    {
      stateId: 'madhya_pradesh',
      stateName: 'Madhya Pradesh',
      active: true,
      sourceClassification: 'REAL',
      districtCount: 3,
      mandiCount: 4,
      liveQuoteCount: 3,
      coverageStatus: 'VERIFIED_MANDI_CATALOG',
    },
    {
      stateId: 'kerala',
      stateName: 'Kerala',
      active: true,
      sourceClassification: 'REAL',
      districtCount: 0,
      mandiCount: 0,
      liveQuoteCount: 0,
      coverageStatus: 'NOT_MAPPED_IN_CATALOG',
    },
  ];
  const mpSelectorHtml = renderPage(GeographySelector, {
    states: sampleStates,
    districts: [
      {
        districtId: 'indore',
        stateId: 'madhya_pradesh',
        districtName: 'Indore',
        active: true,
        sourceClassification: 'REAL',
        mandiCount: 1,
        liveQuoteCount: 1,
        coverageStatus: 'VERIFIED_MANDI_CATALOG',
      },
    ],
    selectedStateId: 'madhya_pradesh',
    selectedDistrictId: 'indore',
    loadingStates: false,
    loadingDistricts: false,
    onSelectState: () => {},
    onSelectDistrict: () => {},
  });
  assert(mpSelectorHtml.includes('Madhya Pradesh (4 verified mandis)'), 'Verified state mandi count label missing');
  assert(mpSelectorHtml.includes('Not yet mapped in app catalog'), 'Catalog unmapped label missing');

  const keralaUnmappedHtml = renderToStaticMarkup(
    React.createElement(
      LanguageContext.Provider,
      { value: hiValue },
      React.createElement(GeographySelector, {
        states: sampleStates,
        districts: [],
        selectedStateId: 'kerala',
        selectedDistrictId: '',
        loadingStates: false,
        loadingDistricts: false,
        onSelectState: () => {},
        onSelectDistrict: () => {},
      })
    )
  );
  assert(
    keralaUnmappedHtml.includes('catalog-unmapped-coverage-banner') &&
      keralaUnmappedHtml.includes('कैटलॉग में मैप नहीं'),
    'Hindi NOT_MAPPED_IN_CATALOG banner missing'
  );

  // 12. Mobile layout, omitted-unit disclosure, negative INR formatting, and limitations rendering
  const negativeDecision = {
    ...payloads.liveResult.liveMarketDecision,
    unitBasis: 'UPSTREAM_OMITTED_CONVENTION',
    bestMarket: {
      ...payloads.liveResult.liveMarketDecision.bestMarket,
      estimatedNetProceeds: -2500,
    },
    rankedOptions: payloads.liveResult.liveMarketDecision.rankedOptions.map((o, idx) =>
      idx === 0 ? { ...o, estimatedNetProceeds: -2500 } : o
    ),
    assumptionsAndLimitations: [
      'Estimated transport and handling costs exceed gross spot sale value at these quotes.',
    ],
  };
  const decisionCardHtml = renderPage(LiveMarketDecisionCard, { decision: negativeDecision });
  assert(decisionCardHtml.includes('sm:hidden'), 'Mobile stacked cards container missing');
  assert(decisionCardHtml.includes('−₹2,500'), 'Proper negative INR sign missing');
  assert(
    decisionCardHtml.includes('Estimated transport and handling costs exceed gross spot sale value'),
    'Rendered assumptionsAndLimitations bullet missing'
  );
  assert(
    decisionCardHtml.includes('Unit Disclosure: Upstream AGMARKNET omitted explicit row units'),
    'Omitted-unit disclosure missing in LiveMarketDecisionCard'
  );

  // 13. Fractional paise consistency across DecisionHeroCard & LiveMarketDecisionCard & WeatherAlert copy
  const fractionalLiveResult = {
    ...payloads.liveResult,
    livePriceComparison: {
      ...payloads.liveResult.livePriceComparison,
      quantityQuintals: 25,
      observations: payloads.liveResult.livePriceComparison.observations.map((obs, idx) =>
        idx === 0 ? { ...obs, modalPrice: 3800, estimatedGrossSaleValue: 95000 } : obs
      ),
      comparableGroups: payloads.liveResult.livePriceComparison.comparableGroups.map((g) => ({
        ...g,
        quotes: g.quotes.map((q, idx) =>
          idx === 0 ? { ...q, modalPrice: 3800, estimatedGrossSaleValue: 95000 } : q
        ),
      })),
    },
    liveMarketDecision: {
      ...payloads.liveResult.liveMarketDecision,
      bestMarket: {
        ...payloads.liveResult.liveMarketDecision.bestMarket,
        modalPrice: 3800,
        estimatedGrossValue: 95000,
        totalEstimatedCost: 792.5,
        estimatedNetProceeds: 94207.5,
      },
      rankedOptions: payloads.liveResult.liveMarketDecision.rankedOptions.map((o, idx) =>
        idx === 0
          ? {
              ...o,
              modalPrice: 3800,
              estimatedGrossValue: 95000,
              totalEstimatedCost: 792.5,
              estimatedNetProceeds: 94207.5,
            }
          : o
      ),
    },
  };
  const fractionalHtml = renderPage(ResultsDashboardPage, {
    result: fractionalLiveResult,
    onModifySearch: () => {},
  });
  assert(
    fractionalHtml.includes('₹94,207.50'),
    'Hero and comparison cards must render exact 2-decimal fractional net proceeds (₹94,207.50)'
  );
  assert(
    fractionalHtml.includes('₹792.50'),
    'Hero subtext and table must render exact 2-decimal fractional transport cost (₹792.50)'
  );
  assert(
    fractionalHtml.includes('₹95,000') && !fractionalHtml.includes('₹95,000.00'),
    'Whole-rupee gross value should omit spurious .00 decimals'
  );
  assert(
    !fractionalHtml.includes('₹793') && !fractionalHtml.includes('₹94,208'),
    'Dashboard must not round ₹792.50 / ₹94,207.50 inconsistently to ₹793 / ₹94,208'
  );

  const { WeatherAlert } = await server.ssrLoadModule('/src/components/WeatherAlert.tsx');
  const weatherAlertHtml = renderPage(WeatherAlert, { weather: liveWithOpenMeteo.weather });
  assert(
    weatherAlertHtml.includes('Clear Point Weather (Origin)'),
    'WeatherAlert must label Clear Point Weather (Origin)'
  );
  assert(
    weatherAlertHtml.includes('Road transit safety is not verified'),
    'WeatherAlert must state road transit safety is not verified'
  );
  assert(
    !weatherAlertHtml.includes('Optimal Weather') && !weatherAlertHtml.includes('transit disruptions'),
    'WeatherAlert must not claim Optimal Weather & Transit or no transit disruptions'
  );

  // 14. Restored Normal Mode Spatial Proximity Scan (`MandiLocationRadarMap`), Timing pill & accessibility
  assert(
    liveWeatherHtml.includes('Market Distance &amp; Net-Return Scan'),
    'Normal Mode must render restored Market Distance & Net-Return Scan panel'
  );
  assert(
    liveWeatherHtml.includes('Decorative Spatial Scan • Not Live Weather Radar'),
    'Spatial scan panel must explicitly state it is decorative and not live weather radar'
  );
  assert(
    liveWeatherHtml.includes('motion-reduce:animate-none'),
    'Spatial scan sweep must respect reduced motion'
  );
  assert(
    liveWeatherHtml.includes('7d Timing: Withheld'),
    'LocationContextBar must show 7d Timing: Withheld in Normal Mode'
  );
  assert(
    !liveWeatherHtml.includes('Best Day:'),
    'LocationContextBar must never render Best Day in Normal Mode'
  );
  assert(
    outageHtml.includes('No quote reported') ||
      outageHtml.includes('No verified markets found within'),
    'Empty/outage dashboard must keep spatial scan honest without fake prices'
  );
  assert(
    formHtml.includes('Ahmedabad Onion') && formHtml.includes('300 km'),
    'Form selector must preserve Preset D Ahmedabad Onion 300 km scenario'
  );

  console.log(
    'FRONTEND DASHBOARD & FORM TESTS PASSED (Empty Cache, One Stale, One Current, Two Comparable, Demo Mode, Live Weather, Unavailable Weather, Hindi, Nationwide Coverage, Mobile/Unit Disclosures, Point Weather, Fractional INR & Spatial Scan).'
  );
  }
} finally {
  await server.close();
}
