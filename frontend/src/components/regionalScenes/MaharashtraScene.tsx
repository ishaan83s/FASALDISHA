import React, { useId } from 'react';
import { SceneSkyAndAtmosphere } from './SceneSkyAndAtmosphere';
import type { RegionalSceneProps } from './types';

/**
 * Maharashtra Scene:
 * - Layered Sahyadri mountain ranges & green terraced agricultural fields
 * - Historically inspired Maratha hilltop fort with waving Bhagwa saffron flags
 * - Respectful artistic silhouette of Chhatrapati Shivaji Maharaj overlooking the landscape
 * - District adaptations (Pune Sahyadri/forts, Nashik vineyards, Nagpur citrus orchards)
 */
export const MaharashtraScene: React.FC<RegionalSceneProps> = ({
  palette,
  variant,
  atmosphere,
  styles,
}) => {
  const uid = useId();
  const mistGradId = `mh-mist-${uid}`;
  const ridgeGradId = `mh-ridge-${uid}`;
  const fieldGradId = `mh-field-${uid}`;

  return (
    <svg
      viewBox="0 0 1200 420"
      preserveAspectRatio="xMidYMax slice"
      className={styles.sceneSvg}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={mistGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.skyBottom} stopOpacity="0.15" />
          <stop offset="100%" stopColor={palette.farRidge} stopOpacity="0.72" />
        </linearGradient>
        <linearGradient id={ridgeGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.farRidge} />
          <stop offset="100%" stopColor={palette.midLandscape} />
        </linearGradient>
        <linearGradient id={fieldGradId} x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor={palette.midLandscape} />
          <stop offset="100%" stopColor={palette.nearField} />
        </linearGradient>
      </defs>

      {/* Sky, Celestial & Drifting Clouds */}
      <SceneSkyAndAtmosphere
        palette={palette}
        atmosphere={atmosphere}
        styles={styles}
        celestialX={1010}
        celestialY={72}
      />

      {/* Flying Sahyadri Birds */}
      <g className={styles.animBirdA} fill="none" stroke="#1e293b" strokeWidth="2.1" strokeLinecap="round" opacity="0.65">
        <path d="M520,108 Q528,100 536,108 Q544,100 552,108" />
        <path d="M562,120 Q568,114 574,120 Q580,114 586,120" />
      </g>
      <g className={styles.animBirdB} fill="none" stroke="#1e293b" strokeWidth="1.9" strokeLinecap="round" opacity="0.58">
        <path d="M640,94 Q646,88 652,94 Q658,88 664,94" />
        <path d="M674,105 Q679,100 684,105 Q689,100 694,105" />
      </g>

      {/* Far Misty Sahyadri Western Ghats Ridge */}
      <path
        d="M0,295 L95,248 L195,264 L320,218 L430,248 L565,204 L690,234 L820,192 L955,220 L1085,184 L1200,214 L1200,420 L0,420 Z"
        fill={palette.farRidge}
        opacity="0.58"
      />
      <rect x="0" y="210" width="1200" height="120" fill={`url(#${mistGradId})`} opacity="0.45" />

      {/* Midground Sahyadri Plateau & Escarpment */}
      <path
        d="M0,318 C140,282 260,305 405,274 C535,248 640,268 755,222 L1065,212 C1120,224 1165,248 1200,262 L1200,420 L0,420 Z"
        fill={`url(#${ridgeGradId})`}
      />

      {/* Historically Inspired Maratha Hilltop Fort (Sinhagad / Raigad silhouette) */}
      <g transform="translate(745, 168)">
        {/* Basalt Fort Cliff Base */}
        <path
          d="M0,66 L26,42 L292,38 L322,64 L322,95 L0,95 Z"
          fill={atmosphere.isNight ? '#1f2937' : '#4a3e35'}
        />
        {/* Stone Ramparts & Crenellations */}
        <path
          d="M28,44 L28,22 L42,22 L42,29 L56,29 L56,22 L70,22 L70,29 L88,29 L88,20 L104,20 L104,29 L126,29 L126,22 L140,22 L140,29 L160,29 L160,18 L184,18 L184,29 L212,29 L212,22 L226,22 L226,29 L246,29 L246,16 L278,16 L278,44 Z"
          fill={atmosphere.isNight ? '#273244' : '#5e4e42'}
        />
        {/* Fort Bastion (Buruj) & Arched Maha-Darwaza */}
        <rect x="118" y="20" width="44" height="34" rx="3" fill={atmosphere.isNight ? '#1e293b' : '#4f4136'} />
        <path d="M133,54 L133,38 C133,33 147,33 147,38 L147,54 Z" fill="#1e1b18" opacity="0.85" />
        {/* Warm stone highlight along fort crest */}
        <path d="M30,24 L276,18" stroke={palette.celestialColor} strokeWidth="1.5" opacity="0.45" />

        {/* Left Bhagwa Saffron Flagpole & Waving Pennant */}
        <line x1="62" y1="22" x2="62" y2="-20" stroke="#e2e8f0" strokeWidth="2.2" />
        <g transform="translate(63, -20)">
          <path
            d="M0,0 L42,7 L18,12 L38,18 L0,22 Z"
            fill={palette.accent}
            className={styles.animFlag}
          />
        </g>

        {/* Main Fort Bhagwa Flagpole & Waving Pennant */}
        <line x1="258" y1="16" x2="258" y2="-36" stroke="#f8fafc" strokeWidth="2.5" />
        <g transform="translate(259, -36)">
          <path
            d="M0,0 L52,9 L22,16 L46,24 L0,28 Z"
            fill={palette.accent}
            className={styles.animFlag}
          />
        </g>

        {/* Respectful Artistic Illustration: Chhatrapati Shivaji Maharaj overlooking the landscape */}
        <g transform="translate(194, -22)">
          {/* Stone Overlook Plinth */}
          <rect x="-12" y="42" width="38" height="10" rx="2" fill={atmosphere.isNight ? '#1e293b' : '#4a3e35'} />
          {/* Flowing Saffron Uparna / Cloak */}
          <path
            d="M8,15 C18,14 29,21 36,33 C25,35 17,33 11,31 Z"
            fill={palette.accent}
            opacity="0.92"
            className={styles.animFlag}
          />
          {/* Ceremonial Talwar (Sword) resting calmly at side */}
          <path d="M2,27 L-8,46" stroke="#e2e8f0" strokeWidth="2" strokeLinecap="round" />
          <path d="M-1,26 L5,28" stroke="#fbbf24" strokeWidth="2.2" strokeLinecap="round" />
          {/* Royal Angarkha Silhouette */}
          <path
            d="M2,13 C0,18 -1,32 -2,42 L17,42 C16,32 15,20 13,13 Z"
            fill={atmosphere.isNight ? '#0f172a' : '#261c17'}
          />
          {/* Head & Traditional Jiretop with Kalgi Plume */}
          <circle cx="7" cy="8" r="4.6" fill={atmosphere.isNight ? '#0f172a' : '#261c17'} />
          <path d="M2,7 C3,2 12,2 13,7 L14,9 L1,9 Z" fill={palette.accent} />
          <path d="M10,3 Q14,-3 17,0" fill="none" stroke="#fde68a" strokeWidth="1.6" strokeLinecap="round" />
          {/* Subtle Golden Rim Lighting */}
          <path
            d="M2,13 C0,19 -1,31 -2,42"
            fill="none"
            stroke={palette.celestialColor}
            strokeWidth="1.3"
            opacity="0.7"
          />
        </g>
      </g>

      {/* Lush Agricultural Fields & Terraces */}
      <path
        d="M0,332 C190,308 380,350 610,318 C830,288 1020,315 1200,294 L1200,420 L0,420 Z"
        fill={`url(#${fieldGradId})`}
      />

      {/* Terraced Crop Contour Lines */}
      <path
        d="M120,368 C310,342 540,378 790,344 C950,322 1090,336 1200,324"
        fill="none"
        stroke="#86efac"
        strokeWidth="2"
        opacity="0.28"
      />
      <path
        d="M240,394 C440,372 680,398 940,368 C1060,355 1135,362 1200,356"
        fill="none"
        stroke="#bbf7d0"
        strokeWidth="2"
        opacity="0.22"
      />

      {/* District Nuances */}
      {variant.landmarkStyle === 'vineyard_hills' && (
        <g stroke="#bef264" strokeWidth="2.2" opacity="0.48">
          <line x1="650" y1="342" x2="780" y2="332" />
          <line x1="665" y1="358" x2="810" y2="346" />
          <line x1="680" y1="374" x2="840" y2="360" />
        </g>
      )}
      {variant.landmarkStyle === 'orange_plains' && (
        <g transform="translate(650, 316)">
          <circle cx="0" cy="0" r="16" fill="#166534" />
          <circle cx="28" cy="4" r="14" fill="#15803d" />
          <circle cx="-4" cy="-3" r="2.6" fill="#fb923c" />
          <circle cx="7" cy="2" r="2.6" fill="#fb923c" />
          <circle cx="26" cy="1" r="2.5" fill="#fb923c" />
        </g>
      )}

      {/* Foreground Hillside Swaying Grass & Crops */}
      <path
        d="M0,374 C220,362 430,394 700,378 C930,365 1075,376 1200,366 L1200,420 L0,420 Z"
        fill={palette.nearField}
      />
      <g fill={palette.midLandscape}>
        {[120, 210, 340, 480, 620, 760, 885, 1020, 1130].map((x, idx) => (
          <g
            key={x}
            transform={`translate(${x}, ${idx % 2 === 0 ? 396 : 388})`}
            className={idx % 2 === 0 ? styles.animGrassA : styles.animGrassB}
          >
            <path d="M0,26 Q-6,10 -12,0 Q-2,10 2,26 Z" />
            <path d="M4,26 Q4,8 2,-4 Q8,9 8,26 Z" />
            <path d="M8,26 Q14,12 18,3 Q11,14 11,26 Z" />
          </g>
        ))}
      </g>
    </svg>
  );
};
