/**
 * Centralized Regional & Atmospheric Theme Configuration for FasalDisha.
 * Maps stateId, districtId, and live Open-Meteo weather telemetry to
 * hand-painted 2D landscape themes, palettes, and motion intensity.
 */
import type { WeatherSignal } from '../types';

export type RegionalThemeId = 'maharashtra' | 'rajasthan' | 'gujarat' | 'india_default';

export type WeatherAtmosphereMode =
  | 'sunny'
  | 'cloudy'
  | 'rainy'
  | 'thunderstorm'
  | 'unavailable';

export interface SkyPalette {
  skyTop: string;
  skyMid: string;
  skyBottom: string;
  celestialColor: string;
  celestialGlow: string;
  cloudFill: string;
  cloudShadow: string;
  farRidge: string;
  midLandscape: string;
  nearField: string;
  accent: string;
  scrimStart: string;
  scrimMid: string;
  scrimEnd: string;
}

export interface DistrictLandscapeVariant {
  districtId: string;
  landmarkStyle: 'sahyadri_fort' | 'vineyard_hills' | 'orange_plains' | 'thar_dunes' | 'aravalli_fort' | 'kutch_rann' | 'gujarat_plains' | 'indian_farmland';
  accentColor?: string;
  horizonHighlight?: string;
}

export interface RegionalThemeConfig {
  id: RegionalThemeId;
  displayName: string;
  palettes: {
    day: SkyPalette;
    cloudy: SkyPalette;
    rainy: SkyPalette;
    thunderstorm: SkyPalette;
    night: SkyPalette;
    unavailable: SkyPalette;
  };
  districts: Record<string, DistrictLandscapeVariant>;
  defaultVariant: DistrictLandscapeVariant;
}

function createUnavailablePalette(
  farRidge: string,
  midLandscape: string,
  nearField: string,
  accent: string
): SkyPalette {
  return {
    skyTop: '#2c3a4b',
    skyMid: '#4c5d70',
    skyBottom: '#8293a6',
    celestialColor: '#cbd5e1',
    celestialGlow: 'rgba(203, 213, 225, 0.12)',
    cloudFill: '#cbd5e1',
    cloudShadow: '#64748b',
    farRidge,
    midLandscape,
    nearField,
    accent,
    scrimStart: 'rgba(15, 23, 34, 0.76)',
    scrimMid: 'rgba(22, 32, 46, 0.5)',
    scrimEnd: 'rgba(15, 23, 34, 0.62)',
  };
}

export interface WeatherAtmosphere {
  mode: WeatherAtmosphereMode;
  isNight: boolean;
  isWindy: boolean;
  windSpeedFactor: number; // 1.0 = calm/normal, up to 2.2 = high wind
  hasLiveTelemetry: boolean;
}

export interface ResolvedRegionalTheme {
  theme: RegionalThemeConfig;
  variant: DistrictLandscapeVariant;
  atmosphere: WeatherAtmosphere;
  activePalette: SkyPalette;
}

