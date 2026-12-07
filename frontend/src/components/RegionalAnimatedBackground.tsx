import React, { Suspense, useId } from 'react';
import type { WeatherSignal } from '../types';
import { resolveRegionalTheme } from '../themes/regionalThemes';
import styles from './RegionalAnimatedBackground.module.css';

const MaharashtraScene = React.lazy(() =>
  import('./regionalScenes/MaharashtraScene').then((m) => ({ default: m.MaharashtraScene }))
);
const RajasthanScene = React.lazy(() =>
  import('./regionalScenes/RajasthanScene').then((m) => ({ default: m.RajasthanScene }))
);
const GujaratScene = React.lazy(() =>
  import('./regionalScenes/GujaratScene').then((m) => ({ default: m.GujaratScene }))
);
const DefaultIndiaScene = React.lazy(() =>
  import('./regionalScenes/DefaultIndiaScene').then((m) => ({ default: m.DefaultIndiaScene }))
);

export interface RegionalAnimatedBackgroundProps {
  stateId?: string;
  districtId?: string;
  weather?: WeatherSignal | null;
  isPlaying?: boolean;
  decisionTint?: 'risk' | 'recommended' | 'hold' | 'neutral';
}

const DECISION_TINT_OVERLAYS: Record<
  NonNullable<RegionalAnimatedBackgroundProps['decisionTint']>,
  string
> = {
  risk: 'radial-gradient(circle at 12% 16%, rgba(185, 28, 28, 0.22) 0%, transparent 62%)',
  recommended: 'radial-gradient(circle at 12% 16%, rgba(5, 150, 105, 0.2) 0%, transparent 62%)',
  hold: 'radial-gradient(circle at 12% 16%, rgba(37, 99, 235, 0.2) 0%, transparent 62%)',
  neutral: 'radial-gradient(circle at 12% 16%, rgba(30, 41, 59, 0.18) 0%, transparent 62%)',
};

export const RegionalAnimatedBackground: React.FC<RegionalAnimatedBackgroundProps> = ({
  stateId,
  districtId,
  weather,
  isPlaying = true,
  decisionTint = 'neutral',
}) => {
  const uid = useId();
  const rainPatternId = `rain-pattern-${uid}`;
  const { theme, variant, atmosphere, activePalette } = resolveRegionalTheme(
    stateId,
    districtId,
    weather
  );

  const renderScene = () => {
    const props = {
      palette: activePalette,
      variant,
      atmosphere,
      styles,
    };

    switch (theme.id) {
      case 'maharashtra':
        return <MaharashtraScene {...props} />;
      case 'rajasthan':
        return <RajasthanScene {...props} />;
      case 'gujarat':
        return <GujaratScene {...props} />;
      default:
        return <DefaultIndiaScene {...props} />;
    }
  };

  const showRain = atmosphere.mode === 'rainy' || atmosphere.mode === 'thunderstorm';
  const showLightning = atmosphere.mode === 'thunderstorm';

  return (
    <div
      className={styles.sceneRoot}
      data-region={theme.id}
      data-district={variant.districtId}
      data-weather={atmosphere.mode}
      data-night={atmosphere.isNight ? 'true' : 'false'}
      data-paused={!isPlaying ? 'true' : 'false'}
      style={
        {
          '--wind-factor': String(atmosphere.windSpeedFactor),
          background: `linear-gradient(180deg, ${activePalette.skyTop} 0%, ${activePalette.skyMid} 60%, ${activePalette.nearField} 100%)`,
        } as React.CSSProperties
      }
      aria-hidden="true"
    >
      {/* Lazy-Loaded Regional 2D Illustrated SVG Landscape */}
      <Suspense
        fallback={
          <div
            style={{
              position: 'absolute',
              inset: 0,
              background: `linear-gradient(180deg, ${activePalette.skyTop}, ${activePalette.skyMid} 65%, ${activePalette.nearField})`,
            }}
          />
        }
      >
        {renderScene()}
      </Suspense>

      {/* Live Weather Atmospheric Overlays (Rainfall & Distant Thunderstorm Glow) */}
      {(showRain || showLightning) && (
        <div className={styles.weatherLayer}>
          {showRain && (
            <svg
              className={styles.rainOverlay}
              width="100%"
              height="100%"
              preserveAspectRatio="none"
            >
              <defs>
                <pattern
                  id={rainPatternId}
                  width="36"
                  height="48"
                  patternUnits="userSpaceOnUse"
                >
                  <line
                    x1="12"
                    y1="2"
                    x2="4"
                    y2="20"
                    stroke="#bae6fd"
                    strokeWidth="1.4"
                    strokeLinecap="round"
                    opacity="0.72"
                  />
                  <line
                    x1="28"
                    y1="22"
                    x2="20"
                    y2="40"
                    stroke="#e0f2fe"
                    strokeWidth="1.2"
                    strokeLinecap="round"
                    opacity="0.56"
                  />
                </pattern>
              </defs>
              <rect width="100%" height="100%" fill={`url(#${rainPatternId})`} />
            </svg>
          )}
          {showLightning && <div className={styles.lightningOverlay} />}
        </div>
      )}

      {/* Adaptive Readability Scrim & Decision State Accent */}
      <div
        className={styles.scrimLayer}
        style={{
          backgroundImage: `${DECISION_TINT_OVERLAYS[decisionTint]}, linear-gradient(104deg, ${activePalette.scrimStart} 0%, ${activePalette.scrimMid} 48%, ${activePalette.scrimEnd} 100%)`,
        }}
      />
    </div>
  );
};
