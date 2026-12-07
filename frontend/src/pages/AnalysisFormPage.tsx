/**
 * AnalysisFormPage Component: 5-Step Farmer-First Guided Input Experience.
 * SSOT Reference: 06_FRONTEND_CONTRACT.md, Prompt Section 12 "Redesign the Input Page".
 */
import React, { useState, useEffect } from 'react';
import type { State, District, Commodity, AnalysisRequest, AnalysisResult, CanonicalLocation, ResolvedLocation } from '../types';
import { apiClient } from '../api/client';
import { GeographySelector } from '../components/GeographySelector';
import { LocationPicker } from '../components/LocationPicker';
import { CommoditySelector } from '../components/CommoditySelector';
import { AnalysisLoadingModal } from '../components/AnalysisLoadingModal';
import { useLanguage } from '../i18n';
import {
  ArrowRight,
  AlertCircle,
  MapPin,
  Wheat,
  Scale,
  Compass,
  Sliders,
  Sprout,
} from 'lucide-react';

interface AnalysisFormPageProps {
  onAnalysisComplete: (result: AnalysisResult) => void;
}

const RADIUS_OPTIONS = [50, 100, 120, 150, 200, 300];

export const AnalysisFormPage: React.FC<AnalysisFormPageProps> = ({
  onAnalysisComplete,
}) => {
  const { t, translateCrop } = useLanguage();
  const [states, setStates] = useState<State[]>([]);
  const [districts, setDistricts] = useState<District[]>([]);
  const [commodities, setCommodities] = useState<Commodity[]>([]);

  // Single Canonical Location Context (SSOT for geographic inputs)
  const [location, setLocation] = useState<CanonicalLocation>({
    stateId: 'maharashtra',
    districtId: 'pune',
    latitude: 18.52,
    longitude: 73.85,
    displayName: 'Pune, Maharashtra',
    source: 'PRESET',
    resolutionStatus: 'RESOLVED',
  });

  // Incrementing version token to invalidate stale async GPS resolutions on manual changes
  const locationVersionRef = React.useRef<number>(0);

  const [selectedCommodityId, setSelectedCommodityId] = useState<string>('onion');
  const [quantityQuintals, setQuantityQuintals] = useState<number>(25);
  const [radiusKm, setRadiusKm] = useState<number>(120);
  const [customTransportRate, setCustomTransportRate] = useState<string>('');
  const [otherCostPerQuintal, setOtherCostPerQuintal] = useState<string>('');
  const [demoMode, setDemoMode] = useState<boolean>(false);

  const [loadingStates, setLoadingStates] = useState<boolean>(true);
  const [loadingDistricts, setLoadingDistricts] = useState<boolean>(false);
  const [loadingCommodities, setLoadingCommodities] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Load state and crop catalogs on initial mount
  useEffect(() => {
    async function initCatalog() {
      try {
        const [statesData, commoditiesData] = await Promise.all([
          apiClient.getStates(),
          apiClient.getCommodities(),
        ]);
        setStates(statesData);
        setCommodities(commoditiesData);
        setLoadingStates(false);
        setLoadingCommodities(false);

        const dists = await apiClient.getDistricts('maharashtra');
        setDistricts(dists);
      } catch (err: any) {
        setErrorMsg(t('form.validations.failedCatalogs', { error: err.message }));
        setLoadingStates(false);
        setLoadingCommodities(false);
      }
    }
    initCatalog();
  }, [t]);

  const handleSelectState = async (stateId: string) => {
    // Invalidate any in-flight GPS resolution
    locationVersionRef.current += 1;
    setLoadingDistricts(true);
    try {
      const dists = await apiClient.getDistricts(stateId);
      setDistricts(dists);
      const targetState = states.find((s) => s.stateId === stateId);
      const firstDist = dists[0];
      if (firstDist) {
        setLocation({
          stateId,
          districtId: firstDist.districtId,
          latitude: firstDist.latitude ?? 18.52,
          longitude: firstDist.longitude ?? 73.85,
          displayName: `${firstDist.districtName}, ${targetState?.stateName || stateId}`,
          source: 'MANUAL',
          resolutionStatus: 'RESOLVED',
        });
      } else {
        setLocation((prev) => ({
          ...prev,
          stateId,
          districtId: '',
          source: 'MANUAL',
        }));
      }
    } catch (err: any) {
      setErrorMsg(t('form.validations.failedDistricts', { error: err.message }));
    } finally {
      setLoadingDistricts(false);
    }
  };

  const handleSelectDistrict = (districtId: string) => {
    // Invalidate any in-flight GPS resolution
    locationVersionRef.current += 1;
    const dist = districts.find((d) => d.districtId === districtId);
    const targetState = states.find((s) => s.stateId === location.stateId);
    if (dist) {
      setLocation({
        stateId: location.stateId,
        districtId: dist.districtId,
        latitude: dist.latitude ?? location.latitude,
        longitude: dist.longitude ?? location.longitude,
        displayName: `${dist.districtName}, ${targetState?.stateName || location.stateId}`,
        source: 'MANUAL',
        resolutionStatus: 'RESOLVED',
      });
    } else {
      setLocation((prev) => ({
        ...prev,
        districtId,
        source: 'MANUAL',
      }));
    }
  };

  const handleGpsStart = (): number => {
    locationVersionRef.current += 1;
    return locationVersionRef.current;
  };

  const handleGpsResolved = (resolved: ResolvedLocation, versionToken: number) => {
    // Reject stale GPS resolution if user changed state or district while GPS was in flight
    if (versionToken !== locationVersionRef.current) {
      return;
    }

    if (resolved.inSupportedRegion && resolved.stateId && resolved.districtId) {
      if (resolved.stateId !== location.stateId) {
        apiClient.getDistricts(resolved.stateId).then((dists) => setDistricts(dists)).catch(() => {});
      }
      setLocation({
        stateId: resolved.stateId,
        districtId: resolved.districtId,
        latitude: resolved.latitude,
        longitude: resolved.longitude,
        displayName: resolved.displayName,
        source: 'GPS',
        resolutionStatus: 'RESOLVED',
        distanceKm: resolved.distanceKm,
      });
    }
  };

  const handleApplyDemoPreset = async (preset: {
    stateId: string;
    districtId: string;
    lat: number;
    lon: number;
    commodityId: string;
    quantityQuintals: number;
    radiusKm: number;
  }) => {
    // Invalidate any in-flight GPS resolution
    locationVersionRef.current += 1;
    setSelectedCommodityId(preset.commodityId);
    setQuantityQuintals(preset.quantityQuintals);
    setRadiusKm(preset.radiusKm);

    try {
      const dists = await apiClient.getDistricts(preset.stateId);
      setDistricts(dists);
    } catch {
      // fallback
    }

    setLocation({
      stateId: preset.stateId,
      districtId: preset.districtId,
      latitude: preset.lat,
      longitude: preset.lon,
      displayName: `${preset.districtId.toUpperCase()}, ${preset.stateId.toUpperCase()}`,
      source: 'PRESET',
      resolutionStatus: 'RESOLVED',
    });
  };

  const handleCoordinatesChange = (lat: number, lon: number) => {
    // Invalidate any in-flight GPS resolution
    locationVersionRef.current += 1;
    setLocation((prev) => ({
      ...prev,
      latitude: lat,
      longitude: lon,
      source: 'MANUAL',
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!location.stateId || !location.districtId || !selectedCommodityId) {
      setErrorMsg(t('form.validations.selectStateDistrictCrop'));
      return;
    }
    if (quantityQuintals <= 0) {
      setErrorMsg(t('form.validations.quantityPositive'));
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);

    const parsedOtherCost = otherCostPerQuintal.trim() !== '' ? parseFloat(otherCostPerQuintal) : undefined;
    const payload: AnalysisRequest = {
      stateId: location.stateId,
      districtId: location.districtId,
      latitude: location.latitude,
      longitude: location.longitude,
      commodityId: selectedCommodityId,
      quantityQuintals,
      radiusKm,
      transportRatePerQuintalPerKm: customTransportRate
        ? parseFloat(customTransportRate)
        : undefined,
      otherCostPerQuintal:
        parsedOtherCost !== undefined && !Number.isNaN(parsedOtherCost) && parsedOtherCost >= 0
          ? parsedOtherCost
          : undefined,
      demoMode,
    };

    try {
      const result = await apiClient.runAnalysis(payload);
      // Give users a brief moment to experience the intelligent progress indicator
      setTimeout(() => {
        onAnalysisComplete(result);
        setSubmitting(false);
      }, 700);
    } catch (err: any) {
      setErrorMsg(err.message || t('form.validations.analysisFailed'));
      setSubmitting(false);
    }
  };

  const currentCrop = commodities.find((c) => c.commodityId === selectedCommodityId);

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Animated Loading Overlay */}
      {submitting && (
        <AnalysisLoadingModal commodityName={currentCrop ? translateCrop(currentCrop.commodityName) : 'Crop'} />
      )}

      {/* Hero Title & Value Proposition */}
      <div className="text-center space-y-2 pt-1">
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold bg-agri-100 dark:bg-agri-950/70 text-agri-800 dark:text-agri-300 border border-agri-200 dark:border-agri-800">
          <Sprout className="w-3.5 h-3.5 text-agri-600 dark:text-agri-400" />
          {t('form.badge')}
        </span>
        <h1 className="text-2xl sm:text-3xl lg:text-4xl font-extrabold text-slate-900 dark:text-white tracking-tight font-heading">
          {t('form.heroTitle')}
        </h1>
        <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400 max-w-xl mx-auto leading-relaxed">
          {t('form.heroSubtitle')}
        </p>
      </div>

      {errorMsg && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 rounded-2xl flex items-center gap-3 text-rose-800 dark:text-rose-300 text-xs sm:text-sm shadow-xs">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* 5-Step Guided Form Card */}
      <form
        onSubmit={handleSubmit}
        className="bg-white dark:bg-[#151c24] rounded-3xl border border-earth-200 dark:border-slate-800 shadow-sm p-5 sm:p-7 space-y-6"
      >
        {/* Step 1: Where are you? */}
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-agri-700 dark:text-agri-400">
            <MapPin className="w-4 h-4 text-agri-600 dark:text-agri-400" />
            <span>{t('form.step1Title')}</span>
          </div>

          <GeographySelector
            states={states}
            districts={districts}
            selectedStateId={location.stateId}
            selectedDistrictId={location.districtId}
            loadingStates={loadingStates}
            loadingDistricts={loadingDistricts}
            onSelectState={handleSelectState}
            onSelectDistrict={handleSelectDistrict}
          />

          <LocationPicker
            location={location}
            onCoordinatesChange={handleCoordinatesChange}
            onGpsStart={handleGpsStart}
            onGpsResolved={handleGpsResolved}
            onApplyDemoPreset={handleApplyDemoPreset}
          />
        </div>

        {/* Step 2: What are you selling? */}
        <div className="space-y-4 pt-4 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-agri-700 dark:text-agri-400">
            <Wheat className="w-4 h-4 text-agri-600 dark:text-agri-400" />
            <span>{t('form.step2Title')}</span>
          </div>

          <CommoditySelector
            commodities={commodities}
            selectedCommodityId={selectedCommodityId}
            loading={loadingCommodities}
            onSelectCommodity={setSelectedCommodityId}
          />
        </div>

        {/* Step 3: How much? & Step 4: How far can you travel? */}
        <div className="space-y-4 pt-4 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-agri-700 dark:text-agri-400">
            <Scale className="w-4 h-4 text-agri-600 dark:text-agri-400" />
            <span>{t('form.step3Title')}</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('form.harvestQuantityLabel')}
              </label>
              <div className="relative">
                <input
                  id="quantity-input"
                  type="number"
                  min="0.1"
                  step="0.1"
                  value={quantityQuintals}
                  onChange={(e) => setQuantityQuintals(parseFloat(e.target.value) || 0)}
                  className="w-full px-3.5 py-2.5 bg-earth-50/70 dark:bg-slate-900/80 border border-earth-200 dark:border-slate-700 rounded-xl text-sm font-bold text-slate-900 dark:text-slate-100 focus:ring-2 focus:ring-agri-500 focus:bg-white dark:focus:bg-[#151c24] transition"
                  required
                />
                <span className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-xs text-slate-400 font-medium">
                  {t('form.harvestQuantityUnit')}
                </span>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1 flex items-center gap-1">
                <Sliders className="w-3.5 h-3.5 text-slate-400" />
                <span>{t('form.customTransportLabel')}</span>
              </label>
              <input
                id="transport-rate-input"
                type="number"
                step="0.1"
                min="0.1"
                placeholder={t('form.customTransportPlaceholder')}
                value={customTransportRate}
                onChange={(e) => setCustomTransportRate(e.target.value)}
                className="w-full px-3.5 py-2.5 bg-earth-50/70 dark:bg-slate-900/80 border border-earth-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-slate-100 focus:ring-2 focus:ring-agri-500 focus:bg-white dark:focus:bg-[#151c24] transition"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1 flex items-center gap-1">
                <Sliders className="w-3.5 h-3.5 text-slate-400" />
                <span>{t('form.otherCostLabel')}</span>
              </label>
              <input
                id="other-cost-input"
                type="number"
                step="1"
                min="0"
                placeholder={t('form.otherCostPlaceholder')}
                value={otherCostPerQuintal}
                onChange={(e) => setOtherCostPerQuintal(e.target.value)}
                className="w-full px-3.5 py-2.5 bg-earth-50/70 dark:bg-slate-900/80 border border-earth-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-slate-100 focus:ring-2 focus:ring-agri-500 focus:bg-white dark:focus:bg-[#151c24] transition"
              />
            </div>
          </div>

          {/* Step 4: Search Radius Pills */}
          <div className="pt-2">
            <div className="flex items-center justify-between mb-1.5">
              <label className="text-xs font-bold uppercase tracking-wider text-agri-700 dark:text-agri-400 flex items-center gap-1.5">
                <Compass className="w-4 h-4 text-agri-600 dark:text-agri-400" aria-hidden="true" />
                <span>{t('form.step4Title', { radius: radiusKm })}</span>
              </label>
              <span className="text-[11px] font-medium text-slate-600 dark:text-slate-300">{t('form.maxRadiusNote')}</span>
            </div>

            <div className="flex flex-wrap gap-2" role="group" aria-label={t('form.step4Title', { radius: radiusKm })}>
              {RADIUS_OPTIONS.map((r) => (
                <button
                  key={r}
                  type="button"
                  aria-pressed={radiusKm === r}
                  onClick={() => setRadiusKm(r)}
                  className={`px-3.5 py-2 rounded-xl text-xs font-bold transition duration-150 cursor-pointer shadow-2xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-500 ${
                    radiusKm === r
                      ? 'bg-agri-700 text-white shadow-sm ring-1 ring-agri-700'
                      : 'bg-earth-100 dark:bg-slate-800 text-slate-800 dark:text-slate-200 hover:bg-earth-200 dark:hover:bg-slate-700'
                  }`}
                >
                  {r} {t('form.kmUnit')}
                </button>
              ))}
            </div>
          </div>

          {/* Explicit Opt-In for Legacy Seeded Demo Scenarios (Off by default) */}
          <div className="pt-2 border-t border-earth-200/70 dark:border-slate-800">
            <label className="flex items-start gap-3 p-3 rounded-2xl bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200/80 dark:border-amber-900/60 cursor-pointer">
              <input
                id="demo-mode-toggle"
                type="checkbox"
                checked={demoMode}
                onChange={(e) => setDemoMode(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-amber-400 text-amber-600 focus:ring-amber-500"
              />
              <div className="text-xs space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-900 dark:text-white">
                    {t('form.demoModeLabel')}
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-amber-200/70 dark:bg-amber-900/70 text-amber-900 dark:text-amber-200">
                    {t('form.demoModeBadge')}
                  </span>
                </div>
                <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">
                  {t('form.demoModeDesc')}
                </p>
              </div>
            </label>
          </div>
        </div>

        {/* Big Action CTA Button */}
        <div className="pt-3">
          <button
            id="run-analysis-button"
            type="submit"
            disabled={submitting}
            className="w-full py-4 px-6 bg-agri-700 hover:bg-agri-800 active:scale-[0.99] text-white font-extrabold rounded-2xl shadow-lg shadow-agri-900/20 flex items-center justify-center gap-2.5 text-base transition-all duration-150 cursor-pointer disabled:opacity-50 font-heading"
          >
            <span>{t('form.ctaButton')}</span>
            <ArrowRight className="w-5 h-5" />
          </button>
        </div>
      </form>
    </div>
  );
};

