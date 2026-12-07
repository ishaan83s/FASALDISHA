/**
 * MandiLocationRadarMap Component: Honest Spatial Proximity & Net-Return Scan.
 *
 * Explicitly distinguishes decorative spatial sweep animation from genuine live
 * meteorological radar imagery (which requires a permitted real radar provider feed).
 * Supports both Normal Mode (`liveMarketDecision` / `livePriceComparison`) and Demo Mode (`candidates`).
 */
import React, { useEffect, useMemo, useState } from 'react';
import type {
  CandidateMandi,
  FarmerContext,
  LiveMarketDecision,
  LivePriceComparison,
  LiveQuoteFreshness,
} from '../types';
import { useLanguage } from '../i18n';
import { formatInr } from '../utils/currency';
import { Compass, Pause, Play, Radio } from 'lucide-react';

interface MandiLocationRadarMapProps {
  farmerContext: FarmerContext;
  candidates?: CandidateMandi[];
  recommendedMandiId?: string;
  liveMarketDecision?: LiveMarketDecision | null;
  livePriceComparison?: LivePriceComparison | null;
  demoMode?: boolean;
}

interface SpatialMarketPoint {
  mandiId: string;
  mandiName: string;
  latitude?: number | null;
  longitude?: number | null;
  distanceKm: number;
  rank: number;
  isRecommended: boolean;
  hasQuote: boolean;
  modalPrice?: number | null;
  estimatedCost?: number | null;
  netProceeds?: number | null;
  grossValue?: number | null;
  reportedDate?: string | null;
  freshness?: LiveQuoteFreshness | null;
  source?: string | null;
  varietyGrade?: string | null;
  statusReason?: string | null;
}

