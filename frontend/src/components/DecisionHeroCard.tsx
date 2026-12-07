/**
 * DecisionHeroCard Component:
 * - Explicit Demo Mode: LEVEL 1 & 2 "What Should I Do?" & Primary Profit Focal Point.
 * - Normal Spot-Price Mode: Regional Animated Overview with Comparable Spot Prices & Live Weather.
 * SSOT Reference: 06_FRONTEND_CONTRACT.md Section 3, Design Reference Wireframe.
 */
import React, { useEffect, useState } from 'react';
import type {
  DecisionOutput,
  CandidateMandi,
  ForecastOutput,
  FarmerContext,
  WeatherSignal,
  LivePriceComparison,
  LiveMarketDecision,
  LiveQuoteFreshness,
} from '../types';
import { useLanguage } from '../i18n';
import { translateWeatherCondition } from '../i18n/translators';
import { RegionalAnimatedBackground } from './RegionalAnimatedBackground';
import {
  TrendingUp,
  MapPin,
  Clock,
  AlertTriangle,
  Zap,
  Calendar,
  ShieldCheck,
  Pause,
  Play,
  Store,
  CloudSun,
  CloudOff,
  Radio,
} from 'lucide-react';
import styles from './DecisionHeroCard.module.css';

interface DecisionHeroCardProps {
  decision: DecisionOutput;
  forecast?: ForecastOutput | null;
  topMandi?: CandidateMandi;
  commodityName: string;
  farmerContext?: FarmerContext;
  weather?: WeatherSignal | null;
  demoMode?: boolean;
  livePriceComparison?: LivePriceComparison | null;
  liveMarketDecision?: LiveMarketDecision | null;
}

const formatInr = (val: number): string => {
  const rounded = Math.round(val);
  if (rounded < 0) {
    return `−₹${Math.abs(rounded).toLocaleString('en-IN')}`;
  }
  return `₹${rounded.toLocaleString('en-IN')}`;
};

