import React, { useId } from 'react';
import { SceneSkyAndAtmosphere } from './SceneSkyAndAtmosphere';
import type { RegionalSceneProps } from './types';

/**
 * Rajasthan Scene:
 * - Warm golden sunset / desert sky with layered Thar sand dunes
 * - Distant traditional Rajasthani fort with chhatris and crenellated battlements
 * - Slowly walking camel caravan across the dune crest
 * - Swaying desert khejri/acacia vegetation & drifting sand particles
 */
export const RajasthanScene: React.FC<RegionalSceneProps> = ({
  palette,
  variant,
  atmosphere,
  styles,
}) => {
  const uid = useId();
  const duneBackGradId = `rj-dune-back-${uid}`;
  const duneMidGradId = `rj-dune-mid-${uid}`;
  const duneFrontGradId = `rj-dune-front-${uid}`;

  const fortFill = atmosphere.isNight ? '#2a2230' : '#7c3f1d';
  const fortHighlight = atmosphere.isNight ? '#64748b' : '#fbbf24';
  const camelFill = atmosphere.isNight ? '#171522' : '#4a2511';

  return (
    <svg
      viewBox="0 0 1200 420"
      preserveAspectRatio="xMidYMax slice"
      className={styles.sceneSvg}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={duneBackGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.farRidge} />
          <stop offset="100%" stopColor={palette.midLandscape} />
        </linearGradient>
        <linearGradient id={duneMidGradId} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor={palette.celestialColor} stopOpacity="0.6" />
          <stop offset="35%" stopColor={palette.midLandscape} />
          <stop offset="100%" stopColor={palette.nearField} />
        </linearGradient>
        <linearGradient id={duneFrontGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.midLandscape} />
          <stop offset="100%" stopColor={palette.nearField} />
        </linearGradient>
      </defs>

      {/* Sunset / Starry Sky & Clouds */}
      <SceneSkyAndAtmosphere
        palette={palette}
        atmosphere={atmosphere}
        styles={styles}
        celestialX={920}
        celestialY={118}
      />

      {/* District Nuance: Aravalli Ridge for Jaipur / Kota / Alwar */}
      {variant.landmarkStyle === 'aravalli_fort' && (
        <path
          d="M0,280 L160,236 L340,262 L520,214 L710,248 L880,198 L1060,224 L1200,206 L1200,420 L0,420 Z"
          fill={palette.farRidge}
          opacity="0.48"
        />
      )}

      {/* Distant Traditional Rajasthani Fort (Mehrangarh / Jaisalmer / Amber Silhouette) */}
      <g transform="translate(835, 168)">
        {/* Sandstone Mesa */}
        <path d="M0,74 L24,44 L256,40 L282,74 L282,110 L0,110 Z" fill={fortFill} opacity="0.88" />
        {/* Palace Walls & Battlements */}
        <path
          d="M30,45 L30,24 L42,24 L42,30 L54,30 L54,24 L68,24 L68,30 L88,30 L88,18 L112,18 L112,28 L138,28 L138,14 L172,14 L172,28 L198,28 L198,20 L224,20 L224,28 L244,28 L244,45 Z"
          fill={fortFill}
        />
        {/* Traditional Domed Chhatris */}
        <path d="M90,18 Q100,4 110,18 Z" fill={fortFill} />
        <line x1="100" y1="7" x2="100" y2="2" stroke={fortHighlight} strokeWidth="1.4" />
        <path d="M142,14 Q155,-3 168,14 Z" fill={fortFill} />
        <line x1="155" y1="0" x2="155" y2="-6" stroke={fortHighlight} strokeWidth="1.6" />
        <path d="M202,20 Q211,7 220,20 Z" fill={fortFill} />
        {/* Warm Sandstone Highlight & Jharokha Windows */}
        <path d="M32,26 L242,22" stroke={fortHighlight} strokeWidth="1.2" opacity="0.5" />
        <rect x="148" y="21" width="5" height="7" rx="2.5" fill={fortHighlight} opacity="0.7" />
        <rect x="158" y="21" width="5" height="7" rx="2.5" fill={fortHighlight} opacity="0.7" />
      </g>

      {/* Far Sweeping Golden Sand Dunes */}
      <path
        d="M0,288 C165,246 340,292 535,256 C710,224 890,264 1075,232 C1130,222 1170,228 1200,236 L1200,420 L0,420 Z"
        fill={`url(#${duneBackGradId})`}
      />

      {/* Slowly Walking Camel Caravan along the Dune Ridge */}
      <g transform="translate(655, 224)" className={styles.animCaravan}>
        {[
          { x: 0, scale: 0.92 },
          { x: 66, scale: 0.86 },
          { x: 128, scale: 0.8 },
        ].map((camel, idx) => (
          <g
            key={idx}
            transform={`translate(${camel.x}, ${idx * 2}) scale(${camel.scale})`}
            className={styles.animCamelBob}
          >
            {/* Rein rope */}
            {idx > 0 && (
              <path
                d="M-16,14 Q-6,20 4,14"
                fill="none"
                stroke={camelFill}
                strokeWidth="1.1"
                opacity="0.7"
              />
            )}
            {/* Camel Silhouette */}
            <path
              d="M6,16 C8,11 10,8 13,8 C16,8 17,12 18,16 C21,11 26,6 31,7 C35,8 37,14 40,19 L42,33 L39,33 L37,22 L33,22 L31,33 L28,33 L28,22 L20,22 L19,33 L16,33 L16,22 L12,33 L9,33 L11,20 C8,20 5,18 4,14 L1,13 L1,10 L5,11 Z"
              fill={camelFill}
            />
            {/* Turbanned Rider */}
            <circle cx="29" cy="4" r="2.6" fill={camelFill} />
            <path d="M26,4 C27,1 31,1 32,4 Z" fill={palette.accent} />
          </g>
        ))}
      </g>

      {/* Midground Layered Sand Dunes with Sunlit Crest */}
      <path
        d="M0,322 C210,282 410,336 655,296 C880,260 1045,302 1200,280 L1200,420 L0,420 Z"
        fill={`url(#${duneMidGradId})`}
      />
      <path
        d="M0,322 C210,282 410,336 655,296 C880,260 1045,302 1200,280"
        fill="none"
        stroke={palette.celestialColor}
        strokeWidth="2.2"
        opacity="0.45"
      />

      {/* Foreground Dune & Desert Khejri / Acacia Vegetation */}
      <path
        d="M0,362 C260,334 520,382 810,348 C985,328 1105,346 1200,338 L1200,420 L0,420 Z"
        fill={`url(#${duneFrontGradId})`}
      />

      {/* Khejri Tree Silhouette on Right Dune */}
      <g transform="translate(1070, 294)" className={styles.animGrassA}>
        <path d="M18,54 Q20,34 17,18 L23,18 Q25,34 24,54 Z" fill={camelFill} />
        <ellipse cx="20" cy="14" rx="28" ry="12" fill={atmosphere.isNight ? '#1b3126' : '#5b5d2a'} />
        <ellipse cx="8" cy="18" rx="16" ry="8" fill={atmosphere.isNight ? '#16281f' : '#4a4c21'} />
        <ellipse cx="34" cy="18" rx="16" ry="8" fill={atmosphere.isNight ? '#16281f' : '#4a4c21'} />
      </g>

      {/* Swaying Desert Scrub Tufts */}
      <g fill={atmosphere.isNight ? '#1f2937' : '#654321'} opacity="0.85">
        {[160, 390, 620, 860, 995].map((x, idx) => (
          <g
            key={x}
            transform={`translate(${x}, ${idx % 2 === 0 ? 386 : 374})`}
            className={idx % 2 === 0 ? styles.animGrassA : styles.animGrassB}
          >
            <path d="M0,22 Q-8,9 -14,2 Q-2,10 2,22 Z" />
            <path d="M3,22 Q4,6 6,-3 Q7,9 7,22 Z" />
            <path d="M6,22 Q14,10 18,3 Q11,13 9,22 Z" />
          </g>
        ))}
      </g>

      {/* Drifting Golden Sand Particles */}
      <g fill={palette.celestialColor} className={styles.animSandA} opacity="0.65">
        <circle cx="240" cy="312" r="1.6" />
        <circle cx="480" cy="296" r="1.4" />
        <circle cx="715" cy="304" r="1.8" />
        <circle cx="910" cy="288" r="1.5" />
        <circle cx="1050" cy="318" r="1.7" />
      </g>
      <g fill="#fde68a" className={styles.animSandB} opacity="0.55">
        <circle cx="350" cy="340" r="1.4" />
        <circle cx="595" cy="332" r="1.6" />
        <circle cx="820" cy="322" r="1.3" />
        <circle cx="1120" cy="302" r="1.5" />
      </g>
    </svg>
  );
};
