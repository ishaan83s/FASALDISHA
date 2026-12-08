/**
 * LivePriceComparisonCard: Reported Spot Price Comparison across Nearby Mandis.
 * Strictly separated from ML forecasts, synthetic buyer demand, and transport estimates.
 */
import React from 'react';
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  DatabaseZap,
  HelpCircle,
  Scale,
} from 'lucide-react';
import type { LivePriceComparison, LivePriceObservation, LiveQuoteFreshness } from '../types';
import { useLanguage } from '../i18n';
import { formatInr } from '../utils/currency';

interface LivePriceComparisonCardProps {
  comparison?: LivePriceComparison | null;
}

export const LivePriceComparisonCard: React.FC<LivePriceComparisonCardProps> = ({
  comparison,
}) => {
  const { t, translateCrop } = useLanguage();

  if (!comparison) {
    return null;
  }

  const formatUnit = (unit?: string | null) =>
    unit === 'INR/quintal' ? t('livePrices.rupeesPerQuintal') : unit || t('livePrices.noPriceDash');

  const renderFreshnessBadge = (obs: LivePriceObservation) => {
    const map: Record<
      LiveQuoteFreshness,
      { label: string; classes: string; icon: React.ReactNode }
    > = {
      CURRENT: {
        label: t('livePrices.freshCurrent'),
        classes:
          'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800',
        icon: <CheckCircle2 className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />,
      },
      DATED_LAST_KNOWN: {
        label:
          obs.ageDays !== null && obs.ageDays !== undefined
            ? `${t('livePrices.freshDatedLastKnown')} (${t('livePrices.ageDaysSuffix', { days: obs.ageDays })})`
            : t('livePrices.freshDatedLastKnown'),
        classes:
          'bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800',
        icon: <CalendarClock className="w-3 h-3 text-amber-600 dark:text-amber-400" />,
      },
      UNAVAILABLE: {
        label: t('livePrices.freshUnavailable'),
        classes:
          'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700',
        icon: <HelpCircle className="w-3 h-3 text-slate-500 dark:text-slate-400" />,
      },
    };
    const cfg = map[obs.freshness] || map.UNAVAILABLE;
    return (
      <span
        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-lg text-[11px] font-semibold border ${cfg.classes}`}
      >
        {cfg.icon}
        <span>{cfg.label}</span>
      </span>
    );
  };

  const renderQuotesTable = (rows: LivePriceObservation[]) => (
    <>
      {/* Mobile Stacked Quote Cards */}
      <div className="sm:hidden space-y-2.5">
        {rows.map((obs, idx) => (
          <div
            key={`mobile-quote-${obs.mandiId}-${obs.variety || 'none'}-${obs.grade || 'none'}-${obs.reportedDate || idx}`}
            className="rounded-2xl border border-earth-200 dark:border-slate-800 bg-white dark:bg-[#151c24] p-3.5 space-y-2 text-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="space-y-0.5 min-w-0">
                <div className="font-bold text-slate-900 dark:text-white">{obs.mandiName}</div>
                {obs.providerMarketName && (
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    {obs.providerMarketName}
                    {obs.providerMarketId ? ` (#${obs.providerMarketId})` : ''} • {obs.distanceKm} km
                  </div>
                )}
                <div className="text-[11px] text-slate-600 dark:text-slate-300">
                  {obs.variety || '—'} / {obs.grade || '—'}
                </div>
              </div>
              <div className="text-right shrink-0">
                <div className="font-bold text-slate-900 dark:text-white text-sm">
                  {formatInr(obs.modalPrice)}
                </div>
                <div className="text-[10px] font-mono text-slate-500 dark:text-slate-400">
                  {formatUnit(obs.unit)}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-earth-100 dark:border-slate-800 text-[11px]">
              <div>
                <span className="text-slate-500 dark:text-slate-400">
                  {t('livePrices.grossValueColumn')}:{' '}
                </span>
                <strong className="text-agri-700 dark:text-agri-300">
                  {formatInr(obs.estimatedGrossSaleValue)}
                </strong>
              </div>
              <div className="font-mono text-slate-700 dark:text-slate-300">
                {obs.reportedDate || t('livePrices.noPriceDash')}
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
              {renderFreshnessBadge(obs)}
              <span className="text-slate-500 dark:text-slate-400">
                {obs.source || t('livePrices.noPriceDash')}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Desktop 7-Column Quotes Table */}
      <div className="hidden sm:block overflow-x-auto border border-earth-200 dark:border-slate-800 rounded-2xl">
        <table className="w-full divide-y divide-earth-200 dark:divide-slate-800 text-[11.5px]">
          <thead className="bg-earth-50/70 dark:bg-slate-900/60 text-slate-600 dark:text-slate-300 text-[11px]">
            <tr>
              <th className="px-2.5 py-2.5 text-left font-bold">{t('livePrices.marketColumn')}</th>
              <th className="px-2 py-2.5 text-left font-bold">
                {t('livePrices.varietyGradeColumn')}
              </th>
              <th className="px-2 py-2.5 text-right font-bold whitespace-nowrap">
                {t('livePrices.modalPriceColumn')}
              </th>
              <th className="px-2 py-2.5 text-right font-bold whitespace-nowrap">
                {t('livePrices.rangeUnitColumn')}
              </th>
              <th className="px-2 py-2.5 text-right font-bold">
                {t('livePrices.grossValueColumn')}
              </th>
              <th className="px-2 py-2.5 text-left font-bold">
                {t('livePrices.dateFreshnessColumn')}
              </th>
              <th className="px-2.5 py-2.5 text-left font-bold">{t('livePrices.sourceColumn')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-earth-100 dark:divide-slate-800/70 bg-white dark:bg-[#151c24]">
            {rows.map((obs, idx) => (
              <tr
                key={`${obs.mandiId}-${obs.variety || 'none'}-${obs.grade || 'none'}-${obs.reportedDate || idx}`}
                className="hover:bg-earth-50/40 dark:hover:bg-slate-800/30 transition"
              >
                <td className="px-2.5 py-2.5 align-top">
                  <div className="font-bold text-slate-900 dark:text-white">{obs.mandiName}</div>
                  {obs.providerMarketName && (
                    <div className="text-[10.5px] text-slate-500 dark:text-slate-400">
                      {obs.providerMarketName}
                      {obs.providerMarketId ? ` (#${obs.providerMarketId})` : ''} • {obs.distanceKm} km
                    </div>
                  )}
                </td>
                <td className="px-2 py-2.5 align-top text-slate-700 dark:text-slate-300">
                  <span className="font-semibold">{obs.variety || '—'}</span>
                  <span className="text-slate-400 mx-1">/</span>
                  <span>{obs.grade || '—'}</span>
                </td>
                <td className="px-2 py-2.5 align-top text-right font-bold text-slate-900 dark:text-white text-xs sm:text-sm whitespace-nowrap">
                  {formatInr(obs.modalPrice)}
                </td>
                <td className="px-2 py-2.5 align-top text-right text-slate-600 dark:text-slate-300 whitespace-nowrap">
                  <div>
                    {formatInr(obs.minPrice)} – {formatInr(obs.maxPrice)}
                  </div>
                  <div className="text-[10.5px] text-slate-500 dark:text-slate-400 font-mono">
                    {formatUnit(obs.unit)}
                  </div>
                </td>
                <td className="px-2 py-2.5 align-top text-right font-bold text-agri-700 dark:text-agri-300 whitespace-nowrap">
                  {formatInr(obs.estimatedGrossSaleValue)}
                </td>
                <td className="px-2 py-2.5 align-top space-y-1">
                  <div className="font-mono font-semibold text-slate-800 dark:text-slate-200 whitespace-nowrap">
                    {obs.reportedDate || t('livePrices.noPriceDash')}
                  </div>
                  <div>{renderFreshnessBadge(obs)}</div>
                </td>
                <td className="px-2.5 py-2.5 align-top text-[10.5px] text-slate-600 dark:text-slate-300">
                  {obs.source || t('livePrices.noPriceDash')}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );

  const groupedObservationKeys = new Set<string>();
  comparison.comparableGroups.forEach((group) => {
    group.quotes.forEach((q) => {
      groupedObservationKeys.add(
        `${q.mandiId}|${q.variety || ''}|${q.grade || ''}|${q.reportedDate || ''}`
      );
    });
  });

  const availableUncompared = comparison.observations.filter(
    (obs) =>
      obs.freshness !== 'UNAVAILABLE' &&
      !groupedObservationKeys.has(
        `${obs.mandiId}|${obs.variety || ''}|${obs.grade || ''}|${obs.reportedDate || ''}`
      )
  );

  const unavailableMandis = comparison.observations.filter(
    (obs) => obs.freshness === 'UNAVAILABLE'
  );
  const hasOmittedUnitConvention = comparison.observations.some(
    (obs) =>
      obs.freshness !== 'UNAVAILABLE' &&
      (!obs.unitBasis || obs.unitBasis !== 'UPSTREAM_EXPLICIT')
  );
  const refreshFailed = comparison.refreshStatus?.status === 'FAILED';
  const showComparisonReason = !comparison.comparisonAvailable && comparison.unavailableReason &&
    (!refreshFailed || availableUncompared.length > 0);

  return (
    <section
      aria-label={t('livePrices.sectionTitle')}
      className="bg-white dark:bg-[#151c24] border border-earth-200 dark:border-slate-800 rounded-3xl p-4 sm:p-6 shadow-sm space-y-4"
    >
      {/* Card Header & Clear Scope Disclaimer */}
      <div className="flex flex-col md:flex-row md:items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <DatabaseZap className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
            <h2 className="text-lg font-bold text-slate-900 dark:text-white font-heading">
              {t('livePrices.sectionTitle')} — {translateCrop(comparison.commodityName)}
            </h2>
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
              {t('livePrices.scopeBadge')}
            </span>
          </div>
          <p className="text-xs text-slate-600 dark:text-slate-300 max-w-3xl">
            {t('livePrices.scopeNote')}
          </p>
          {hasOmittedUnitConvention && (
            <p className="text-[11px] font-medium text-amber-800 dark:text-amber-300 max-w-3xl">
              {t('livePrices.unitOmittedNote')}
            </p>
          )}
        </div>

        <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-earth-50 dark:bg-slate-800/80 border border-earth-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-200 shrink-0">
          <Scale className="w-3.5 h-3.5 text-agri-600 dark:text-agri-400" />
          <span>
            {t('livePrices.batchGrossNote', { qty: comparison.quantityQuintals })}
          </span>
        </div>
      </div>

      {/* Refresh Outage Alert if latest feed run failed */}
      {refreshFailed && (
        <div className="flex items-start gap-2.5 p-3 rounded-2xl bg-amber-50/80 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs text-amber-900 dark:text-amber-200">
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <p className="font-semibold">{t('livePrices.refreshOutageNotice')}</p>
        </div>
      )}

      {/* Explicit Unavailability Notice if < 2 Comparable Quotes */}
      {showComparisonReason && (
        <div className="flex items-start gap-2.5 p-3.5 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-900 dark:text-amber-200">
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <p className="font-medium leading-relaxed">{comparison.unavailableReason}</p>
        </div>
      )}

      {/* Comparable Quote Groups (>= 2 distinct markets matching crop/variety/grade/unit/date) */}
      {comparison.comparableGroups.map((group) => (
        <div key={group.groupKey} className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="font-bold text-slate-800 dark:text-slate-100">
              {t('livePrices.comparableGroupHeader', {
                count: group.comparableMandiCount,
              })}
              {' • '}
              {translateCrop(group.commodityName)}
              {group.variety ? ` (${group.variety}` : ''}
              {group.grade ? ` / ${group.grade})` : group.variety ? ')' : ''}
            </div>
            <div className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
              {formatUnit(group.unit)} • {group.reportedDateWindow}
            </div>
          </div>
          {renderQuotesTable(group.quotes)}
        </div>
      ))}

      {/* Available Observations Not Directly Comparable */}
      {availableUncompared.length > 0 && (
        <div className="space-y-2 pt-1">
          <div className="text-xs font-bold text-slate-700 dark:text-slate-200">
            {t('livePrices.uncomparedHeader')}
          </div>
          {renderQuotesTable(availableUncompared)}
        </div>
      )}

      {/* Active Nearby Markets Missing Quotes (still handle crop) */}
      {unavailableMandis.length > 0 && (
        <div className="pt-1 space-y-2">
          <div className="text-xs font-semibold text-slate-600 dark:text-slate-300">
            {t('livePrices.missingMandisHeader')}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
            {unavailableMandis.map((obs) => (
              <div
                key={`unavail-${obs.mandiId}`}
                className="flex items-start justify-between gap-2 p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800 text-xs"
              >
                <div>
                  <div className="font-semibold text-slate-800 dark:text-slate-200">
                    {obs.mandiName}
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    {obs.distanceKm} km •{' '}
                    {t('livePrices.missingMandiActiveNote', {
                      crop: translateCrop(comparison.commodityName),
                    })}
                  </div>
                </div>
                {renderFreshnessBadge(obs)}
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
};
