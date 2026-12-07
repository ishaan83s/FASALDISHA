import React, { useId } from 'react';
import type { SkyPalette, WeatherAtmosphere } from '../../themes/regionalThemes';

interface SceneSkyAndAtmosphereProps {
  palette: SkyPalette;
  atmosphere: WeatherAtmosphere;
  styles: Record<string, string>;
  celestialX?: number;
  celestialY?: number;
}

const NIGHT_STARS = [
  { x: 140, y: 42, r: 1.5, group: 'A' },
  { x: 290, y: 68, r: 1.2, group: 'B' },
  { x: 430, y: 34, r: 1.8, group: 'A' },
  { x: 560, y: 78, r: 1.3, group: 'B' },
  { x: 690, y: 36, r: 1.6, group: 'A' },
  { x: 810, y: 58, r: 1.2, group: 'B' },
  { x: 930, y: 28, r: 1.7, group: 'A' },
  { x: 1080, y: 62, r: 1.4, group: 'B' },
  { x: 1140, y: 44, r: 1.1, group: 'A' },
] as const;

/**
 * Shared sky gradient, celestial sun/moon, stars (night), and multi-layer drifting clouds.
 */
export const SceneSkyAndAtmosphere: React.FC<SceneSkyAndAtmosphereProps> = ({
  palette,
  atmosphere,
  styles,
  celestialX = 960,
  celestialY = 78,
}) => {
  const uid = useId();
  const skyGradId = `sky-${uid}`;
  const glowGradId = `glow-${uid}`;
  const isUnavailable = atmosphere.mode === 'unavailable';
  const isStormOrRain = atmosphere.mode === 'rainy' || atmosphere.mode === 'thunderstorm';
  const cloudOpacity = isUnavailable ? 0 : atmosphere.mode === 'cloudy' ? 0.94 : isStormOrRain ? 0.88 : 0.86;

  return (
    <g>
      <defs>
        <linearGradient id={skyGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.skyTop} />
          <stop offset="55%" stopColor={palette.skyMid} />
          <stop offset="100%" stopColor={palette.skyBottom} />
        </linearGradient>
        <radialGradient id={glowGradId} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor={palette.celestialColor} stopOpacity="0.95" />
          <stop offset="42%" stopColor={palette.celestialColor} stopOpacity="0.35" />
          <stop offset="100%" stopColor={palette.celestialColor} stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* Painterly Sky Gradient */}
      <rect x="0" y="0" width="1200" height="420" fill={`url(#${skyGradId})`} />

      {/* Neutral Atmospheric Mist Band when weather telemetry is unavailable */}
      {isUnavailable && (
        <g opacity="0.22" fill={palette.cloudFill}>
          <rect x="0" y="130" width="1200" height="28" rx="14" />
          <rect x="0" y="180" width="1200" height="22" rx="11" opacity="0.7" />
        </g>
      )}

      {/* Stars when Open-Meteo reports nighttime */}
      {atmosphere.isNight && !isUnavailable && (
        <g>
          {NIGHT_STARS.map((star, idx) => (
            <circle
              key={idx}
              cx={star.x}
              cy={star.y}
              r={star.r}
              fill="#fef9c3"
              className={star.group === 'A' ? styles.animStarA : styles.animStarB}
            />
          ))}
        </g>
      )}

      {/* Sun or Moon */}
      {!isStormOrRain && !isUnavailable && (
        <g>
          <circle
            cx={celestialX}
            cy={celestialY}
            r={atmosphere.isNight ? 52 : 76}
            fill={`url(#${glowGradId})`}
            className={styles.animCelestial}
          />
          {atmosphere.isNight ? (
            <g>
              <circle cx={celestialX} cy={celestialY} r="20" fill={palette.celestialColor} />
              <circle cx={celestialX + 8} cy={celestialY - 5} r="17" fill={palette.skyTop} opacity="0.9" />
            </g>
          ) : (
            <circle cx={celestialX} cy={celestialY} r="24" fill={palette.celestialColor} opacity="0.95" />
          )}
        </g>
      )}

      {/* Distant Drifting Cumulus Cloud Layer (Slow) */}
      <g className={styles.animCloudSlow} opacity={cloudOpacity}>
        <g transform="translate(180, 44)">
          <path
            d="M25,52 C10,52 0,43 0,32 C0,22 8,14 19,13 C25,3 38,-2 52,2 C63,-3 78,2 84,13 C97,13 108,22 108,33 C108,44 98,52 84,52 Z"
            fill={palette.cloudShadow}
            opacity="0.45"
            transform="translate(0, 4)"
          />
          <path
            d="M25,50 C10,50 0,41 0,30 C0,20 8,12 19,11 C25,1 38,-4 52,0 C63,-5 78,0 84,11 C97,11 108,20 108,31 C108,42 98,50 84,50 Z"
            fill={palette.cloudFill}
          />
        </g>

        <g transform="translate(760, 32) scale(1.18)">
          <path
            d="M24,54 C9,54 0,44 0,33 C0,22 10,14 22,14 C29,2 44,-3 59,2 C71,-2 86,4 92,15 C106,16 116,25 116,36 C116,46 106,54 92,54 Z"
            fill={palette.cloudShadow}
            opacity="0.4"
            transform="translate(0, 5)"
          />
          <path
            d="M24,51 C9,51 0,41 0,30 C0,19 10,11 22,11 C29,-1 44,-6 59,-1 C71,-5 86,1 92,12 C106,13 116,22 116,33 C116,43 106,51 92,51 Z"
            fill={palette.cloudFill}
          />
        </g>
      </g>

      {/* Midground Cloud Layer (Slightly Faster; denser during cloudy/rainy/storm) */}
      <g
        className={styles.animCloudFast}
        opacity={atmosphere.mode === 'sunny' ? 0.62 : cloudOpacity}
      >
        <g transform="translate(490, 62) scale(0.92)">
          <path
            d="M20,44 C8,44 0,37 0,28 C0,19 8,12 18,11 C24,2 37,-2 49,2 C59,-2 71,3 76,13 C87,13 96,21 96,30 C96,38 87,44 76,44 Z"
            fill={palette.cloudShadow}
            opacity="0.38"
            transform="translate(0, 4)"
          />
          <path
            d="M20,42 C8,42 0,35 0,26 C0,17 8,10 18,9 C24,0 37,-4 49,0 C59,-4 71,1 76,11 C87,11 96,19 96,28 C96,36 87,42 76,42 Z"
            fill={palette.cloudFill}
          />
        </g>

        {(atmosphere.mode === 'cloudy' || isStormOrRain) && (
          <g transform="translate(990, 56) scale(1.08)">
            <path
              d="M22,48 C9,48 0,40 0,30 C0,20 9,13 20,12 C27,2 41,-2 54,2 C65,-2 78,4 84,14 C96,15 106,23 106,33 C106,42 96,48 84,48 Z"
              fill={palette.cloudShadow}
            />
          </g>
        )}
      </g>
    </g>
  );
};
