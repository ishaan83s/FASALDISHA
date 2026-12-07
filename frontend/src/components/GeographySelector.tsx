/**
 * GeographySelector Component: Dynamic State and District cascading selector.
 * SSOT Reference: 06_FRONTEND_CONTRACT.md Section 1
 */
import React from 'react';
import type { State, District } from '../types';
import { useLanguage } from '../i18n';

interface GeographySelectorProps {
  states: State[];
  districts: District[];
  selectedStateId: string;
  selectedDistrictId: string;
  loadingStates: boolean;
  loadingDistricts: boolean;
  onSelectState: (stateId: string) => void;
  onSelectDistrict: (districtId: string) => void;
}

export const GeographySelector: React.FC<GeographySelectorProps> = ({
  states,
  districts,
  selectedStateId,
  selectedDistrictId,
  loadingStates,
  loadingDistricts,
  onSelectState,
  onSelectDistrict,
}) => {
  const { t, translateState, translateDistrict } = useLanguage();
  const selectedState = states.find((s) => s.stateId === selectedStateId);
  const selectedDistrict = districts.find((d) => d.districtId === selectedDistrictId);
  const isUnmappedState =
    Boolean(selectedState) &&
    (selectedState?.coverageStatus === 'NOT_MAPPED_IN_CATALOG' ||
      (selectedState?.mandiCount === 0 && !loadingDistricts));

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-1">
            {t('geography.stateLabel')}
          </label>
          <select
            id="state-select"
            value={selectedStateId}
            onChange={(e) => onSelectState(e.target.value)}
            disabled={loadingStates}
            className="w-full px-3 py-2.5 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-700 rounded-xl shadow-sm focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 text-gray-900 dark:text-gray-100 transition duration-150"
          >
            <option value="" disabled>
              {loadingStates ? t('geography.loadingStates') : t('geography.selectStatePrompt')}
            </option>
            {states.map((s) => {
              const suffix =
                s.coverageStatus === 'NOT_MAPPED_IN_CATALOG'
                  ? ` — ${t('geography.noMandiCoverageSelect')}`
                  : typeof s.mandiCount === 'number' && s.mandiCount > 0
                  ? ` (${t('geography.verifiedMandisShort', { count: s.mandiCount })})`
                  : '';
              return (
                <option key={s.stateId} value={s.stateId}>
                  {translateState(s.stateName)}{suffix}
                </option>
              );
            })}
          </select>
          <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
            {t('geography.coordinateSearchNote')}
          </p>
        </div>

        <div>
          <label className="block text-sm font-semibold text-gray-700 dark:text-gray-300 mb-1">
            {t('geography.districtLabel')}
          </label>
          <select
            id="district-select"
            value={selectedDistrictId}
            onChange={(e) => onSelectDistrict(e.target.value)}
            disabled={!selectedStateId || loadingDistricts || isUnmappedState}
            className="w-full px-3 py-2.5 bg-white dark:bg-gray-800 border border-gray-300 dark:border-gray-700 rounded-xl shadow-sm focus:ring-2 focus:ring-emerald-500 focus:border-emerald-500 text-gray-900 dark:text-gray-100 transition duration-150 disabled:opacity-50"
          >
            <option value="" disabled>
              {!selectedStateId
                ? t('geography.selectStateFirst')
                : loadingDistricts
                ? t('geography.loadingDistricts')
                : isUnmappedState
                ? t('geography.noDistrictsMappedPrompt')
                : t('geography.selectDistrictPrompt')}
            </option>
            {districts.map((d) => (
              <option key={d.districtId} value={d.districtId}>
                {translateDistrict(d.districtName)}
                {typeof d.mandiCount === 'number' && d.mandiCount > 0
                  ? ` (${t('geography.verifiedMandisShort', { count: d.mandiCount })})`
                  : ''}
              </option>
            ))}
          </select>
          {selectedDistrict && typeof selectedDistrict.mandiCount === 'number' && (
            <p className="mt-1 text-xs text-emerald-700 dark:text-emerald-300 font-medium">
              {t('geography.districtCoverageSummary', {
                mandiCount: selectedDistrict.mandiCount,
                quoteCount: selectedDistrict.liveQuoteCount ?? 0,
              })}
            </p>
          )}
        </div>
      </div>

      {isUnmappedState && selectedState && (
        <div
          id="catalog-unmapped-coverage-banner"
          className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-900 dark:text-amber-200"
        >
          <span className="font-bold">{t('geography.noMandiCoverageTitle')}: </span>
          {t('geography.noMandiCoverageNotice', { state: translateState(selectedState.stateName) })}
        </div>
      )}
    </div>
  );
};

