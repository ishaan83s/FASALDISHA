import React, { useId } from 'react';
import { SceneSkyAndAtmosphere } from './SceneSkyAndAtmosphere';
import type { RegionalSceneProps } from './types';

/**
 * Gujarat Scene:
 * - Rann of Kutch / Saurashtra & fertile Gujarat plains
 * - Traditional circular Kutchi Bhunga houses with decorative bands & thatched roofs
 * - Colorful animated patang kites floating in the sky
 * - Flying birds & swaying vegetation
 */
export const GujaratScene: React.FC<RegionalSceneProps> = ({
  palette,
  variant,
  atmosphere,
  styles,
}) => {
  const uid = useId();
  const groundGradId = `gj-ground-${uid}`;
  const saltGradId = `gj-salt-${uid}`;

  const isRann = variant.landmarkStyle === 'kutch_rann';
  const wallFill = atmosphere.isNight ? '#cbd5e1' : '#fff7ed';
  const roofFill = atmosphere.isNight ? '#453224' : '#b45309';
  const roofShade = atmosphere.isNight ? '#332419' : '#92400e';

  return (
    <svg
      viewBox="0 0 1200 420"
      preserveAspectRatio="xMidYMax slice"
      className={styles.sceneSvg}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={groundGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.midLandscape} />
          <stop offset="100%" stopColor={palette.nearField} />
        </linearGradient>
        <linearGradient id={saltGradId} x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#e2e8f0" stopOpacity="0.45" />
          <stop offset="50%" stopColor="#ffffff" stopOpacity="0.72" />
          <stop offset="100%" stopColor="#fde68a" stopOpacity="0.48" />
        </linearGradient>
      </defs>

      {/* Sky, Celestial & Clouds */}
      <SceneSkyAndAtmosphere
        palette={palette}
        atmosphere={atmosphere}
        styles={styles}
        celestialX={1020}
        celestialY={76}
      />

      {/* Colorful Animated Kites (Uttarayan / Kutchi Skies) */}
      <g transform="translate(650, 74)" className={styles.animKiteA}>
        <polygon points="16,0 32,18 16,38 0,18" fill="#ec4899" />
        <line x1="16" y1="0" x2="16" y2="38" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <path d="M2,18 Q16,11 30,18" fill="none" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <polygon points="16,38 11,46 21,46" fill="#f43f5e" />
        <path d="M16,46 Q10,60 18,74" fill="none" stroke="#fef08a" strokeWidth="1.2" opacity="0.7" />
      </g>

      <g transform="translate(770, 48) scale(0.88)" className={styles.animKiteB}>
        <polygon points="16,0 32,18 16,38 0,18" fill="#f59e0b" />
        <line x1="16" y1="0" x2="16" y2="38" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <path d="M2,18 Q16,11 30,18" fill="none" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <polygon points="16,38 11,46 21,46" fill="#06b6d4" />
        <path d="M16,46 Q22,60 13,74" fill="none" stroke="#ffffff" strokeWidth="1.1" opacity="0.68" />
      </g>

      <g transform="translate(888, 92) scale(0.78)" className={styles.animKiteA}>
        <polygon points="16,0 32,18 16,38 0,18" fill="#06b6d4" />
        <line x1="16" y1="0" x2="16" y2="38" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <path d="M2,18 Q16,11 30,18" fill="none" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <polygon points="16,38 11,46 21,46" fill="#fde047" />
        <path d="M16,46 Q11,58 17,70" fill="none" stroke="#ffffff" strokeWidth="1.1" opacity="0.65" />
      </g>

      <g transform="translate(1095, 58) scale(0.72)" className={styles.animKiteB}>
        <polygon points="16,0 32,18 16,38 0,18" fill="#10b981" />
        <line x1="16" y1="0" x2="16" y2="38" stroke="#ffffff" strokeWidth="1.2" opacity="0.85" />
        <polygon points="16,38 11,46 21,46" fill="#ec4899" />
      </g>

      {/* Flying Birds */}
      <g className={styles.animBirdA} fill="none" stroke="#0f172a" strokeWidth="2" strokeLinecap="round" opacity="0.62">
        <path d="M555,112 Q563,104 571,112 Q579,104 587,112" />
        <path d="M598,124 Q604,118 610,124 Q616,118 622,124" />
      </g>

      {/* Distant Horizon Ridge / Settlement Silhouette */}
      <path
        d="M0,278 C180,255 390,268 580,256 C780,244 980,262 1200,248 L1200,420 L0,420 Z"
        fill={palette.farRidge}
        opacity="0.72"
      />

      {/* District Nuance: Shimmering Rann of Kutch Salt Flats */}
      {isRann && (
        <path
          d="M0,295 C260,285 600,280 1200,292 L1200,322 L0,322 Z"
          fill={`url(#${saltGradId})`}
        />
      )}

      {/* Midground Earth & Crop Fields */}
      <path
        d="M0,312 C220,294 490,326 760,298 C940,280 1080,298 1200,288 L1200,420 L0,420 Z"
        fill={`url(#${groundGradId})`}
      />

      {/* Distant Rural Village Tree Cluster */}
      <g transform="translate(650, 258)" opacity="0.9">
        <rect x="14" y="24" width="5" height="22" fill="#451a03" />
        <circle cx="16" cy="18" r="17" fill="#15803d" />
        <circle cx="30" cy="22" r="13" fill="#166534" />
      </g>

      {/* Traditional Gujarati Bhunga Houses (Circular Mud Huts with Conical Roofs & Folk Art) */}
      <g transform="translate(765, 224)">
        {/* Left Secondary Bhunga */}
        <g transform="translate(0, 14)">
          <rect x="6" y="34" width="76" height="44" rx="4" fill={wallFill} />
          {/* Decorative Kutchi Folk Band */}
          <rect x="6" y="42" width="76" height="6" fill="#06b6d4" opacity="0.85" />
          <path d="M12,45 L20,42 L28,48 L36,42 L44,48 L52,42 L60,48 L68,42 L76,45" fill="none" stroke="#fef08a" strokeWidth="1.5" />
          {/* Arched Doorway */}
          <path d="M35,78 L35,56 C35,50 53,50 53,56 L53,78 Z" fill="#451a03" />
          {/* Conical Thatched Roof */}
          <path d="M-4,36 L44,-2 L92,36 Z" fill={roofFill} />
          <path d="M44,-2 L92,36 L68,36 Z" fill={roofShade} opacity="0.55" />
          <circle cx="44" cy="-3" r="3.5" fill="#fbbf24" />
        </g>

        {/* Primary Bhunga House */}
        <g transform="translate(106, 0)">
          <rect x="8" y="40" width="96" height="54" rx="5" fill={wallFill} />
          {/* Vibrant Kutchi Geometric Wall Band */}
          <rect x="8" y="49" width="96" height="8" fill="#ec4899" opacity="0.88" />
          <circle cx="24" cy="53" r="2.2" fill="#fef08a" />
          <circle cx="40" cy="53" r="2.2" fill="#fef08a" />
          <circle cx="72" cy="53" r="2.2" fill="#fef08a" />
          <circle cx="88" cy="53" r="2.2" fill="#fef08a" />
          {/* Ornate Doorway with Toran */}
          <path d="M44,94 L44,64 C44,57 68,57 68,64 L68,94 Z" fill="#451a03" />
          <path d="M42,63 Q56,69 70,63" fill="none" stroke="#f59e0b" strokeWidth="2.5" />
          {/* Conical Thatched Roof with Radial Thatch Lines */}
          <path d="M-4,42 L56,-4 L116,42 Z" fill={roofFill} />
          <path d="M56,-4 L116,42 L84,42 Z" fill={roofShade} opacity="0.52" />
          <line x1="56" y1="-4" x2="26" y2="42" stroke="#fde68a" strokeWidth="1" opacity="0.35" />
          <line x1="56" y1="-4" x2="56" y2="42" stroke="#fde68a" strokeWidth="1" opacity="0.35" />
          <line x1="56" y1="-4" x2="86" y2="42" stroke="#fde68a" strokeWidth="1" opacity="0.35" />
          <circle cx="56" cy="-5" r="4" fill="#fbbf24" />
        </g>

        {/* Traditional Clay Otla Platform & Water Pots */}
        <rect x="92" y="88" width="128" height="10" rx="3" fill="#d97706" opacity="0.85" />
        <circle cx="116" cy="83" r="5" fill="#9a3412" />
        <circle cx="126" cy="84" r="4" fill="#b45309" />
      </g>

      {/* Foreground Farmland Grass & Swaying Crops */}
      <path
        d="M0,368 C260,348 560,390 860,364 C1010,350 1120,362 1200,354 L1200,420 L0,420 Z"
        fill={palette.nearField}
      />
      <g fill={atmosphere.isNight ? '#14532d' : '#16a34a'} opacity="0.85">
        {[150, 310, 490, 690, 910, 1085].map((x, idx) => (
          <g
            key={x}
            transform={`translate(${x}, ${idx % 2 === 0 ? 392 : 382})`}
            className={idx % 2 === 0 ? styles.animGrassA : styles.animGrassB}
          >
            <path d="M0,24 Q-6,9 -12,0 Q-2,10 2,24 Z" />
            <path d="M4,24 Q4,7 3,-4 Q8,8 8,24 Z" />
            <path d="M8,24 Q14,11 18,3 Q11,13 10,24 Z" />
          </g>
        ))}
      </g>
    </svg>
  );
};