export const REGIONAL_THEMES: Record<RegionalThemeId, RegionalThemeConfig> = {
  maharashtra: {
    id: 'maharashtra',
    displayName: 'Maharashtra • Sahyadri & Maratha Heritage',
    palettes: {
      day: {
        skyTop: '#1c7ed6',
        skyMid: '#5bb4f5',
        skyBottom: '#bce3ff',
        celestialColor: '#ffe066',
        celestialGlow: 'rgba(255, 224, 102, 0.48)',
        cloudFill: '#ffffff',
        cloudShadow: '#c7dff7',
        farRidge: '#2f6f4e',
        midLandscape: '#2b7a3d',
        nearField: '#1f5e2c',
        accent: '#ff7a00',
        scrimStart: 'rgba(7, 25, 42, 0.72)',
        scrimMid: 'rgba(10, 34, 52, 0.42)',
        scrimEnd: 'rgba(8, 28, 44, 0.54)',
      },
      cloudy: {
        skyTop: '#33658a',
        skyMid: '#6b94b8',
        skyBottom: '#b8cde0',
        celestialColor: '#fff3bf',
        celestialGlow: 'rgba(255, 243, 191, 0.28)',
        cloudFill: '#f1f5f9',
        cloudShadow: '#94a3b8',
        farRidge: '#2a5a43',
        midLandscape: '#256638',
        nearField: '#1b4d27',
        accent: '#ff8811',
        scrimStart: 'rgba(10, 24, 38, 0.74)',
        scrimMid: 'rgba(14, 32, 48, 0.46)',
        scrimEnd: 'rgba(10, 26, 40, 0.56)',
      },
      rainy: {
        skyTop: '#1e3a52',
        skyMid: '#375a75',
        skyBottom: '#65859e',
        celestialColor: '#cbd5e1',
        celestialGlow: 'rgba(148, 163, 184, 0.2)',
        cloudFill: '#94a3b8',
        cloudShadow: '#475569',
        farRidge: '#1e4635',
        midLandscape: '#1b4f2f',
        nearField: '#123820',
        accent: '#ff7a00',
        scrimStart: 'rgba(8, 20, 32, 0.76)',
        scrimMid: 'rgba(12, 26, 40, 0.5)',
        scrimEnd: 'rgba(8, 20, 34, 0.62)',
      },
      thunderstorm: {
        skyTop: '#0f1f33',
        skyMid: '#1f364d',
        skyBottom: '#3e5469',
        celestialColor: '#94a3b8',
        celestialGlow: 'rgba(148, 163, 184, 0.14)',
        cloudFill: '#64748b',
        cloudShadow: '#334155',
        farRidge: '#163329',
        midLandscape: '#143b24',
        nearField: '#0d2918',
        accent: '#ff7a00',
        scrimStart: 'rgba(6, 14, 26, 0.8)',
        scrimMid: 'rgba(10, 20, 34, 0.54)',
        scrimEnd: 'rgba(6, 16, 28, 0.64)',
      },
      night: {
        skyTop: '#081226',
        skyMid: '#13284a',
        skyBottom: '#25436e',
        celestialColor: '#fef9c3',
        celestialGlow: 'rgba(254, 249, 195, 0.36)',
        cloudFill: '#475569',
        cloudShadow: '#1e293b',
        farRidge: '#102a24',
        midLandscape: '#0f3020',
        nearField: '#082014',
        accent: '#ff8c24',
        scrimStart: 'rgba(4, 10, 22, 0.78)',
        scrimMid: 'rgba(8, 18, 36, 0.48)',
        scrimEnd: 'rgba(6, 14, 30, 0.6)',
      },
      unavailable: createUnavailablePalette('#2b4539', '#294c38', '#1b3526', '#d97706'),
    },
    defaultVariant: {
      districtId: 'pune',
      landmarkStyle: 'sahyadri_fort',
      accentColor: '#ff7a00',
      horizonHighlight: '#a7f3d0',
    },
    districts: {
      pune: {
        districtId: 'pune',
        landmarkStyle: 'sahyadri_fort',
        accentColor: '#ff7a00',
        horizonHighlight: '#fde68a',
      },
      nashik: {
        districtId: 'nashik',
        landmarkStyle: 'vineyard_hills',
        accentColor: '#fb923c',
        horizonHighlight: '#bef264',
      },
      kolhapur: {
        districtId: 'kolhapur',
        landmarkStyle: 'sahyadri_fort',
        accentColor: '#ff7a00',
        horizonHighlight: '#86efac',
      },
      nagpur: {
        districtId: 'nagpur',
        landmarkStyle: 'orange_plains',
        accentColor: '#f97316',
        horizonHighlight: '#fed7aa',
      },
      ahmednagar: {
        districtId: 'ahmednagar',
        landmarkStyle: 'sahyadri_fort',
        accentColor: '#ff7a00',
      },
      solapur: {
        districtId: 'solapur',
        landmarkStyle: 'sahyadri_fort',
        accentColor: '#ff7a00',
      },
      chhatrapati_sambhajinagar: {
        districtId: 'chhatrapati_sambhajinagar',
        landmarkStyle: 'sahyadri_fort',
        accentColor: '#ff7a00',
      },
    },
  },

  rajasthan: {
    id: 'rajasthan',
    displayName: 'Rajasthan • Golden Dunes & Heritage Forts',
    palettes: {
      day: {
        skyTop: '#d97706',
        skyMid: '#f59e0b',
        skyBottom: '#fde68a',
        celestialColor: '#fffbeb',
        celestialGlow: 'rgba(254, 240, 138, 0.55)',
        cloudFill: '#fff7ed',
        cloudShadow: '#fed7aa',
        farRidge: '#b45309',
        midLandscape: '#d97706',
        nearField: '#92400e',
        accent: '#f97316',
        scrimStart: 'rgba(34, 16, 6, 0.74)',
        scrimMid: 'rgba(46, 22, 8, 0.44)',
        scrimEnd: 'rgba(32, 16, 6, 0.56)',
      },
      cloudy: {
        skyTop: '#785a46',
        skyMid: '#b58d6d',
        skyBottom: '#e7cba9',
        celestialColor: '#fef3c7',
        celestialGlow: 'rgba(254, 243, 199, 0.3)',
        cloudFill: '#f5ebe0',
        cloudShadow: '#bfa893',
        farRidge: '#8c5327',
        midLandscape: '#a86730',
        nearField: '#733e16',
        accent: '#ea580c',
        scrimStart: 'rgba(30, 18, 10, 0.74)',
        scrimMid: 'rgba(40, 24, 14, 0.46)',
        scrimEnd: 'rgba(28, 16, 10, 0.58)',
      },
      rainy: {
        skyTop: '#2c3e50',
        skyMid: '#5c6b73',
        skyBottom: '#9db4b8',
        celestialColor: '#e2e8f0',
        celestialGlow: 'rgba(226, 232, 240, 0.18)',
        cloudFill: '#94a3b8',
        cloudShadow: '#475569',
        farRidge: '#6d4c33',
        midLandscape: '#855834',
        nearField: '#57361c',
        accent: '#d97706',
        scrimStart: 'rgba(18, 22, 28, 0.78)',
        scrimMid: 'rgba(24, 28, 34, 0.52)',
        scrimEnd: 'rgba(18, 22, 28, 0.62)',
      },
      thunderstorm: {
        skyTop: '#161b26',
        skyMid: '#2d3342',
        skyBottom: '#57534e',
        celestialColor: '#94a3b8',
        celestialGlow: 'rgba(148, 163, 184, 0.14)',
        cloudFill: '#64748b',
        cloudShadow: '#334155',
        farRidge: '#4f3524',
        midLandscape: '#614027',
        nearField: '#3d2515',
        accent: '#ea580c',
        scrimStart: 'rgba(12, 14, 20, 0.8)',
        scrimMid: 'rgba(18, 20, 28, 0.54)',
        scrimEnd: 'rgba(12, 14, 20, 0.64)',
      },
      night: {
        skyTop: '#0b1026',
        skyMid: '#1c254a',
        skyBottom: '#3e3a66',
        celestialColor: '#fef3c7',
        celestialGlow: 'rgba(254, 243, 199, 0.42)',
        cloudFill: '#475569',
        cloudShadow: '#1e293b',
        farRidge: '#432d26',
        midLandscape: '#593b2a',
        nearField: '#332018',
        accent: '#f59e0b',
        scrimStart: 'rgba(8, 10, 24, 0.78)',
        scrimMid: 'rgba(14, 18, 38, 0.48)',
        scrimEnd: 'rgba(10, 12, 28, 0.6)',
      },
      unavailable: createUnavailablePalette('#5e4637', '#73543d', '#4b3626', '#d97706'),
    },
    defaultVariant: {
      districtId: 'jaipur',
      landmarkStyle: 'aravalli_fort',
      accentColor: '#f59e0b',
      horizonHighlight: '#fde68a',
    },
    districts: {
      jodhpur: {
        districtId: 'jodhpur',
        landmarkStyle: 'thar_dunes',
        accentColor: '#f97316',
        horizonHighlight: '#fed7aa',
      },
      bikaner: {
        districtId: 'bikaner',
        landmarkStyle: 'thar_dunes',
        accentColor: '#f59e0b',
        horizonHighlight: '#fef08a',
      },
      jaipur: {
        districtId: 'jaipur',
        landmarkStyle: 'aravalli_fort',
        accentColor: '#fb7185',
        horizonHighlight: '#fecdd3',
      },
      kota: {
        districtId: 'kota',
        landmarkStyle: 'aravalli_fort',
        accentColor: '#f59e0b',
        horizonHighlight: '#fde68a',
      },
      alwar: {
        districtId: 'alwar',
        landmarkStyle: 'aravalli_fort',
        accentColor: '#f59e0b',
      },
      sikar: {
        districtId: 'sikar',
        landmarkStyle: 'thar_dunes',
        accentColor: '#f59e0b',
      },
    },
  },

  gujarat: {
    id: 'gujarat',
    displayName: 'Gujarat • Kutch Bhungas & Kite Skies',
    palettes: {
      day: {
        skyTop: '#0284c7',
        skyMid: '#38bdf8',
        skyBottom: '#fef08a',
        celestialColor: '#fde047',
        celestialGlow: 'rgba(253, 224, 71, 0.5)',
        cloudFill: '#ffffff',
        cloudShadow: '#bae6fd',
        farRidge: '#0f766e',
        midLandscape: '#ca8a04',
        nearField: '#b45309',
        accent: '#ec4899',
        scrimStart: 'rgba(10, 26, 44, 0.72)',
        scrimMid: 'rgba(14, 38, 56, 0.42)',
        scrimEnd: 'rgba(12, 30, 46, 0.54)',
      },
      cloudy: {
        skyTop: '#2b6777',
        skyMid: '#689ea8',
        skyBottom: '#dbeafe',
        celestialColor: '#fef3c7',
        celestialGlow: 'rgba(254, 243, 199, 0.3)',
        cloudFill: '#f8fafc',
        cloudShadow: '#94a3b8',
        farRidge: '#115e59',
        midLandscape: '#a16207',
        nearField: '#854d0e',
        accent: '#f43f5e',
        scrimStart: 'rgba(12, 26, 38, 0.74)',
        scrimMid: 'rgba(16, 34, 48, 0.46)',
        scrimEnd: 'rgba(12, 28, 40, 0.58)',
      },
      rainy: {
        skyTop: '#16384d',
        skyMid: '#2d5c73',
        skyBottom: '#6d94a6',
        celestialColor: '#cbd5e1',
        celestialGlow: 'rgba(203, 213, 225, 0.2)',
        cloudFill: '#94a3b8',
        cloudShadow: '#475569',
        farRidge: '#134e4a',
        midLandscape: '#78511e',
        nearField: '#593b14',
        accent: '#fb7185',
        scrimStart: 'rgba(8, 22, 34, 0.76)',
        scrimMid: 'rgba(12, 28, 42, 0.5)',
        scrimEnd: 'rgba(8, 22, 34, 0.62)',
      },
      thunderstorm: {
        skyTop: '#0d1b2a',
        skyMid: '#1d3557',
        skyBottom: '#415a77',
        celestialColor: '#94a3b8',
        celestialGlow: 'rgba(148, 163, 184, 0.14)',
        cloudFill: '#64748b',
        cloudShadow: '#334155',
        farRidge: '#0f3836',
        midLandscape: '#523819',
        nearField: '#382510',
        accent: '#f43f5e',
        scrimStart: 'rgba(6, 14, 24, 0.8)',
        scrimMid: 'rgba(10, 20, 34, 0.54)',
        scrimEnd: 'rgba(6, 14, 24, 0.64)',
      },
      night: {
        skyTop: '#071326',
        skyMid: '#132a4f',
        skyBottom: '#294875',
        celestialColor: '#fef9c3',
        celestialGlow: 'rgba(254, 249, 195, 0.38)',
        cloudFill: '#475569',
        cloudShadow: '#1e293b',
        farRidge: '#0c2c2e',
        midLandscape: '#3d2f24',
        nearField: '#261d16',
        accent: '#f472b6',
        scrimStart: 'rgba(5, 12, 24, 0.78)',
        scrimMid: 'rgba(10, 20, 40, 0.48)',
        scrimEnd: 'rgba(6, 14, 30, 0.6)',
      },
      unavailable: createUnavailablePalette('#2a4d4e', '#695638', '#4a3c27', '#db2777'),
    },
    defaultVariant: {
      districtId: 'ahmedabad',
      landmarkStyle: 'gujarat_plains',
      accentColor: '#ec4899',
      horizonHighlight: '#fde68a',
    },
    districts: {
      rajkot: {
        districtId: 'rajkot',
        landmarkStyle: 'kutch_rann',
        accentColor: '#f43f5e',
        horizonHighlight: '#fef3c7',
      },
      junagadh: {
        districtId: 'junagadh',
        landmarkStyle: 'kutch_rann',
        accentColor: '#f59e0b',
        horizonHighlight: '#fde68a',
      },
      ahmedabad: {
        districtId: 'ahmedabad',
        landmarkStyle: 'gujarat_plains',
        accentColor: '#ec4899',
      },
      surat: {
        districtId: 'surat',
        landmarkStyle: 'gujarat_plains',
        accentColor: '#06b6d4',
      },
      vadodara: {
        districtId: 'vadodara',
        landmarkStyle: 'gujarat_plains',
        accentColor: '#f59e0b',
      },
      mehsana: {
        districtId: 'mehsana',
        landmarkStyle: 'kutch_rann',
        accentColor: '#ec4899',
      },
    },
  },

  india_default: {
    id: 'india_default',
    displayName: 'India • Heartland Agricultural Terraces',
    palettes: {
      day: {
        skyTop: '#0369a1',
        skyMid: '#38bdf8',
        skyBottom: '#dcfce7',
        celestialColor: '#fde047',
        celestialGlow: 'rgba(253, 224, 71, 0.45)',
        cloudFill: '#ffffff',
        cloudShadow: '#bae6fd',
        farRidge: '#15803d',
        midLandscape: '#16a34a',
        nearField: '#14532d',
        accent: '#f59e0b',
        scrimStart: 'rgba(8, 28, 36, 0.72)',
        scrimMid: 'rgba(10, 38, 44, 0.42)',
        scrimEnd: 'rgba(8, 30, 38, 0.54)',
      },
      cloudy: {
        skyTop: '#335c67',
        skyMid: '#6b9080',
        skyBottom: '#cce3de',
        celestialColor: '#fef3c7',
        celestialGlow: 'rgba(254, 243, 199, 0.28)',
        cloudFill: '#f1f5f9',
        cloudShadow: '#94a3b8',
        farRidge: '#1b4332',
        midLandscape: '#2d6a4f',
        nearField: '#1b4332',
        accent: '#eab308',
        scrimStart: 'rgba(10, 26, 30, 0.74)',
        scrimMid: 'rgba(14, 34, 38, 0.46)',
        scrimEnd: 'rgba(10, 26, 30, 0.58)',
      },
      rainy: {
        skyTop: '#1e3a4c',
        skyMid: '#3a6073',
        skyBottom: '#789ba8',
        celestialColor: '#cbd5e1',
        celestialGlow: 'rgba(203, 213, 225, 0.2)',
        cloudFill: '#94a3b8',
        cloudShadow: '#475569',
        farRidge: '#133c2e',
        midLandscape: '#1c543a',
        nearField: '#0f3322',
        accent: '#eab308',
        scrimStart: 'rgba(8, 20, 28, 0.76)',
        scrimMid: 'rgba(12, 28, 36, 0.5)',
        scrimEnd: 'rgba(8, 20, 28, 0.62)',
      },
      thunderstorm: {
        skyTop: '#0f172a',
        skyMid: '#1e293b',
        skyBottom: '#475569',
        celestialColor: '#94a3b8',
        celestialGlow: 'rgba(148, 163, 184, 0.14)',
        cloudFill: '#64748b',
        cloudShadow: '#334155',
        farRidge: '#0e2920',
        midLandscape: '#143b2a',
        nearField: '#0a2218',
        accent: '#f59e0b',
        scrimStart: 'rgba(6, 12, 22, 0.8)',
        scrimMid: 'rgba(10, 18, 30, 0.54)',
        scrimEnd: 'rgba(6, 12, 22, 0.64)',
      },
      night: {
        skyTop: '#061224',
        skyMid: '#102542',
        skyBottom: '#1d3c66',
        celestialColor: '#fef9c3',
        celestialGlow: 'rgba(254, 249, 195, 0.36)',
        cloudFill: '#475569',
        cloudShadow: '#1e293b',
        farRidge: '#0b2920',
        midLandscape: '#0f3827',
        nearField: '#072116',
        accent: '#f59e0b',
        scrimStart: 'rgba(4, 10, 20, 0.78)',
        scrimMid: 'rgba(8, 18, 34, 0.48)',
        scrimEnd: 'rgba(6, 12, 26, 0.6)',
      },
      unavailable: createUnavailablePalette('#274738', '#2c533c', '#1a3827', '#ca8a04'),
    },
    defaultVariant: {
      districtId: 'default',
      landmarkStyle: 'indian_farmland',
      accentColor: '#eab308',
    },
    districts: {},
  },
};

