/**
 * DecisionHeroCard Component: LEVEL 1 & 2 "What Should I Do?" & Primary Profit Focal Point.
 * SSOT Reference: 06_FRONTEND_CONTRACT.md Section 3, Design Reference Wireframe.
 */
import React, { useEffect, useState } from 'react';
import type {
  DecisionOutput,
  CandidateMandi,
  ForecastOutput,
  FarmerContext,
  WeatherSignal,
} from '../types';
import { useLanguage } from '../i18n';
import { useLiveWeather } from '../hooks/useLiveWeather';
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
} from 'lucide-react';
import styles from './DecisionHeroCard.module.css';

interface DecisionHeroCardProps {
  decision: DecisionOutput;
  forecast: ForecastOutput;
  topMandi?: CandidateMandi;
  commodityName: string;
  farmerContext?: FarmerContext;
  weather?: WeatherSignal;
}

export const DecisionHeroCard: React.FC<DecisionHeroCardProps> = ({
  decision,
  forecast,
  topMandi,
  commodityName,
  farmerContext,
  weather,
}) => {
  const { t, getLocalizedDecisionTitle, getLocalizedDecisionReason } = useLanguage();
  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return false;
    }
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  });
  const [isScenePlaying, setIsScenePlaying] = useState<boolean>(true);
  const { liveWeather } = useLiveWeather(farmerContext);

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

  const getCardTheme = () => {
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
  const localizedReason = getLocalizedDecisionReason(
    rec,
    decision.humanReadableReason,
    targetMandiName,
    commodityName,
    isRiskOverride
  );
  const activeWeather = liveWeather ?? weather ?? null;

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
            <span className={`px-3 py-1 rounded-full font-bold border uppercase tracking-wider backdrop-blur-xs ${theme.badgeColor}`}>
              {theme.actionTag}
            </span>

            {isRiskOverride && (
              <span className="px-2.5 py-0.5 rounded-full font-semibold bg-amber-500/80 text-white border border-amber-200/65 backdrop-blur-xs shadow-sm flex items-center gap-1">
                <Zap className="w-3.5 h-3.5 text-amber-100" aria-hidden="true" />
                {t('decisionHero.riskOverrideNotice')}
              </span>
            )}
          </div>

          <div className={`${styles.copyShadow} flex items-center gap-2 text-white`}>
            <span className="font-medium">{t('decisionHero.analysisConfidence')}</span>
            <span className="px-2 py-0.5 rounded-lg bg-slate-950/60 border border-white/30 font-extrabold text-white backdrop-blur-xs">
              {Math.round(decision.decisionConfidence * 100)}%
            </span>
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

        {/* Level 1: Primary Action Headline */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5 max-w-2xl">
            <span className={`${styles.copyShadow} text-xs uppercase font-bold text-emerald-300 tracking-wider`}>
              {t('decisionHero.bestDecisionEyebrow')}
            </span>
            <h1 className={`${styles.headlineShadow} text-2xl sm:text-3xl lg:text-4xl font-extrabold tracking-tight text-white font-heading`}>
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

        {/* Level 2: Money & Profit Section (As indicated in Wireframe) */}
        {topMandi && (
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
                    ₹{forecast.expectedPeakPrice.toLocaleString('en-IN')}/q
                  </p>
                  <span className="text-[11px] text-slate-200">
                    {t('decisionHero.expectedPeakPrice')} (+{(((forecast.expectedPeakPrice - forecast.currentPrice) / Math.max(forecast.currentPrice, 1)) * 100).toFixed(1)}%)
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
