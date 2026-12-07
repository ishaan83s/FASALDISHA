/**
 * ResultsDashboardPage Component: Structural Skeleton aligned with Wireframe & Stitch Inspiration.
 * SSOT Reference: 06_FRONTEND_CONTRACT.md, Prompt Section 14 "Results Page Structure".
 */
import React from 'react';
import { AlertTriangle, Shield } from 'lucide-react';
import type { AnalysisResult, WeatherSignal } from '../types';
import { LocationContextBar } from '../components/LocationContextBar';
import { LivePriceComparisonCard } from '../components/LivePriceComparisonCard';
import { LiveMarketDecisionCard } from '../components/LiveMarketDecisionCard';
import { DecisionHeroCard } from '../components/DecisionHeroCard';
import { ForecastTrendChart } from '../components/ForecastTrendChart';
import { MandiRankingList } from '../components/MandiRankingList';
import { MandiLocationRadarMap } from '../components/MandiLocationRadarMap';
import { AnalysisConfidenceCard } from '../components/AnalysisConfidenceCard';
import { WeatherImpactCard } from '../components/WeatherImpactCard';
import { WhyRecommendationDrawer } from '../components/WhyRecommendationDrawer';
import { UNAVAILABLE_WEATHER_FALLBACK, useLiveWeather } from '../hooks/useLiveWeather';
import { useLanguage } from '../i18n';

interface ResultsDashboardPageProps {
  result: AnalysisResult;
  onModifySearch: () => void;
}

