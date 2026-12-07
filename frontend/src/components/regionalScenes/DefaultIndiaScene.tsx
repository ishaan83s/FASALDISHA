import React, { useId } from 'react';
import { SceneSkyAndAtmosphere } from './SceneSkyAndAtmosphere';
import type { RegionalSceneProps } from './types';

/**
 * Fallback Indian Agricultural Landscape Scene:
 * - Rolling green-and-gold terraced farmland
 * - Village banyan/neem trees, reflective canal, and distant hills
 * - Drifting clouds, birds, and swaying wheat/paddy stalks
 */
export const DefaultIndiaScene: React.FC<RegionalSceneProps> = ({
  palette,
  atmosphere,
  styles,
}) => {
  const uid = useId();
  const fieldGradId = `in-field-${uid}`;

  return (
    <svg
      viewBox="0 0 1200 420"
      preserveAspectRatio="xMidYMax slice"
      className={styles.sceneSvg}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={fieldGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.midLandscape} />
          <stop offset="100%" stopColor={palette.nearField} />
        </linearGradient>
      </defs>

      <SceneSkyAndAtmosphere
        palette={palette}
        atmosphere={atmosphere}
        styles={styles}
        celestialX={980}
        celestialY={76}
      />

      {/* Flying Birds */}
      <g className={styles.animBirdA} fill="none" stroke="#1e293b" strokeWidth="2" strokeLinecap="round" opacity="0.62">
        <path d="M540,104 Q548,96 556,104 Q564,96 572,104" />
        <path d="M582,118 Q588,112 594,118 Q600,112 606,118" />
      </g>

      {/* Distant Rolling Hills */}
      <path
        d="M0,285 C220,238 440,278 680,242 C880,212 1050,244 1200,224 L1200,420 L0,420 Z"
        fill={palette.farRidge}
        opacity="0.7"
      />

      {/* Midground Agricultural Terraces */}
      <path
        d="M0,318 C240,292 500,336 780,296 C970,270 1095,292 1200,282 L1200,420 L0,420 Z"
        fill={`url(#${fieldGradId})`}
      />

      {/* Village Banyan / Neem Trees */}
      <g transform="translate(860, 232)">
        <rect x="24" y="34" width="8" height="30" fill="#451a03" />
        <circle cx="28" cy="24" r="24" fill="#15803d" />
        <circle cx="10" cy="30" r="16" fill="#166534" />
        <circle cx="48" cy="28" r="18" fill="#16a34a" />
      </g>

      {/* Calm Irrigation Channel */}
      <path
        d="M640,420 C720,384 820,356 970,338 C1040,330 1120,328 1200,326 L1200,342 C1090,346 980,358 870,382 C810,396 770,408 745,420 Z"
        fill={palette.skyMid}
        opacity="0.55"
      />

      {/* Foreground Swaying Crop Stalks */}
      <path
        d="M0,370 C280,354 580,394 880,368 C1030,354 1120,368 1200,358 L1200,420 L0,420 Z"
        fill={palette.nearField}
      />
      <g fill={palette.accent} opacity="0.72">
        {[180, 360, 560, 740, 940, 1100].map((x, idx) => (
          <g
            key={x}
            transform={`translate(${x}, ${idx % 2 === 0 ? 394 : 384})`}
            className={idx % 2 === 0 ? styles.animGrassA : styles.animGrassB}
          >
            <path d="M0,24 Q-5,8 -9,-2 Q-1,9 2,24 Z" />
            <path d="M4,24 Q4,6 3,-5 Q8,8 8,24 Z" />
          </g>
        ))}
      </g>
    </svg>
  );
};