/**
 * Derives environmental atmosphere from live Open-Meteo telemetry without fabricating missing fields.
 */
export function resolveWeatherAtmosphere(weather?: WeatherSignal | null): WeatherAtmosphere {
  if (
    !weather ||
    weather.status === 'UNAVAILABLE' ||
    weather.classification === 'UNAVAILABLE' ||
    weather.impactLevel === 'UNAVAILABLE'
  ) {
    return {
      mode: 'unavailable',
      isNight: false,
      isWindy: false,
      windSpeedFactor: 1,
      hasLiveTelemetry: false,
    };
  }

  const hasLiveTelemetry =
    typeof weather.weatherCode === 'number' ||
    typeof weather.temperatureC === 'number' ||
    typeof weather.isDay === 'boolean';

  const isNight = weather.isDay === false;
  const wind = typeof weather.windSpeedKmh === 'number' ? weather.windSpeedKmh : 0;
  const precip = typeof weather.precipitationMm === 'number' ? weather.precipitationMm : 0;
  const isWindy = wind >= 18;
  const windSpeedFactor = wind >= 35 ? 2.1 : wind >= 18 ? 1.55 : 1.0;

  let mode: WeatherAtmosphereMode = 'sunny';
  const code = weather.weatherCode;

  if (typeof code === 'number') {
    if (code >= 95 || [65, 67, 82, 86].includes(code)) {
      mode = 'thunderstorm';
    } else if ((code >= 51 && code <= 66) || (code >= 71 && code <= 85) || precip >= 0.4) {
      mode = 'rainy';
    } else if (code === 2 || code === 3 || code === 45 || code === 48) {
      mode = 'cloudy';
    } else {
      mode = 'sunny';
    }
  } else {
    const eventText = (weather.events || [])
      .map((e) => `${e.eventType} ${e.description ?? ''}`)
      .join(' ')
      .toUpperCase();

    if (/STORM|THUNDER|LIGHTNING|HAIL/.test(eventText) || weather.impactLevel === 'CRITICAL') {
      mode = 'thunderstorm';
    } else if (/RAIN|DRIZZLE|SHOWER|WATERLOGGING/.test(eventText) || weather.impactLevel === 'HIGH') {
      mode = 'rainy';
    } else if (/CLOUD|FOG|OVERCAST|MIST/.test(eventText) || weather.impactLevel === 'MODERATE') {
      mode = 'cloudy';
    } else if (!hasLiveTelemetry && weather.classification === 'SEEDED' && weather.impactLevel === 'LOW') {
      mode = 'sunny';
    } else if (!hasLiveTelemetry) {
      mode = 'unavailable';
    }
  }

  return {
    mode,
    isNight,
    isWindy,
    windSpeedFactor,
    hasLiveTelemetry,
  };
}

export function resolveRegionalTheme(
  stateId?: string,
  districtId?: string,
  weather?: WeatherSignal | null
): ResolvedRegionalTheme {
  const sKey = (stateId || '').trim().toLowerCase();
  const dKey = (districtId || '').trim().toLowerCase().replace(/\s+/g, '_');

  let themeId: RegionalThemeId = 'india_default';
  if (sKey === 'maharashtra' || sKey === 'mh') themeId = 'maharashtra';
  else if (sKey === 'rajasthan' || sKey === 'rj') themeId = 'rajasthan';
  else if (sKey === 'gujarat' || sKey === 'gj') themeId = 'gujarat';

  const theme = REGIONAL_THEMES[themeId];
  const variant = theme.districts[dKey] || theme.defaultVariant;
  const atmosphere = resolveWeatherAtmosphere(weather);

  const paletteKey = atmosphere.isNight
    ? 'night'
    : atmosphere.mode === 'sunny'
      ? 'day'
      : atmosphere.mode;
  const activePalette = theme.palettes[paletteKey];

  return {
    theme,
    variant,
    atmosphere,
    activePalette,
  };
}