export const ResultsDashboardPage: React.FC<ResultsDashboardPageProps> = ({
  result,
  onModifySearch,
}) => {
  const { t } = useLanguage();
  const isDemoMode = Boolean(result.demoMode);
  const topMandi = result.nearbyMandis[0];
  const recommendedMandiId = result.decision.recommendedMandi?.mandiId || topMandi?.mandi.mandiId;

  // Single shared dashboard-level weather state: reuses verified Open-Meteo telemetry
  // from /analysis/run in normal mode, or fetches once in demo mode without affecting demo risk.
  const { liveWeather, isLoading: isLoadingWeather } = useLiveWeather(
    result.farmerContext,
    result.weather
  );

  const sharedLiveWeather: WeatherSignal =
    liveWeather ??
    (result.weather && result.weather.classification !== 'SEEDED'
      ? result.weather
      : UNAVAILABLE_WEATHER_FALLBACK);

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Explicit Demo Mode Banner */}
      {isDemoMode && (
        <div
          role="status"
          className="flex items-start gap-3 p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 text-xs text-amber-950 dark:text-amber-200 shadow-xs"
        >
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold">{t('decisionHero.demoModeBannerTitle')}</p>
            <p className="text-[11px] opacity-90 mt-0.5">{t('decisionHero.demoModeBannerDesc')}</p>
          </div>
        </div>
      )}

      {/* 1. Location / Mandi Context Header */}
      <LocationContextBar result={result} onModifySearch={onModifySearch} />

      {/* Normal Farmer Flow (demoMode=false): Regional Hero Overview + Live Prices + Independent Weather */}
      {!isDemoMode && (
        <>
          <DecisionHeroCard
            decision={result.decision}
            forecast={result.forecast}
            topMandi={topMandi}
            commodityName={result.commodity.commodityName}
            farmerContext={result.farmerContext}
            weather={sharedLiveWeather}
            demoMode={false}
            livePriceComparison={result.livePriceComparison}
            liveMarketDecision={result.liveMarketDecision}
          />

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-8 space-y-5">
              <LiveMarketDecisionCard decision={result.liveMarketDecision} />
              <LivePriceComparisonCard comparison={result.livePriceComparison} />

              <div
                role="status"
                data-testid="live-mode-boundary-notice"
                className="flex items-start gap-3 p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs text-slate-700 dark:text-slate-300"
              >
                <Shield className="w-4 h-4 text-slate-500 dark:text-slate-400 shrink-0 mt-0.5" />
                <div className="space-y-0.5">
                  <p className="font-bold text-slate-900 dark:text-slate-100">
                    {result.liveMarketDecision?.decisionSupported
                      ? t('decisionHero.liveDecisionActiveBoundaryTitle')
                      : t('decisionHero.liveModeBoundaryTitle')}
                  </p>
                  <p className="text-[11px] text-slate-600 dark:text-slate-400 leading-relaxed">
                    {result.liveMarketDecision?.decisionSupported
                      ? t('decisionHero.liveDecisionActiveBoundaryDesc')
                      : t('decisionHero.liveModeBoundaryDesc')}
                  </p>
                </div>
              </div>
            </div>

            <div className="lg:col-span-4 space-y-5">
              <MandiLocationRadarMap
                farmerContext={result.farmerContext}
                liveMarketDecision={result.liveMarketDecision}
                livePriceComparison={result.livePriceComparison}
                recommendedMandiId={result.liveMarketDecision?.bestMarket?.mandiId || recommendedMandiId}
                demoMode={false}
              />

              <WeatherImpactCard
                weather={sharedLiveWeather}
                commodityName={result.commodity.commodityName}
                farmerContext={result.farmerContext}
                sharedLiveWeather={sharedLiveWeather}
                isLoadingWeather={isLoadingWeather}
              />
            </div>
          </div>
        </>
      )}

      {/* Legacy Recommendation Pipeline (Strictly gated behind explicit demoMode=true) */}
      {isDemoMode && (
        <>
          <LivePriceComparisonCard comparison={result.livePriceComparison} />

          {/* 2. Primary Decision & Profit Hero Card (Level 1 & 2: Focal Point) */}
          <DecisionHeroCard
            decision={result.decision}
            forecast={result.forecast}
            topMandi={topMandi}
            commodityName={result.commodity.commodityName}
            farmerContext={result.farmerContext}
            weather={sharedLiveWeather}
            demoMode={true}
            livePriceComparison={result.livePriceComparison}
          />

          {/* 3. Expected Day 1 -> Day 7 Price Trend (Level 3) */}
          <ForecastTrendChart
            forecast={result.forecast}
            commodityName={result.commodity.commodityName}
          />

          {/* 4. Two-Column Layout (Matching Wireframe Structural Skeleton) */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Column (7 cols): Ranked Mandis in Range */}
            <div className="lg:col-span-7 space-y-4">
              <MandiRankingList
                candidates={result.nearbyMandis}
                recommendedMandiId={recommendedMandiId}
                radiusKm={result.farmerContext.radiusKm}
                isCrossBoundary={result.search.crossBoundaryCandidatesIncluded}
                searchStatus={result.search.searchStatus}
                demoMode={result.demoMode}
              />
            </div>

            {/* Right Column (5 cols): Map & Regional Highlights, Confidence, and Weather */}
            <div className="lg:col-span-5 space-y-5">
              {/* Visual Location & Radar Map (As sketched in top-right of Wireframe) */}
              <MandiLocationRadarMap
                farmerContext={result.farmerContext}
                candidates={result.nearbyMandis}
                recommendedMandiId={recommendedMandiId}
                demoMode={true}
              />

              {/* Confidence of Our Analysis (As sketched in bottom-right of Wireframe) */}
              <AnalysisConfidenceCard
                decision={result.decision}
                riskSummary={result.riskSummary}
                forecast={result.forecast}
                search={result.search}
              />

              {/* Contextual Weather Impact */}
              <WeatherImpactCard
                weather={sharedLiveWeather}
                commodityName={result.commodity.commodityName}
                farmerContext={result.farmerContext}
                sharedLiveWeather={sharedLiveWeather}
                isLoadingWeather={isLoadingWeather}
              />
            </div>
          </div>

          {/* 5. Level 6: Why This Recommendation? (Judge Proof & Audit Trail) */}
          <div className="pt-2">
            <WhyRecommendationDrawer result={result} />
          </div>
        </>
      )}
    </div>
  );
};