export const MandiLocationRadarMap: React.FC<MandiLocationRadarMapProps> = ({
  farmerContext,
  candidates = [],
  recommendedMandiId,
  liveMarketDecision,
  livePriceComparison,
  demoMode = false,
}) => {
  const { t } = useLanguage();
  const [selectedMandiId, setSelectedMandiId] = useState<string | null>(null);
  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return false;
    }
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  });
  const [isScanPlaying, setIsScanPlaying] = useState<boolean>(true);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
      return;
    }
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = (event: MediaQueryListEvent) => setPrefersReducedMotion(event.matches);
    mediaQuery.addEventListener('change', onChange);
    return () => mediaQuery.removeEventListener('change', onChange);
  }, []);

  const radiusKm = farmerContext.radiusKm || 100;
  const farmerLat = Number(farmerContext.latitude) || 18.5204;
  const farmerLng = Number(farmerContext.longitude) || 73.8567;
  const animateScan = isScanPlaying && !prefersReducedMotion;

  const { points, hasMissingCoords } = useMemo(() => {
    if (demoMode && candidates.length > 0) {
      const mapped: SpatialMarketPoint[] = candidates.map((c) => ({
        mandiId: c.mandi.mandiId,
        mandiName: c.mandi.mandiName,
        latitude: c.mandi.latitude,
        longitude: c.mandi.longitude,
        distanceKm: c.distanceKm,
        rank: c.rank,
        isRecommended: c.mandi.mandiId === recommendedMandiId || c.rank === 1,
        hasQuote: true,
        modalPrice: c.currentPrice,
        estimatedCost: c.totalTransportCost,
        netProceeds: c.riskAdjustedReturn,
        grossValue: null,
        reportedDate: null,
        freshness: null,
        source: null,
        varietyGrade: null,
        statusReason: null,
      }));
      return {
        points: mapped,
        hasMissingCoords: mapped.some(
          (p) => typeof p.latitude !== 'number' || typeof p.longitude !== 'number'
        ),
      };
    }

    if (
      liveMarketDecision?.decisionSupported &&
      liveMarketDecision.rankedOptions &&
      liveMarketDecision.rankedOptions.length > 0
    ) {
      const mapped: SpatialMarketPoint[] = liveMarketDecision.rankedOptions.map((opt) => ({
        mandiId: opt.mandiId,
        mandiName: opt.mandiName,
        latitude: opt.latitude,
        longitude: opt.longitude,
        distanceKm: opt.distanceKm,
        rank: opt.rank,
        isRecommended: Boolean(opt.isBestSupported || opt.rank === 1),
        hasQuote: true,
        modalPrice: opt.modalPrice,
        estimatedCost: opt.totalEstimatedCost,
        netProceeds: opt.estimatedNetProceeds,
        grossValue: opt.estimatedGrossValue,
        reportedDate: opt.reportedDate,
        freshness: opt.freshness,
        source: opt.source,
        varietyGrade: [opt.variety, opt.grade].filter(Boolean).join(' / ') || null,
        statusReason: null,
      }));
      return {
        points: mapped,
        hasMissingCoords: mapped.some(
          (p) => typeof p.latitude !== 'number' || typeof p.longitude !== 'number'
        ),
      };
    }

    const obsList = livePriceComparison?.observations || [];
    const seen = new Set<string>();
    const dedupedObs = obsList.filter((obs) => {
      if (seen.has(obs.mandiId)) return false;
      seen.add(obs.mandiId);
      return true;
    });
    const mapped: SpatialMarketPoint[] = dedupedObs.slice(0, 8).map((obs, idx) => ({
      mandiId: obs.mandiId,
      mandiName: obs.mandiName,
      latitude: obs.latitude,
      longitude: obs.longitude,
      distanceKm: obs.distanceKm,
      rank: idx + 1,
      isRecommended: false,
      hasQuote: obs.freshness !== 'UNAVAILABLE' && obs.modalPrice != null,
      modalPrice: obs.modalPrice,
      estimatedCost: null,
      netProceeds: null,
      grossValue: obs.estimatedGrossSaleValue,
      reportedDate: obs.reportedDate,
      freshness: obs.freshness,
      source: obs.source,
      varietyGrade: [obs.variety, obs.grade].filter(Boolean).join(' / ') || null,
      statusReason: obs.statusReason,
    }));
    return {
      points: mapped,
      hasMissingCoords: mapped.some(
        (p) => typeof p.latitude !== 'number' || typeof p.longitude !== 'number'
      ),
    };
  }, [demoMode, candidates, recommendedMandiId, liveMarketDecision, livePriceComparison]);

  const svgSize = 340;
  const center = svgSize / 2;
  const maxPixelRadius = center - 38;

  const distanceRings = [
    { fraction: 0.333, km: Math.round(radiusKm / 3) },
    { fraction: 0.666, km: Math.round((radiusKm * 2) / 3) },
    { fraction: 1.0, km: Math.round(radiusKm) },
  ];

  const placedPoints = useMemo(() => {
    const projectPoint = (point: SpatialMarketPoint, index: number, total: number) => {
      const safeDist = Number.isFinite(point.distanceKm) ? Math.max(0, point.distanceKm) : 10;
      const effectiveDist = Math.min(safeDist, radiusKm);
      const minStandOff = 44;
      const r =
        minStandOff + (effectiveDist / Math.max(radiusKm, 1)) * (maxPixelRadius - minStandOff);

      let angle: number;
      if (
        typeof point.latitude === 'number' &&
        typeof point.longitude === 'number' &&
        Number.isFinite(point.latitude) &&
        Number.isFinite(point.longitude)
      ) {
        const dLat = (point.latitude - farmerLat) * 111.0;
        const dLng = (point.longitude - farmerLng) * 111.0 * Math.cos((farmerLat * Math.PI) / 180);
        angle = dLat === 0 && dLng === 0 ? Math.PI / 4 : Math.atan2(dLat, dLng);
      } else {
        angle = Math.PI / 3 + (index * 2 * Math.PI) / Math.max(total, 1);
      }

      const rawX = center + r * Math.cos(angle);
      const rawY = center - r * Math.sin(angle);
      return {
        x: Math.max(42, Math.min(svgSize - 42, rawX)),
        y: Math.max(42, Math.min(svgSize - 30, rawY)),
        r,
        angle,
      };
    };

    const initial = points.map((p, idx) => ({
      point: p,
      ...projectPoint(p, idx, points.length),
    }));
    const minSep = 48;
    for (let pass = 0; pass < 4; pass += 1) {
      for (let i = 0; i < initial.length; i += 1) {
        for (let j = i + 1; j < initial.length; j += 1) {
          const a = initial[i];
          const b = initial[j];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const dist = Math.hypot(dx, dy);
          if (dist < minSep) {
            const push = (minSep - dist) / 2 + 2;
            const ang = dist > 0.5 ? Math.atan2(dy, dx) : b.angle;
            b.x = Math.max(44, Math.min(svgSize - 44, b.x + Math.cos(ang) * push));
            b.y = Math.max(44, Math.min(svgSize - 32, b.y + Math.sin(ang) * push));
            if (Math.hypot(a.x - center, a.y - center) < 42) {
              const outAng = Math.atan2(a.y - center, a.x - center);
              a.x = Math.max(44, Math.min(svgSize - 44, center + Math.cos(outAng) * 44));
              a.y = Math.max(44, Math.min(svgSize - 32, center + Math.sin(outAng) * 44));
            }
          }
        }
      }
    }
    return initial;
  }, [points, farmerLat, farmerLng, radiusKm, center, maxPixelRadius, svgSize]);

  const recommendedPoint =
    points.find((p) => p.isRecommended) || points[0] || null;
  const selectedPoint = points.find((p) => p.mandiId === selectedMandiId) || null;
  const activePoint = selectedPoint || recommendedPoint;

  const handleToggleSelect = (mandiId: string) => {
    setSelectedMandiId((prev) => (prev === mandiId ? null : mandiId));
  };

  return (
    <section
      aria-label={t('radar.title')}
      className="bg-white dark:bg-[#151c24] border border-earth-200 dark:border-slate-800 rounded-3xl p-4 sm:p-5 shadow-sm space-y-3"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-slate-100 dark:border-slate-800">
        <div className="flex items-start gap-2.5 min-w-0">
          <Compass className="w-5 h-5 text-agri-600 dark:text-agri-400 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="min-w-0">
            <h3 className="text-base font-bold text-slate-900 dark:text-white font-heading leading-snug">
              {t('radar.title')}
            </h3>
            <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">
              {t('radar.subtitle', { radius: radiusKm })}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {!prefersReducedMotion && points.length > 0 && (
            <button
              type="button"
              onClick={() => setIsScanPlaying((prev) => !prev)}
              aria-label={animateScan ? t('radar.pauseScan') : t('radar.playScan')}
              title={animateScan ? t('radar.pauseScan') : t('radar.playScan')}
              className="p-1.5 rounded-lg bg-earth-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 hover:bg-earth-200 dark:hover:bg-slate-700 border border-earth-200 dark:border-slate-700 transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-500"
            >
              {animateScan ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            </button>
          )}
          <span className="text-xs font-bold px-2.5 py-1 rounded-lg bg-earth-100 dark:bg-slate-800 text-slate-800 dark:text-slate-200 border border-earth-200 dark:border-slate-700">
            {t('radar.marketsCount', { count: points.length })}
          </span>
        </div>
      </div>

      {/* Explicit Honesty Badge: Decorative Spatial Scan vs Genuine Weather Radar */}
      <div className="flex items-center justify-center">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-semibold bg-slate-100 dark:bg-slate-900 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
          <Radio className="w-3 h-3 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
          <span>{t('radar.decorativeBadge')}</span>
        </span>
      </div>

      {/* Interactive Map Visual Area */}
      {points.length === 0 ? (
        <div className="p-6 text-center rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-300">
          {t('radar.emptyState', { radius: radiusKm })}
        </div>
      ) : (
        <div className="relative w-full aspect-square max-w-[340px] mx-auto bg-earth-50/70 dark:bg-slate-950/75 rounded-2xl border border-earth-200 dark:border-slate-800 overflow-hidden flex items-center justify-center p-2">
          <svg
            viewBox={`0 0 ${svgSize} ${svgSize}`}
            role="img"
            aria-label={t('radar.title')}
            className="w-full h-full select-none"
          >
            {/* Compass axes */}
            <line
              x1={center}
              y1={16}
              x2={center}
              y2={svgSize - 16}
              stroke="currentColor"
              className="text-slate-200 dark:text-slate-800"
              strokeDasharray="3 3"
            />
            <line
              x1={16}
              y1={center}
              x2={svgSize - 16}
              y2={center}
              stroke="currentColor"
              className="text-slate-200 dark:text-slate-800"
              strokeDasharray="3 3"
            />
            <text x={center} y={13} textAnchor="middle" className="text-[8px] font-bold fill-slate-400">N</text>
            <text x={svgSize - 10} y={center + 3} textAnchor="middle" className="text-[8px] font-bold fill-slate-400">E</text>
            <text x={center} y={svgSize - 5} textAnchor="middle" className="text-[8px] font-bold fill-slate-400">S</text>
            <text x={10} y={center + 3} textAnchor="middle" className="text-[8px] font-bold fill-slate-400">W</text>

            {/* Concentric Distance Rings */}
            {distanceRings.map((ring) => {
              const r = maxPixelRadius * ring.fraction;
              return (
                <g key={`ring-${ring.km}`}>
                  <circle
                    cx={center}
                    cy={center}
                    r={r}
                    fill="none"
                    stroke="currentColor"
                    className={
                      ring.fraction === 1.0
                        ? 'text-emerald-500/75 dark:text-emerald-700/85'
                        : 'text-slate-300 dark:text-slate-800'
                    }
                    strokeWidth={ring.fraction === 1.0 ? 1.5 : 1}
                    strokeDasharray={ring.fraction === 1.0 ? 'none' : '4 4'}
                  />
                  <text
                    x={center + 4}
                    y={center - r + 11}
                    className="text-[9px] fill-slate-500 dark:fill-slate-400 font-mono select-none pointer-events-none"
                  >
                    {ring.km} km
                  </text>
                </g>
              );
            })}

            {/* Decorative Sweep Layer (explicitly non-weather, pauses cleanly on reduced motion / toggle) */}
            {animateScan && (
              <g
                className="animate-[spin_10s_linear_infinite] motion-reduce:animate-none pointer-events-none"
                style={{ transformOrigin: `${center}px ${center}px` }}
              >
                <defs>
                  <linearGradient id="radarSweepGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#10b981" stopOpacity="0.16" />
                    <stop offset="100%" stopColor="#10b981" stopOpacity="0.0" />
                  </linearGradient>
                </defs>
                <path
                  d={`M ${center} ${center} L ${center + maxPixelRadius} ${center} A ${maxPixelRadius} ${maxPixelRadius} 0 0 1 ${center + maxPixelRadius * 0.707} ${center + maxPixelRadius * 0.707} Z`}
                  fill="url(#radarSweepGradient)"
                />
                <line
                  x1={center}
                  y1={center}
                  x2={center + maxPixelRadius}
                  y2={center}
                  stroke="#10b981"
                  strokeWidth={1}
                  strokeOpacity={0.35}
                />
              </g>
            )}

            {/* Straight-Line Proximity Vectors */}
            {placedPoints.map(({ point: p, x, y }) => {
              const isSelected = p.mandiId === activePoint?.mandiId;
              return (
                <g key={`vec-${p.mandiId}`}>
                  {p.isRecommended && (
                    <line
                      x1={center}
                      y1={center}
                      x2={x}
                      y2={y}
                      stroke="#10b981"
                      strokeWidth={5}
                      strokeOpacity={0.22}
                      strokeLinecap="round"
                    />
                  )}
                  <line
                    x1={center}
                    y1={center}
                    x2={x}
                    y2={y}
                    stroke={
                      p.isRecommended
                        ? '#059669'
                        : isSelected
                        ? '#2563eb'
                        : p.hasQuote
                        ? '#475569'
                        : '#94a3b8'
                    }
                    strokeWidth={p.isRecommended ? 2.5 : isSelected ? 2 : 1.25}
                    strokeDasharray={p.isRecommended ? 'none' : isSelected ? '4 2' : '3 3'}
                    strokeOpacity={p.isRecommended ? 0.95 : isSelected ? 0.85 : 0.55}
                    strokeLinecap="round"
                  />
                </g>
              );
            })}

            {/* Center: Farm Origin */}
            <g key="farmer-origin">
              <circle cx={center} cy={center} r={14} fill="#10b981" fillOpacity={0.18} />
              <circle
                cx={center}
                cy={center}
                r={7.5}
                className="fill-emerald-600 dark:fill-emerald-400 stroke-white dark:stroke-slate-900"
                strokeWidth={2}
              />
              <text
                x={center}
                y={center + 19}
                textAnchor="middle"
                className="text-[10px] font-bold fill-slate-800 dark:fill-slate-200 select-none pointer-events-none"
              >
                {t('radar.yourFarm')}
              </text>
            </g>

            {/* Market Nodes */}
            {placedPoints.map(({ point: p, x, y }) => {
              const isSelected = p.mandiId === activePoint?.mandiId;
              const labelX = Math.max(46, Math.min(svgSize - 46, x));
              const shortLabel = p.mandiName
                .replace(/^APMC\s+/i, '')
                .replace(/\s+Sub-Market.*$/i, '')
                .slice(0, 18);

              return (
                <g
                  key={`node-${p.mandiId}`}
                  role="button"
                  tabIndex={0}
                  aria-pressed={isSelected}
                  aria-label={`${p.mandiName} (${p.distanceKm} km)`}
                  className="cursor-pointer focus-visible:outline-none"
                  onClick={() => handleToggleSelect(p.mandiId)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      handleToggleSelect(p.mandiId);
                    }
                  }}
                >
                  {p.isRecommended && (
                    <>
                      <circle
                        cx={x}
                        cy={y}
                        r={15}
                        fill="#10b981"
                        className={
                          animateScan
                            ? 'animate-[pulse_3s_ease-in-out_infinite] motion-reduce:animate-none'
                            : ''
                        }
                        fillOpacity={0.22}
                      />
                      <circle
                        cx={x}
                        cy={y}
                        r={20}
                        fill="none"
                        stroke="#10b981"
                        strokeWidth={1}
                        strokeDasharray="2 2"
                        strokeOpacity={0.45}
                      />
                    </>
                  )}

                  <circle
                    cx={x}
                    cy={y}
                    r={p.isRecommended ? 9.5 : isSelected ? 8.5 : 6.5}
                    fill={
                      p.isRecommended
                        ? '#059669'
                        : p.hasQuote
                        ? isSelected
                          ? '#2563eb'
                          : '#0284c7'
                        : '#64748b'
                    }
                    stroke="#ffffff"
                    strokeWidth={2}
                  />
                  <text
                    x={x}
                    y={y + 3}
                    textAnchor="middle"
                    className="text-[8px] font-extrabold fill-white select-none pointer-events-none"
                  >
                    {p.hasQuote ? p.rank : '—'}
                  </text>

                  {p.isRecommended && p.netProceeds != null && (() => {
                    const badgeText = t('radar.bestBadge', { amount: formatInr(p.netProceeds) });
                    const badgeWidth = Math.max(96, badgeText.length * 5.6 + 14);
                    const badgeX = Math.max(4, Math.min(svgSize - badgeWidth - 4, labelX - badgeWidth / 2));
                    const badgeY = Math.max(6, y - 34);
                    return (
                      <g className="pointer-events-none select-none">
                        <rect
                          x={badgeX}
                          y={badgeY}
                          width={badgeWidth}
                          height={16}
                          rx={4}
                          fill="#065f46"
                          fillOpacity={0.94}
                          stroke="#10b981"
                          strokeWidth={0.75}
                        />
                        <text
                          x={badgeX + badgeWidth / 2}
                          y={badgeY + 11}
                          textAnchor="middle"
                          className="text-[7.5px] font-black fill-emerald-100 font-mono tracking-wider"
                        >
                          {badgeText}
                        </text>
                      </g>
                    );
                  })()}

                  <text
                    x={labelX}
                    y={Math.min(svgSize - 8, y + 18)}
                    textAnchor="middle"
                    className={`text-[9px] font-bold select-none pointer-events-none ${
                      p.isRecommended
                        ? 'fill-emerald-800 dark:fill-emerald-300 font-extrabold'
                        : 'fill-slate-700 dark:fill-slate-200'
                    }`}
                  >
                    {shortLabel}
                  </text>
                </g>
              );
            })}
          </svg>

          {/* Compact Legend Overlay */}
          <div className="hidden sm:block absolute bottom-2 right-2 bg-white/95 dark:bg-slate-900/95 backdrop-blur-xs border border-earth-200 dark:border-slate-700 rounded-xl p-1.5 text-[9px] font-semibold space-y-1 shadow-2xs">
            <div className="flex items-center gap-1.5 text-emerald-800 dark:text-emerald-300">
              <span className="w-2.5 h-0.5 bg-emerald-600 rounded-full inline-block" />
              <span>{t('radar.recommendedRouteLegend')}</span>
            </div>
            <div className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
              <span className="w-2.5 h-0.5 bg-slate-500 border-t border-dashed border-slate-500 inline-block" />
              <span>{t('radar.candidateRoutesLegend')}</span>
            </div>
          </div>
        </div>
      )}

      {/* Disclaimers */}
      <p className="text-[10.5px] text-slate-600 dark:text-slate-400 text-center leading-relaxed">
        {t('radar.disclaimer')}
        {hasMissingCoords && points.length > 0 ? ` ${t('radar.radialLayoutNote')}` : ''}
      </p>

      {/* Accessible Quick-Select Chips (Keyboard & Mobile friendly) */}
      {points.length > 1 && (
        <div className="flex flex-wrap gap-1.5 pt-1" role="group" aria-label={t('radar.title')}>
          {points.map((p) => {
            const isSel = p.mandiId === activePoint?.mandiId;
            return (
              <button
                key={`pill-${p.mandiId}`}
                type="button"
                aria-pressed={isSel}
                onClick={() => setSelectedMandiId(p.mandiId)}
                className={`px-2 py-1 rounded-lg text-[10.5px] font-semibold border transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-agri-500 ${
                  isSel
                    ? 'bg-agri-700 text-white border-agri-700 shadow-2xs'
                    : 'bg-slate-50 dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-earth-100 dark:hover:bg-slate-800'
                }`}
              >
                {p.hasQuote ? `#${p.rank} ` : ''}
                {p.mandiName.replace(/^APMC\s+/i, '').replace(/,.*$/, '')} • {p.distanceKm} km
              </button>
            );
          })}
        </div>
      )}

      {/* Selected Market Breakdown */}
      {activePoint && (
        <div className="p-3.5 bg-earth-50/90 dark:bg-slate-900/90 rounded-2xl border border-earth-200 dark:border-slate-800 space-y-2.5">
          <div className="flex items-start justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5 min-w-0">
              {activePoint.hasQuote && (
                <span
                  className={`px-1.5 py-0.5 rounded text-[10px] font-bold font-mono ${
                    activePoint.isRecommended
                      ? 'bg-emerald-700 text-white'
                      : 'bg-slate-200 dark:bg-slate-800 text-slate-800 dark:text-slate-200'
                  }`}
                >
                  #{activePoint.rank}
                </span>
              )}
              <span className="font-bold text-slate-900 dark:text-white text-xs font-heading">
                {activePoint.mandiName}
              </span>
              {activePoint.isRecommended && (
                <span className="text-[9px] font-extrabold px-1.5 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 border border-emerald-300 dark:border-emerald-800">
                  {t('radar.topRecommendationBadge')}
                </span>
              )}
            </div>
            <span className="text-[11px] font-semibold text-slate-600 dark:text-slate-300 font-mono shrink-0">
              {t('radar.kmAway', { distance: activePoint.distanceKm })}
            </span>
          </div>

          {activePoint.hasQuote && activePoint.netProceeds != null ? (
            <div className="grid grid-cols-3 gap-2 text-center pt-1.5 border-t border-earth-200/70 dark:border-slate-800">
              <div className="p-1.5 bg-white dark:bg-slate-800/80 rounded-xl border border-earth-100 dark:border-slate-700/60">
                <span className="text-[9px] uppercase font-bold text-slate-500 dark:text-slate-400 block">
                  {t('radar.marketPrice')}
                </span>
                <span className="text-xs font-bold text-slate-900 dark:text-slate-100 font-heading">
                  {formatInr(activePoint.modalPrice)}/q
                </span>
              </div>

              <div className="p-1.5 bg-white dark:bg-slate-800/80 rounded-xl border border-earth-100 dark:border-slate-700/60">
                <span className="text-[9px] uppercase font-bold text-slate-500 dark:text-slate-400 block">
                  {t('radar.transitImpact')}
                </span>
                <span className="text-xs font-bold text-amber-800 dark:text-amber-300 font-heading">
                  −{formatInr(activePoint.estimatedCost)}
                </span>
              </div>

              <div className="p-1.5 bg-emerald-50/95 dark:bg-emerald-950/40 rounded-xl border border-emerald-200 dark:border-emerald-800/60">
                <span className="text-[9px] uppercase font-bold text-emerald-800 dark:text-emerald-300 block">
                  {t('radar.netReturn')}
                </span>
                <span className="text-xs font-black text-emerald-900 dark:text-emerald-200 font-heading">
                  {formatInr(activePoint.netProceeds)}
                </span>
              </div>
            </div>
          ) : activePoint.hasQuote ? (
            <div className="grid grid-cols-3 gap-2 text-center pt-1.5 border-t border-earth-200/70 dark:border-slate-800">
              <div className="p-1.5 bg-white dark:bg-slate-800/80 rounded-xl border border-earth-100 dark:border-slate-700/60">
                <span className="text-[9px] uppercase font-bold text-slate-500 dark:text-slate-400 block">
                  {t('radar.marketPrice')}
                </span>
                <span className="text-xs font-bold text-slate-900 dark:text-slate-100 font-heading">
                  {formatInr(activePoint.modalPrice)}/q
                </span>
              </div>
              <div className="p-1.5 bg-white dark:bg-slate-800/80 rounded-xl border border-earth-100 dark:border-slate-700/60">
                <span className="text-[9px] uppercase font-bold text-slate-500 dark:text-slate-400 block">
                  {t('radar.grossValue')}
                </span>
                <span className="text-xs font-bold text-slate-900 dark:text-slate-100 font-heading">
                  {formatInr(activePoint.grossValue)}
                </span>
              </div>
              <div className="p-1.5 bg-white dark:bg-slate-800/80 rounded-xl border border-earth-100 dark:border-slate-700/60">
                <span className="text-[9px] uppercase font-bold text-slate-500 dark:text-slate-400 block">
                  {t('radar.reportedDateLabel', { date: activePoint.reportedDate || '—' })}
                </span>
                <span className="text-[10px] font-semibold text-slate-700 dark:text-slate-300 line-clamp-1">
                  {activePoint.source || 'AGMARKNET'}
                </span>
              </div>
            </div>
          ) : (
            <div className="pt-1.5 border-t border-earth-200/70 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-300">
              <strong className="text-slate-800 dark:text-slate-200">{t('radar.noQuoteShort')}:</strong>{' '}
              {activePoint.statusReason || t('radar.emptyState', { radius: radiusKm })}
            </div>
          )}
        </div>
      )}
    </section>
  );
};