export const DecisionHeroCard: React.FC<DecisionHeroCardProps> = ({
  decision,
  forecast,
  topMandi,
  commodityName,
  farmerContext,
  weather,
  demoMode = false,
  livePriceComparison,
  liveMarketDecision,
}) => {
  const {
    t,
    dict,
    translateCrop,
    translateDistrict,
    translateClassification,
    getLocalizedDecisionTitle,
    getLocalizedDecisionReason,
  } = useLanguage();
  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return false;
    }
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  });
  const [isScenePlaying, setIsScenePlaying] = useState<boolean>(true);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    const handleChange = (event: MediaQueryListEvent) => {
      setPrefersReducedMotion(event.matches);
    };
    mediaQuery.addEventListener('change', handleChange);
    return () => {
      mediaQuery.removeEventListener('change', handleChange);
    };
  }, []);

  const isRiskOverride = decision.riskOverrideApplied;
  const rec = String(decision.finalRecommendation);
  const targetMandiName = decision.recommendedMandi?.mandiName || topMandi?.mandi.mandiName || '';
  const activeWeather = weather ?? null;
  const isWeatherVerifiedLive = Boolean(
    activeWeather &&
      activeWeather.status === 'ACTIVE' &&
      (activeWeather.classification === 'REAL' || activeWeather.classification === 'CACHED_REAL')
  );

  // Normal Spot-Price Mode summary derived strictly from valid comparableGroups
  const comparableGroups = livePriceComparison?.comparableGroups || [];
  const primaryGroup = comparableGroups[0] || null;
  const allObservations = livePriceComparison?.observations || [];
  const availableObservations = allObservations.filter((obs) => obs.freshness !== 'UNAVAILABLE');
  const refreshStatus = livePriceComparison?.refreshStatus;

  const comparableModalPrices = primaryGroup
    ? primaryGroup.quotes
        .map((q) => q.modalPrice)
        .filter((p): p is number => typeof p === 'number' && !Number.isNaN(p))
    : [];

  const hasComparableRange = comparableModalPrices.length > 0;
  const minComparableModal = hasComparableRange ? Math.min(...comparableModalPrices) : null;
  const maxComparableModal = hasComparableRange ? Math.max(...comparableModalPrices) : null;

  const representativeFreshness: LiveQuoteFreshness =
    primaryGroup?.quotes[0]?.freshness ||
    availableObservations[0]?.freshness ||
    'UNAVAILABLE';

  const getFreshnessLabel = (freshness: LiveQuoteFreshness): string => {
    if (freshness === 'CURRENT') return t('livePrices.freshCurrent');
    if (freshness === 'DATED_LAST_KNOWN') return t('livePrices.freshDatedLastKnown');
    return t('livePrices.freshUnavailable');
  };

  const isLiveDecisionSupported = Boolean(
    !demoMode && liveMarketDecision?.decisionSupported && liveMarketDecision?.bestMarket
  );
  const liveBestMarket = isLiveDecisionSupported ? liveMarketDecision?.bestMarket ?? null : null;

  const getCardTheme = () => {
    if (!demoMode) {
      if (isLiveDecisionSupported && liveBestMarket) {
        const isDated = Boolean(liveMarketDecision?.basedOnDatedCache);
        const isTravel = rec === 'SELL_AT_RECOMMENDED_MANDI' || rec === 'TRAVEL';
        return {
          decisionTint: isDated ? ('hold' as const) : ('recommended' as const),
          badgeColor: isDated
            ? 'bg-amber-600/85 text-white border-amber-300/65 shadow-sm'
            : 'bg-emerald-600/85 text-white border-emerald-300/65 shadow-sm',
          actionTag: isDated
            ? t('decisionHero.liveDecisionDatedTag')
            : t('decisionHero.liveDecisionTag'),
          actionTitle: t(
            isTravel
              ? 'decisionHero.liveDecisionSellAtTitle'
              : 'decisionHero.liveDecisionSellLocalTitle',
            { mandi: liveBestMarket.mandiName }
          ),
          icon: <TrendingUp className="w-8 h-8 text-emerald-300" aria-hidden="true" />,
        };
      }
      return {
        decisionTint: primaryGroup ? ('recommended' as const) : ('neutral' as const),
        badgeColor: primaryGroup
          ? 'bg-emerald-600/80 text-white border-emerald-300/65 shadow-sm'
          : 'bg-slate-700/80 text-white border-slate-300/65 shadow-sm',
        actionTag: t('decisionHero.liveModeTag'),
        actionTitle: farmerContext?.districtId
          ? t('decisionHero.liveModeTitle', {
              crop: translateCrop(commodityName),
              district: translateDistrict(farmerContext.districtId),
            })
          : t('decisionHero.liveModeTitleNoDistrict', {
              crop: translateCrop(commodityName),
            }),
        icon: <Store className="w-8 h-8 text-emerald-300" aria-hidden="true" />,
      };
    }

    if (rec === 'UNAVAILABLE') {
      return {
        decisionTint: 'neutral' as const,
        badgeColor: 'bg-amber-600/80 text-white border-amber-300/65 shadow-sm',
        actionTag: t('decisionHero.unavailableTag'),
        actionTitle: getLocalizedDecisionTitle(rec, targetMandiName, commodityName, isRiskOverride),
        icon: <AlertTriangle className="w-8 h-8 text-amber-300" aria-hidden="true" />,
      };
    }
    if (isRiskOverride || rec === 'SELL_EARLY_DUE_TO_RISK') {
      return {
        decisionTint: 'risk' as const,
        badgeColor: 'bg-rose-600/80 text-white border-rose-300/65 shadow-sm',
        actionTag: t('decisionHero.riskOverrideTag'),
        actionTitle: getLocalizedDecisionTitle(rec, targetMandiName, commodityName, isRiskOverride),
        icon: (
          <AlertTriangle
            className={`w-8 h-8 text-rose-300 ${!prefersReducedMotion && isScenePlaying ? 'animate-pulse' : ''}`}
            aria-hidden="true"
          />
        ),
      };
    }
    if (rec === 'SELL_AT_RECOMMENDED_MANDI' || rec === 'TRAVEL') {
      return {
        decisionTint: 'recommended' as const,
        badgeColor: 'bg-emerald-600/80 text-white border-emerald-300/65 shadow-sm',
        actionTag: t('decisionHero.recommendedMarketTag'),
        actionTitle: getLocalizedDecisionTitle(rec, targetMandiName, commodityName, isRiskOverride),
        icon: <TrendingUp className="w-8 h-8 text-emerald-300" aria-hidden="true" />,
      };
    }
    if (rec === 'HOLD') {
      return {
        decisionTint: 'hold' as const,
        badgeColor: 'bg-blue-600/80 text-white border-blue-300/65 shadow-sm',
        actionTag: t('decisionHero.strategicHoldTag'),
        actionTitle: getLocalizedDecisionTitle(rec, targetMandiName, commodityName, isRiskOverride),
        icon: <Clock className="w-8 h-8 text-blue-300" aria-hidden="true" />,
      };
    }
    return {
      decisionTint: 'neutral' as const,
      badgeColor: 'bg-slate-700/80 text-white border-slate-300/65 shadow-sm',
      actionTag: t('decisionHero.sellNowTag'),
      actionTitle: getLocalizedDecisionTitle(rec, targetMandiName, commodityName, isRiskOverride),
      icon: <ShieldCheck className="w-8 h-8 text-slate-100" aria-hidden="true" />,
    };
  };

  const theme = getCardTheme();

  const getLiveModeSummaryText = (): string => {
    if (isLiveDecisionSupported && liveBestMarket && liveMarketDecision) {
      const baseSummary = getLocalizedDecisionReason(
        rec,
        decision.humanReadableReason,
        liveBestMarket.mandiName,
        commodityName,
        false
      );
      if (liveMarketDecision.basedOnDatedCache && liveMarketDecision.reportedDateWindow) {
        return `${baseSummary} ${t('decisionHero.liveDecisionDatedSummaryNote', {
          date: liveMarketDecision.reportedDateWindow,
        })}`;
      }
      return baseSummary;
    }
    if (primaryGroup) {
      const varietyLabel = [primaryGroup.variety, primaryGroup.grade].filter(Boolean).join(' / ');
      return t('decisionHero.liveModeComparableSummary', {
        count: primaryGroup.comparableMandiCount,
        variety: varietyLabel || translateCrop(primaryGroup.commodityName),
        date: primaryGroup.reportedDateWindow,
      });
    }
    if (availableObservations.length > 0) {
      return livePriceComparison?.unavailableReason || t('decisionHero.liveModeUncomparedSummary');
    }
    return livePriceComparison?.unavailableReason || t('decisionHero.liveModeNoQuotesSummary');
  };

  const localizedReason = !demoMode
    ? getLiveModeSummaryText()
    : getLocalizedDecisionReason(
        rec,
        decision.humanReadableReason,
        targetMandiName,
        commodityName,
        isRiskOverride
      );

  return (
    <div
      className={`${styles.heroCard} rounded-3xl border border-white/25 p-5 sm:p-7 text-white`}
    >
      {/* Dynamic Location & Weather-Aware 2D Animated Landscape Background */}
      <RegionalAnimatedBackground
        stateId={farmerContext?.stateId}
        districtId={farmerContext?.districtId}
        weather={activeWeather}
        isPlaying={isScenePlaying && !prefersReducedMotion}
        decisionTint={theme.decisionTint}
      />

      <div className="relative z-10 space-y-5">
        {/* Top Badges Row */}
        <div className="flex flex-wrap items-center justify-between gap-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`px-3 py-1 rounded-full font-bold border uppercase tracking-wider backdrop-blur-xs ${theme.badgeColor}`}
            >
              {theme.actionTag}
            </span>

            {demoMode && isRiskOverride && (
              <span className="px-2.5 py-0.5 rounded-full font-semibold bg-amber-500/80 text-white border border-amber-200/65 backdrop-blur-xs shadow-sm flex items-center gap-1">
                <Zap className="w-3.5 h-3.5 text-amber-100" aria-hidden="true" />
                {t('decisionHero.riskOverrideNotice')}
              </span>
            )}

            {!demoMode && refreshStatus && (
              <span className="px-2.5 py-0.5 rounded-full font-semibold bg-slate-950/55 text-slate-100 border border-white/25 backdrop-blur-xs">
                {t('decisionHero.refreshStatusPrefix', { status: refreshStatus.status })}
              </span>
            )}
          </div>

          <div className={`${styles.copyShadow} flex items-center gap-2 text-white`}>
            {demoMode && (
              <>
                <span className="font-medium">{t('decisionHero.analysisConfidence')}</span>
                <span className="px-2 py-0.5 rounded-lg bg-slate-950/60 border border-white/30 font-extrabold text-white backdrop-blur-xs">
                  {Math.round(decision.decisionConfidence * 100)}%
                </span>
              </>
            )}
            {!prefersReducedMotion && (
              <button
                type="button"
                onClick={() => setIsScenePlaying((prev) => !prev)}
                className={styles.motionToggle}
                aria-label={
                  isScenePlaying
                    ? t('decisionHero.pauseBackgroundMotion')
                    : t('decisionHero.playBackgroundMotion')
                }
              >
                {isScenePlaying ? (
                  <Pause className="w-3.5 h-3.5" aria-hidden="true" />
                ) : (
                  <Play className="w-3.5 h-3.5" aria-hidden="true" />
                )}
              </button>
            )}
          </div>
        </div>

        {/* Level 1: Primary Headline */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5 max-w-2xl">
            <span
              className={`${styles.copyShadow} text-xs uppercase font-bold text-emerald-300 tracking-wider`}
            >
              {!demoMode
                ? isLiveDecisionSupported
                  ? t('decisionHero.liveDecisionEyebrow')
                  : t('decisionHero.liveModeEyebrow')
                : rec === 'UNAVAILABLE'
                  ? t('decisionHero.unavailableEyebrow')
                  : t('decisionHero.bestDecisionEyebrow')}
            </span>
            <h1
              className={`${styles.headlineShadow} text-2xl sm:text-3xl lg:text-4xl font-extrabold tracking-tight text-white font-heading`}
            >
              {theme.actionTitle}
            </h1>
            <p className={`${styles.copyShadow} text-xs sm:text-sm text-white/95 leading-relaxed pt-0.5`}>
              {localizedReason}
            </p>
          </div>

          <div className="hidden md:flex flex-shrink-0 w-16 h-16 rounded-2xl bg-slate-950/55 border border-white/30 items-center justify-center backdrop-blur-md shadow-md">
            {theme.icon}
          </div>
        </div>

        {/* Level 2A-1: Normal Mode Evidence-Backed Best Market Decision Tiles */}
        {!demoMode && isLiveDecisionSupported && liveBestMarket && liveMarketDecision && (
          <div className="pt-2 border-t border-white/20">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {/* Tile 1: Estimated Net Proceeds */}
              <div className={`${styles.glassTilePrimary} p-3.5 border border-emerald-300/65 rounded-2xl flex flex-col justify-between`}>
                <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-200 block">
                  {t('decisionHero.liveDecisionNetProceedsLabel')}
                </span>
                <p className="text-2xl sm:text-3xl font-black text-white mt-0.5 font-heading">
                  {formatInr(liveBestMarket.estimatedNetProceeds)}
                </p>
                <span className="text-[11px] text-emerald-100/90 mt-0.5 block">
                  {t('decisionHero.liveDecisionNetSubtext', {
                    gross: Math.round(liveBestMarket.estimatedGrossValue).toLocaleString('en-IN'),
                    cost: Math.round(liveBestMarket.totalEstimatedCost).toLocaleString('en-IN'),
                  })}
                </span>
              </div>

              {/* Tile 2: Best Supported Market & Spot Modal Price */}
              <div className={`${styles.glassTile} p-3.5 border border-white/20 rounded-2xl flex flex-col justify-between`}>
                <div className="flex items-center justify-between text-xs text-slate-100">
                  <span className="flex items-center gap-1 font-semibold">
                    <MapPin className="w-3.5 h-3.5 text-emerald-300" aria-hidden="true" />
                    <span>{t('decisionHero.liveDecisionBestMarketLabel')}</span>
                  </span>
                </div>
                <div className="mt-1">
                  <p className="text-xl font-bold text-white font-heading">
                    {formatInr(liveBestMarket.modalPrice)}
                    {t('decisionHero.perQuintalUnit')}
                  </p>
                  <span className="text-[11px] text-slate-200 block line-clamp-1">
                    {liveBestMarket.mandiName}
                  </span>
                  <span className="text-[11px] text-slate-300 block">
                    {t('decisionHero.liveDecisionStraightLineSubtext', {
                      distance: liveBestMarket.distanceKm,
                      date: liveBestMarket.reportedDate,
                    })}
                  </span>
                </div>
              </div>

              {/* Tile 3: Explicit Timing Withheld + Live Weather */}
              <div className={`${styles.glassTile} p-3.5 border border-white/20 rounded-2xl flex flex-col justify-between`}>
                <div className="flex items-center justify-between text-xs text-slate-100">
                  <span className="flex items-center gap-1 font-semibold">
                    {isWeatherVerifiedLive ? (
                      <CloudSun className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" />
                    ) : (
                      <CloudOff className="w-3.5 h-3.5 text-slate-300" aria-hidden="true" />
                    )}
                    <span>{t('decisionHero.liveDecisionTimingWeatherLabel')}</span>
                  </span>
                </div>
                <div className="mt-1">
                  <p className="text-sm font-bold text-amber-200 font-heading">
                    {t('decisionHero.liveDecisionTimingWithheld')}
                  </p>
                  <span className="text-[11px] text-slate-200 block mt-0.5">
                    {isWeatherVerifiedLive && activeWeather
                      ? `${
                          typeof activeWeather.temperatureC === 'number'
                            ? `${Math.round(activeWeather.temperatureC)}°C `
                            : ''
                        }${
                          translateWeatherCondition(
                            activeWeather.weatherCode,
                            activeWeather.conditionLabel,
                            dict?.weather?.conditions
                          ) || translateClassification(activeWeather.classification)
                        }`
                      : t('weather.unavailableTitle')}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Level 2A-2: Normal Spot-Price Mode Honest Summary Tiles (when < 2 comparable quotes) */}
        {!demoMode && !isLiveDecisionSupported && (
          <div className="pt-2 border-t border-white/20">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {/* Comparable Spot Price Range (strictly from comparableGroups[0]) */}
              <div
                className={`${hasComparableRange ? styles.glassTilePrimary : styles.glassTile} p-3.5 border ${
                  hasComparableRange ? 'border-emerald-300/65' : 'border-white/20'
                } rounded-2xl flex flex-col justify-between`}
              >
                <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-200 block">
                  {t('decisionHero.comparablePriceRangeLabel')}
                </span>
                {hasComparableRange && minComparableModal !== null && maxComparableModal !== null ? (
                  <>
                    <p className="text-xl sm:text-2xl font-black text-white mt-0.5 font-heading">
                      {minComparableModal === maxComparableModal
                        ? `${formatInr(minComparableModal)}${t('decisionHero.perQuintalUnit')}`
                        : `${formatInr(minComparableModal)} – ${formatInr(maxComparableModal)}${t('decisionHero.perQuintalUnit')}`}
                    </p>
                    <span className="text-[11px] text-emerald-100/90 mt-0.5 block">
                      {primaryGroup?.comparableMandiCount} •{' '}
                      {[primaryGroup?.variety, primaryGroup?.grade].filter(Boolean).join(' / ') ||
                        (primaryGroup?.unit === 'INR/quintal'
                          ? t('livePrices.rupeesPerQuintal')
                          : primaryGroup?.unit)}
                    </span>
                  </>
                ) : (
                  <>
                    <p className="text-base sm:text-lg font-bold text-white mt-1 font-heading">
                      {t('decisionHero.noComparableGroupValue')}
                    </p>
                    <span className="text-[11px] text-slate-200 mt-0.5 block">
                      {availableObservations.length > 0
                        ? t('decisionHero.uncomparedCountNote', {
                            count: availableObservations.length,
                          })
                        : t('decisionHero.noReportedQuotesNote')}
                    </span>
                  </>
                )}
              </div>

              {/* Live Weather Summary (Open-Meteo or Explicit Unavailable) */}
              <div className={`${styles.glassTile} p-3.5 border border-white/20 rounded-2xl flex flex-col justify-between`}>
                <div className="flex items-center justify-between text-xs text-slate-100">
                  <span className="flex items-center gap-1 font-semibold">
                    {isWeatherVerifiedLive ? (
                      <CloudSun className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" />
                    ) : (
                      <CloudOff className="w-3.5 h-3.5 text-slate-300" aria-hidden="true" />
                    )}
                    <span>{t('decisionHero.liveWeatherCardLabel')}</span>
                  </span>
                </div>
                {isWeatherVerifiedLive && activeWeather ? (
                  <div className="mt-1">
                    <p className="text-xl font-bold text-white font-heading">
                      {typeof activeWeather.temperatureC === 'number'
                        ? `${Math.round(activeWeather.temperatureC)}°C`
                        : translateWeatherCondition(
                            activeWeather.weatherCode,
                            activeWeather.conditionLabel,
                            dict?.weather?.conditions
                          ) || translateClassification(activeWeather.classification)}
                    </p>
                    <span className="text-[11px] text-slate-200">
                      {(() => {
                        const localizedCond = translateWeatherCondition(
                          activeWeather.weatherCode,
                          activeWeather.conditionLabel,
                          dict?.weather?.conditions
                        );
                        return localizedCond
                          ? `${localizedCond} • ${translateClassification(activeWeather.classification)}`
                          : translateClassification(activeWeather.classification);
                      })()}
                    </span>
                  </div>
                ) : (
                  <div className="mt-1">
                    <p className="text-base font-bold text-white font-heading">
                      {t('weather.unavailableTitle')}
                    </p>
                    <span className="text-[11px] text-slate-200">
                      {translateClassification('UNAVAILABLE')}
                    </span>
                  </div>
                )}
              </div>

              {/* Quote Freshness & Feed Refresh Status (strictly separated) */}
              <div className={`${styles.glassTile} p-3.5 border border-white/20 rounded-2xl flex flex-col justify-between`}>
                <div className="flex items-center justify-between text-xs text-slate-100">
                  <span className="flex items-center gap-1 font-semibold">
                    <Radio className="w-3.5 h-3.5 text-emerald-300" aria-hidden="true" />
                    <span>{t('decisionHero.feedFreshnessLabel')}</span>
                  </span>
                </div>
                <div className="mt-1">
                  <p className="text-base font-bold text-white line-clamp-1">
                    {getFreshnessLabel(representativeFreshness)}
                  </p>
                  <span className="text-[11px] text-slate-200">
                    {t('decisionHero.refreshStatusPrefix', {
                      status: refreshStatus?.status || 'NEVER_RUN',
                    })}
                    {primaryGroup?.reportedDateWindow ? ` • ${primaryGroup.reportedDateWindow}` : ''}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Level 2B: Demo Mode Money & Profit Section (Only when explicit demoMode + forecast exist) */}
        {demoMode && topMandi && forecast && rec !== 'UNAVAILABLE' && (
          <div className="pt-2 border-t border-white/20">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {/* Primary Net Return Box */}
              <div className={`${styles.glassTilePrimary} p-3.5 border border-emerald-300/65 rounded-2xl`}>
                <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-200 block">
                  {t('decisionHero.netReturnLabel')}
                </span>
                <p className="text-2xl sm:text-3xl font-black text-white mt-0.5 font-heading">
                  ₹{topMandi.riskAdjustedReturn.toLocaleString('en-IN')}
                </p>
                <span className="text-[11px] text-emerald-100/90 mt-0.5 block">
                  {t('decisionHero.netReturnSubtext')}
                </span>
              </div>

              {/* Best Day & Peak Expected */}
              <div className={`${styles.glassTile} p-3.5 border border-white/20 rounded-2xl flex flex-col justify-between`}>
                <div className="flex items-center justify-between text-xs text-slate-100">
                  <span className="flex items-center gap-1 font-semibold">
                    <Calendar className="w-3.5 h-3.5 text-amber-300" aria-hidden="true" />
                    <span>{t('decisionHero.bestSellingDay')}</span>
                  </span>
                  <span className="font-bold text-white px-2 py-0.5 rounded bg-amber-500/75 border border-amber-200/45">
                    {t('decisionHero.dayLabel', { day: forecast.peakDay })}
                  </span>
                </div>
                <div className="mt-1">
                  <p className="text-xl font-bold text-white font-heading">
                    ₹{forecast.expectedPeakPrice.toLocaleString('en-IN')}
                    {t('decisionHero.perQuintalUnit')}
                  </p>
                  <span className="text-[11px] text-slate-200">
                    {t('decisionHero.expectedPeakPrice')} (+
                    {(
                      ((forecast.expectedPeakPrice - forecast.currentPrice) /
                        Math.max(forecast.currentPrice, 1)) *
                      100
                    ).toFixed(1)}
                    %)
                  </span>
                </div>
              </div>

              {/* Mandi & Transit Economics */}
              <div className={`${styles.glassTile} p-3.5 border border-white/20 rounded-2xl flex flex-col justify-between`}>
                <div className="flex items-center justify-between text-xs text-slate-100">
                  <span className="flex items-center gap-1 font-semibold">
                    <MapPin className="w-3.5 h-3.5 text-emerald-300" aria-hidden="true" />
                    <span>{t('decisionHero.targetMandi')}</span>
                  </span>
                  <span className="font-semibold text-slate-100">
                    {t('decisionHero.kmAway', { distance: topMandi.distanceKm })}
                  </span>
                </div>
                <div className="mt-1">
                  <p className="text-base font-bold text-white line-clamp-1">
                    {topMandi.mandi.mandiName}
                  </p>
                  <span className="text-[11px] text-slate-200">
                    {t('decisionHero.grossTransitFormula', {
                      gross: topMandi.expectedRevenue.toLocaleString('en-IN'),
                      transit: topMandi.totalTransportCost.toLocaleString('en-IN'),
                    })}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
