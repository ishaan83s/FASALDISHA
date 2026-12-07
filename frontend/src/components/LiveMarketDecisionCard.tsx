/**
 * LiveMarketDecisionCard: Evidence-backed "Best Supported Market Now" ranking
 * using comparable authentic AGMARKNET quotes, explicit transport & handling costs,
 * live Open-Meteo weather caution, and explicit timing-forecast limitations.
 */
import React from 'react';
import {
  Award,
  CalendarClock,
  CloudRain,
  Info,
  MapPin,
  ShieldAlert,
} from 'lucide-react';
import type { LiveMarketDecision } from '../types';
import { useLanguage } from '../i18n';

interface LiveMarketDecisionCardProps {
  decision?: LiveMarketDecision | null;
}

const formatInr = (value?: number | null): string => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const rounded = Math.round(value);
  if (rounded < 0) {
    return `−₹${Math.abs(rounded).toLocaleString('en-IN')}`;
  }
  return `₹${rounded.toLocaleString('en-IN')}`;
};

export const LiveMarketDecisionCard: React.FC<LiveMarketDecisionCardProps> = ({
  decision,
}) => {
  const { t, translateCrop, translateDistrict, translateState } = useLanguage();

  if (!decision || !decision.decisionSupported || !decision.bestMarket) {
    return null;
  }

  const { costAssumptions, timingAdvice, rankedOptions } = decision;

  return (
    <section
      aria-label={t('liveDecision.sectionTitle')}
      className="bg-white dark:bg-[#151c24] border border-emerald-200 dark:border-emerald-900/60 rounded-3xl p-4 sm:p-6 shadow-sm space-y-4"
    >
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2.5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <Award className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
            <h2 className="text-lg font-bold text-slate-900 dark:text-white font-heading">
              {t('liveDecision.sectionTitle')} — {translateCrop(decision.commodityName)}
            </h2>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
              {t('liveDecision.sectionBadge')}
            </span>
            {decision.basedOnDatedCache && (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
                <CalendarClock className="w-3 h-3" />
                <span>{t('liveDecision.datedBadge')}</span>
              </span>
            )}
          </div>
          {decision.reportedDateWindow && (
            <p className="text-xs text-slate-600 dark:text-slate-300">
              {[decision.variety, decision.grade].filter(Boolean).join(' / ') ||
                translateCrop(decision.commodityName)}{' '}
              • {decision.unit === 'INR/quintal' ? t('livePrices.rupeesPerQuintal') : decision.unit} •{' '}
              {decision.reportedDateWindow}
            </p>
          )}
        </div>
      </div>

      {/* Dated Cache Fallback Warning */}
      {decision.basedOnDatedCache && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-950 dark:text-amber-200">
          <CalendarClock className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <p className="font-bold">
              {t('liveDecision.datedBannerTitle', {
                date: decision.reportedDateWindow || '—',
              })}
            </p>
            <p className="text-[11px] opacity-90 leading-relaxed">
              {t('liveDecision.datedBannerDesc', {
                date: decision.reportedDateWindow || '—',
              })}
            </p>
          </div>
        </div>
      )}

      {/* Live Weather Caution Banner */}
      {decision.weatherCaution && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-900 dark:text-rose-200">
          <CloudRain className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
          <p className="leading-relaxed">
            <strong>{t('liveDecision.weatherCautionPrefix')}</strong> {decision.weatherCaution}
          </p>
        </div>
      )}

      {/* Mobile Stacked Market Comparison Cards */}
      <div className="sm:hidden space-y-2.5">
        {rankedOptions.map((opt) => (
          <div
            key={`mobile-${opt.mandiId}`}
            className={`rounded-2xl border p-3.5 space-y-2 text-xs ${
              opt.isBestSupported
                ? 'bg-emerald-50/50 dark:bg-emerald-950/20 border-emerald-300 dark:border-emerald-800'
                : 'bg-white dark:bg-[#151c24] border-earth-200 dark:border-slate-800'
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="space-y-0.5">
                <div className="font-bold text-slate-900 dark:text-white">
                  #{opt.rank} {opt.mandiName}
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  {translateDistrict(opt.districtId)}, {translateState(opt.stateId)} •{' '}
                  {t('liveDecision.straightLineSuffix', { distance: opt.distanceKm })} •{' '}
                  {opt.reportedDate}
                </div>
              </div>
              <div
                className={`text-right font-black text-sm ${
                  opt.estimatedNetProceeds <= 0
                    ? 'text-rose-700 dark:text-rose-400'
                    : 'text-emerald-700 dark:text-emerald-300'
                }`}
              >
                {formatInr(opt.estimatedNetProceeds)}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-1.5 text-[11px] text-slate-600 dark:text-slate-300 pt-1 border-t border-slate-200/70 dark:border-slate-800">
              <div>
                {t('liveDecision.modalPriceColumn')}: <strong>{formatInr(opt.modalPrice)}</strong>{' '}
                {opt.unit === 'INR/quintal' ? t('livePrices.rupeesPerQuintal') : opt.unit}
              </div>
              <div className="text-right">
                {t('liveDecision.grossColumn')}: <strong>{formatInr(opt.estimatedGrossValue)}</strong>
              </div>
              <div>
                {t('liveDecision.transportColumn')}:{' '}
                <span className="text-rose-700 dark:text-rose-300">
                  −{formatInr(opt.estimatedTransportCost)}
                </span>
              </div>
              <div className="text-right">
                {t('liveDecision.otherCostColumn')}:{' '}
                {opt.explicitOtherCost > 0 ? `−${formatInr(opt.explicitOtherCost)}` : '₹0'}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Desktop Net Proceeds Comparison Table */}
      <div className="hidden sm:block overflow-x-auto border border-earth-200 dark:border-slate-800 rounded-2xl">
        <table className="min-w-full divide-y divide-earth-200 dark:divide-slate-800 text-xs">
          <thead className="bg-earth-50/70 dark:bg-slate-900/60 text-slate-600 dark:text-slate-300">
            <tr>
              <th className="px-3.5 py-2.5 text-left font-bold">
                {t('liveDecision.marketColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-left font-bold">
                {t('liveDecision.distanceColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-right font-bold">
                {t('liveDecision.modalPriceColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-right font-bold">
                {t('liveDecision.grossColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-right font-bold">
                {t('liveDecision.transportColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-right font-bold">
                {t('liveDecision.otherCostColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-right font-bold">
                {t('liveDecision.netProceedsColumn')}
              </th>
              <th className="px-3.5 py-2.5 text-right font-bold">
                {t('liveDecision.vsClosestColumn')}
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-earth-100 dark:divide-slate-800/70 bg-white dark:bg-[#151c24]">
            {rankedOptions.map((opt) => (
              <tr
                key={opt.mandiId}
                className={
                  opt.isBestSupported
                    ? 'bg-emerald-50/50 dark:bg-emerald-950/20'
                    : 'hover:bg-earth-50/40 dark:hover:bg-slate-800/30 transition'
                }
              >
                <td className="px-3.5 py-3 align-top">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-bold text-slate-900 dark:text-white">
                      #{opt.rank} {opt.mandiName}
                    </span>
                    {opt.isBestSupported && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-emerald-600 text-white">
                        {t('liveDecision.bestChoiceBadge')}
                      </span>
                    )}
                    {opt.isClosestComparable && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
                        {t('liveDecision.closestBaselineBadge')}
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                    {translateDistrict(opt.districtId)}, {translateState(opt.stateId)} •{' '}
                    {opt.reportedDate}
                  </div>
                </td>
                <td className="px-3.5 py-3 align-top text-slate-700 dark:text-slate-300">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="w-3 h-3 text-slate-400" />
                    <span>{t('liveDecision.straightLineSuffix', { distance: opt.distanceKm })}</span>
                  </span>
                </td>
                <td className="px-3.5 py-3 align-top text-right font-semibold text-slate-900 dark:text-white">
                  {formatInr(opt.modalPrice)}
                  <div className="text-[10px] font-mono text-slate-500 dark:text-slate-400">
                    {opt.unit === 'INR/quintal' ? t('livePrices.rupeesPerQuintal') : opt.unit}
                  </div>
                </td>
                <td className="px-3.5 py-3 align-top text-right text-slate-700 dark:text-slate-300">
                  {formatInr(opt.estimatedGrossValue)}
                </td>
                <td className="px-3.5 py-3 align-top text-right text-rose-700 dark:text-rose-300">
                  −{formatInr(opt.estimatedTransportCost)}
                </td>
                <td className="px-3.5 py-3 align-top text-right text-slate-600 dark:text-slate-400">
                  {opt.explicitOtherCost > 0 ? `−${formatInr(opt.explicitOtherCost)}` : '₹0'}
                </td>
                <td
                  className={`px-3.5 py-3 align-top text-right font-black text-sm ${
                    opt.estimatedNetProceeds <= 0
                      ? 'text-rose-700 dark:text-rose-400'
                      : 'text-emerald-700 dark:text-emerald-300'
                  }`}
                >
                  {formatInr(opt.estimatedNetProceeds)}
                </td>
                <td className="px-3.5 py-3 align-top text-right font-bold">
                  {opt.isClosestComparable ? (
                    <span className="text-slate-400">—</span>
                  ) : (opt.netGainVsClosest ?? 0) > 0 ? (
                    <span className="text-emerald-700 dark:text-emerald-400">
                      {t('liveDecision.gainPrefix', {
                        amount: formatInr(opt.netGainVsClosest),
                      })}
                    </span>
                  ) : (
                    <span className="text-rose-600 dark:text-rose-400">
                      {formatInr(opt.netGainVsClosest)}
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Explicit Estimates, Assumptions & Timing Limitations */}
      <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs space-y-2">
        <div className="flex items-center gap-1.5 font-bold text-slate-800 dark:text-slate-200">
          <Info className="w-4 h-4 text-slate-500" />
          <span>{t('liveDecision.assumptionsTitle')}</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] text-slate-600 dark:text-slate-300">
          <div>
            <strong>{t('liveDecision.distanceAssumptionLabel')}</strong>{' '}
            {costAssumptions.distanceNote}
          </div>
          <div>
            <strong>{t('liveDecision.transportAssumptionLabel')}</strong> ₹
            {costAssumptions.transportRatePerQuintalPerKm}/q/km (
            {costAssumptions.transportRateSource === 'USER_ENTERED'
              ? t('liveDecision.userEnteredTag')
              : t('liveDecision.defaultAssumedTag')}
            )
            <br />
            <strong>{t('liveDecision.otherCostAssumptionLabel')}</strong> ₹
            {costAssumptions.otherCostPerQuintal}/q (
            {costAssumptions.otherCostSource === 'USER_ENTERED'
              ? t('liveDecision.userEnteredTag')
              : t('liveDecision.noneAssumedTag')}
            )
          </div>
        </div>

        {(!decision.unitBasis || decision.unitBasis !== 'UPSTREAM_EXPLICIT') && (
          <p className="text-[11px] font-medium text-amber-800 dark:text-amber-300">
            {t('liveDecision.unitOmittedNote')}
          </p>
        )}

        <div className="flex items-start gap-2 pt-1.5 border-t border-slate-200/80 dark:border-slate-800 text-[11px] text-amber-900 dark:text-amber-300">
          <ShieldAlert className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <div>
            <strong>{t('liveDecision.timingStatusLabel')}</strong>{' '}
            {timingAdvice.supported
              ? timingAdvice.basis
              : t('liveDecision.timingUnavailableValue')}
          </div>
        </div>

        {decision.assumptionsAndLimitations.length > 0 && (
          <ul className="list-disc pl-4 space-y-1 pt-1.5 border-t border-slate-200/80 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-300">
            {decision.assumptionsAndLimitations.map((item, idx) => (
              <li key={`lim-${idx}`}>{item}</li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
};
