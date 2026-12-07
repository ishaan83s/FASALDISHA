/*
 * From Uiverse.io by sahilxkhadka - https://uiverse.io/sahilxkhadka/rotten-sloth-50
 * MIT License, Copyright (c) sahilxkhadka (Sahil Khadka)
 */
/**
 * WeatherImpactCard Component: Contextual Weather & Transit Advisory.
 * SSOT Reference: 06_FRONTEND_CONTRACT.md, Section 7 "Weather Impact".
 */
import React, { useId } from 'react';
import type { FarmerContext, WeatherSignal } from '../types';
import { UNAVAILABLE_WEATHER_FALLBACK, useLiveWeather } from '../hooks/useLiveWeather';
import { useLanguage } from '../i18n';
import { CloudOff, CloudRain, Sun, AlertTriangle, Droplets, Wind, Radio } from 'lucide-react';
import styles from './WeatherImpactCard.module.css';

type WeatherVisualCondition =
  | 'sunny'
  | 'partly-cloudy'
  | 'cloudy'
  | 'rain'
  | 'storm'
  | 'unavailable';

interface WeatherImpactCardProps {
  weather: WeatherSignal;
  commodityName: string;
  farmerContext?: FarmerContext;
  sharedLiveWeather?: WeatherSignal | null;
  isLoadingWeather?: boolean;
}

function getWeatherVisualCondition(weather: WeatherSignal): WeatherVisualCondition {
  if (
    weather.status === 'UNAVAILABLE' ||
    weather.classification === 'UNAVAILABLE' ||
    weather.impactLevel === 'UNAVAILABLE'
  ) {
    return 'unavailable';
  }

  const code = weather.weatherCode;
  if (typeof code === 'number') {
    if (code === 0 || code === 1) return 'sunny';
    if (code === 2) return 'partly-cloudy';
    if (code === 3 || code === 45 || code === 48) return 'cloudy';
    if ([65, 67, 82, 86, 95, 96, 99].includes(code)) return 'storm';
    if ((code >= 51 && code <= 66) || (code >= 71 && code <= 85)) return 'rain';
  }

  const combinedEventText = (weather.events || [])
    .map((evt) => `${evt.eventType} ${evt.description ?? ''}`)
    .join(' ')
    .toUpperCase();

  if (
    /STORM|THUNDER|LIGHTNING|CYCLO|HAIL|HEAVY_RAIN|WATERLOGGING|UNSEASONAL_HEAVY_RAINFALL/.test(
      combinedEventText
    )
  ) {
    return 'storm';
  }

  if (/RAIN|DRIZZLE|SHOWER|MONSOON|WET/.test(combinedEventText)) {
    return 'rain';
  }

  if (/CLOUD|OVERCAST|FOG|MIST|HAZE/.test(combinedEventText)) {
    return 'cloudy';
  }

  if (weather.impactLevel === 'CRITICAL' || weather.impactLevel === 'HIGH') {
    return 'storm';
  }

  if (weather.impactLevel === 'MODERATE') {
    return 'rain';
  }

  return 'sunny';
}

function translateWmoCondition(
  weatherCode: number | null | undefined,
  fallbackLabel: string | null | undefined,
  conditions: {
    clearSky: string;
    mainlyClear: string;
    partlyCloudy: string;
    overcast: string;
    fog: string;
    drizzle: string;
    rain: string;
    heavyRain: string;
    snow: string;
    showers: string;
    thunderstorm: string;
  }
): string {
  if (typeof weatherCode === 'number') {
    if (weatherCode === 0) return conditions.clearSky;
    if (weatherCode === 1) return conditions.mainlyClear;
    if (weatherCode === 2) return conditions.partlyCloudy;
    if (weatherCode === 3) return conditions.overcast;
    if (weatherCode === 45 || weatherCode === 48) return conditions.fog;
    if (weatherCode >= 51 && weatherCode <= 57) return conditions.drizzle;
    if (weatherCode === 65 || weatherCode === 67 || weatherCode === 82) return conditions.heavyRain;
    if (weatherCode >= 61 && weatherCode <= 66) return conditions.rain;
    if ((weatherCode >= 71 && weatherCode <= 77) || weatherCode === 85 || weatherCode === 86) {
      return conditions.snow;
    }
    if (weatherCode >= 80 && weatherCode <= 81) return conditions.showers;
    if (weatherCode >= 95) return conditions.thunderstorm;
  }
  return fallbackLabel || '';
}

const WeatherConditionGraphic: React.FC<{ condition: WeatherVisualCondition }> = ({ condition }) => {
  if (condition === 'unavailable') {
    return (
      <svg
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-hidden="true"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
      >
        <circle cx="32" cy="32" r="21" fill="rgba(226, 232, 240, 0.16)" stroke="#cbd5e1" strokeWidth="2.5" strokeDasharray="4 4" />
        <path
          fill="none"
          stroke="#e2e8f0"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
          d="M21 38h21a7 7 0 0 0 1-13.9A9.5 9.5 0 0 0 24.4 22 6.5 6.5 0 0 0 21 38Z"
        />
        <line x1="18" y1="45" x2="46" y2="17" stroke="#fca5a5" strokeWidth="3" strokeLinecap="round" />
      </svg>
    );
  }

  if (condition === 'sunny') {
    return (
      <svg
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-hidden="true"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
      >
        <circle cx="32" cy="32" r="22" fill="#ffce31" className={styles.animSunGlow} />
        <g className={styles.animSunRays} stroke="#ffce31" strokeWidth="4" strokeLinecap="round">
          <line x1="32" y1="5" x2="32" y2="12" />
          <line x1="32" y1="52" x2="32" y2="59" />
          <line x1="5" y1="32" x2="12" y2="32" />
          <line x1="52" y1="32" x2="59" y2="32" />
          <line x1="12.9" y1="12.9" x2="17.9" y2="17.9" />
          <line x1="46.1" y1="46.1" x2="51.1" y2="51.1" />
          <line x1="51.1" y1="12.9" x2="46.1" y2="17.9" />
          <line x1="17.9" y1="46.1" x2="12.9" y2="51.1" />
        </g>
        <circle cx="32" cy="32" r="14" fill="#ffce31" />
        <circle cx="28" cy="27" r="6" fill="#ffe885" opacity="0.7" />
      </svg>
    );
  }

  if (condition === 'partly-cloudy') {
    return (
      <svg
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-hidden="true"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
      >
        <g className={styles.animSunPeeking} stroke="#ffce31" strokeWidth="3" strokeLinecap="round">
          <line x1="42" y1="6" x2="42" y2="11" />
          <line x1="42" y1="33" x2="42" y2="38" />
          <line x1="26" y1="22" x2="31" y2="22" />
          <line x1="53" y1="22" x2="58" y2="22" />
          <line x1="30.7" y1="10.7" x2="34.2" y2="14.2" />
          <line x1="49.8" y1="29.8" x2="53.3" y2="33.3" />
          <line x1="53.3" y1="10.7" x2="49.8" y2="14.2" />
          <line x1="34.2" y1="29.8" x2="30.7" y2="33.3" />
        </g>
        <circle cx="42" cy="22" r="9.5" fill="#ffce31" />
        <g className={styles.animCloud}>
          <path
            fill="#ffffff"
            d="M15 48h26.5c4.5 0 8.2-3.7 8.2-8.2 0-4.1-3-7.5-6.9-8.1-.7-5.9-5.7-10.2-11.7-10.2-4.6 0-8.6 2.5-10.6 6.3-.8-.2-1.6-.3-2.5-.3-5.2 0-9.6 4.1-10 9.2-2.7 1-4.6 3.5-4.6 6.5 0 2.7 2.2 4.8 4.9 4.8H15z"
          />
          <path
            fill="#b6c1d1"
            d="M41.5 49.5H15c-3.5 0-6.3-2.8-6.3-6.3 0-.8.2-1.5.5-2.3.7 2.7 3.1 4.7 6 4.7h26.3c3.7 0 6.7-3 6.7-6.7 0-3-1.9-5.6-4.7-6.5.3-1 .4-2 .4-3 3.7 1.1 6.5 4.5 6.5 8.6 0 4.9-4 8.9-8.9 8.9z"
          />
        </g>
      </svg>
    );
  }

  if (condition === 'cloudy') {
    return (
      <svg
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-hidden="true"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
      >
        <g className={styles.animCloudSecondary}>
          <path
            fill="#b6c1d1"
            d="M20 40h28c4.4 0 8-3.6 8-8 0-4-2.9-7.3-6.8-7.9C48.5 18.4 43.7 14 37.8 14c-4.5 0-8.4 2.5-10.4 6.2-.8-.2-1.6-.3-2.4-.3-5.2 0-9.5 4-9.9 9.1C12.2 29.8 10 32.5 10 35.6c0 2.5 2 4.4 4.5 4.4H20z"
          />
        </g>
        <g className={styles.animCloud}>
          <path
            fill="#ffffff"
            d="M16 48h27.5c4.7 0 8.5-3.8 8.5-8.5 0-4.2-3.1-7.8-7.2-8.4C44.1 25 39 20.5 32.7 20.5c-4.7 0-8.8 2.6-10.9 6.5-.8-.2-1.7-.3-2.6-.3-5.4 0-9.9 4.2-10.3 9.5C6.1 37.2 4 39.8 4 43c0 2.8 2.2 5 5 5h7z"
          />
          <path
            fill="#b6c1d1"
            d="M43.5 49.5H16c-3.6 0-6.5-2.9-6.5-6.5 0-.8.2-1.6.5-2.4.7 2.8 3.2 4.9 6.2 4.9h27.3c3.9 0 7-3.1 7-7 0-3-2-5.8-4.9-6.7.3-1 .4-2 .4-3.1 3.9 1.1 6.7 4.7 6.7 8.9 0 5.1-4.1 9.2-9.2 9.2z"
          />
        </g>
      </svg>
    );
  }

  if (condition === 'rain') {
    return (
      <svg
        preserveAspectRatio="xMidYMid meet"
        role="img"
        aria-hidden="true"
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
      >
        <g fill="#75d6ff">
          <g className={styles.animRainA}>
            <path d="M16.8 43.9c-.5 1.5-.1 3 1 3.4 1.1.4 2.4-.5 3-2 .6-1.8.7-4.1.2-6.9-2.1 1.9-3.6 3.8-4.2 5.5" />
            <path d="M32.8 45.9c-.5 1.5-.1 3 1 3.4 1.1.4 2.4-.5 3-2 .6-1.8.7-4.1.2-6.9-2.1 1.9-3.6 3.8-4.2 5.5" />
            <path d="M47.8 42.9c-.5 1.5-.1 3 1 3.4 1.1.4 2.4-.5 3-2 .6-1.8.7-4.1.2-6.9-2.1 1.9-3.6 3.8-4.2 5.5" />
          </g>
          <g className={styles.animRainB}>
            <path d="M23.5 55.4c-.5 1.5-.1 3 1 3.4 1.1.4 2.4-.5 3-2 .6-1.8.7-4.1.2-6.9-2.1 1.9-3.6 3.8-4.2 5.5" />
            <path d="M39.5 56.4c-.5 1.5-.1 3 1 3.4 1.1.4 2.4-.5 3-2 .6-1.8.7-4.1.2-6.9-2.1 1.9-3.6 3.8-4.2 5.5" />
          </g>
        </g>
        <g className={styles.animCloud}>
          <path
            fill="#ffffff"
            d="M18.2 32.5c-.8 0-1.6-.1-2.4-.4c-3.1-1-5.3-3.9-5.3-7.2c0-2.2 1-4.3 2.6-5.7c.4-.4.9-.7 1.4-1l.5-1.8c1.3-4.4 5.4-7.5 10-7.5c.5 0 .9 0 1.5.1c.4.1.8.1 1.2.3l.2-.4c1.9-3.3 5.4-5.4 9.2-5.4C43 3.5 47.7 8.2 47.7 14v1c.4.2.9.4 1.3.6c2.8 1.6 4.5 4.6 4.5 7.8c0 4.2-2.9 7.8-7 8.8c-.7.2-1.4.2-2 .2H18.2z"
          />
          <path
            fill="#b6c1d1"
            d="M37.1 5c5 0 9 4 9 8.9v.7c-2.1.2-4 1-5.4 2.3c1.1-.6 2.4-1 3.7-1c.5 0 1 .1 1.5.1c.8.2 1.6.5 2.3.9c2.3 1.3 3.8 3.7 3.8 6.5c0 3.6-2.5 6.5-5.8 7.3c-.7.2-1.2.3-1.8.3H18.2c-.7 0-1.3-.1-1.9-.3c-2.4-.8-4.2-3.1-4.2-5.8c0-1.8.8-3.5 2.1-4.6c.6-.5 1.3-.9 2-1.2c.6-.2 1.3-.3 2-.3c2 0 3.7.9 4.9 2.4h.1c-1.3-2.4-3.7-4.1-6.6-4.3c1.1-3.7 4.5-6.4 8.5-6.4c.4 0 .9 0 1.3.1c.8.1 1.6.3 2.3.7c2.7 1.2 4.7 3.7 5.1 6.8V18c0-3.4-1.8-6.5-4.5-8.3C30.8 6.9 33.8 5 37.1 5m0-3C33 2 29.2 4.1 27 7.6h-.3c-.6-.1-1.2-.1-1.7-.1c-5.3 0-10 3.5-11.4 8.6l-.3 1.2c-.4.2-.7.5-1.1.8c-2 1.7-3.1 4.2-3.1 6.9c0 4 2.5 7.4 6.3 8.7c.9.3 1.9.5 2.9.5h26.2c.8 0 1.6-.1 2.4-.3c4.8-1.1 8.2-5.3 8.2-10.3c0-3.8-2-7.3-5.3-9.1c-.2-.1-.3-.2-.5-.3v-.1C49.2 7.4 43.8 2 37.1 2z"
          />
        </g>
      </svg>
    );
  }

  return (
    <svg
      fill="#000000"
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-hidden="true"
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
    >
      <g strokeWidth="0" />
      <g strokeLinejoin="round" strokeLinecap="round" />
      <g>
        <g fill="#75d6ff">
          <g className={styles.animRainA}>
            <path d="M10.8 42.9c-.5 1.5-.1 3 1 3.4c1.1.4 2.4-.5 3-2c.6-1.8.7-4.1.2-6.9c-2.1 1.9-3.6 3.8-4.2 5.5" />
            <path d="M51.5 37.4c-2.1 1.8-3.6 3.7-4.2 5.5c-.5 1.5-.1 3 1 3.4c1.1.4 2.4-.5 3-2c.5-1.7.6-4.1.2-6.9" />
            <path d="M38.2 55.9c-.5 1.5-.1 3 1 3.4s2.4-.5 3-2c.6-1.8.7-4.1.2-6.9c-2 1.9-3.5 3.8-4.2 5.5" />
          </g>
          <g className={styles.animRainB}>
            <path d="M13.2 57.4c.6-1.8.7-4.1.2-6.9c-2.1 1.8-3.6 3.7-4.2 5.5c-.5 1.5-.1 3 1 3.4c1.1.4 2.5-.5 3-2" />
            <path d="M46.9 55.9c-.5 1.5-.1 3 1 3.4s2.4-.5 3-2c.6-1.8.7-4.1.2-6.9c-2.1 1.9-3.6 3.8-4.2 5.5" />
            <path d="M18.6 55.9c-.5 1.5-.1 3 1 3.4s2.4-.5 3-2c.6-1.8.7-4.1.2-6.9c-2.1 1.9-3.6 3.8-4.2 5.5" />
          </g>
        </g>
        <path
          d="M24.5 31.9l-4.9 16.2h12.5L27.9 62l16.5-20.2H32.5l2.9-9.9z"
          fill="#ffce31"
          className={styles.animLightning}
        />
        <g className={styles.animCloud}>
          <path
            fill="#ffffff"
            d="M18.2 32.5c-.8 0-1.6-.1-2.4-.4c-3.1-1-5.3-3.9-5.3-7.2c0-2.2 1-4.3 2.6-5.7c.4-.4.9-.7 1.4-1l.5-1.8c1.3-4.4 5.4-7.5 10-7.5c.5 0 .9 0 1.5.1c.4.1.8.1 1.2.3l.2-.4c1.9-3.3 5.4-5.4 9.2-5.4C43 3.5 47.7 8.2 47.7 14v1c.4.2.9.4 1.3.6c2.8 1.6 4.5 4.6 4.5 7.8c0 4.2-2.9 7.8-7 8.8c-.7.2-1.4.2-2 .2H18.2z"
          />
          <path
            fill="#b6c1d1"
            d="M37.1 5c5 0 9 4 9 8.9v.7c-2.1.2-4 1-5.4 2.3c1.1-.6 2.4-1 3.7-1c.5 0 1 .1 1.5.1c.8.2 1.6.5 2.3.9c2.3 1.3 3.8 3.7 3.8 6.5c0 3.6-2.5 6.5-5.8 7.3c-.7.2-1.2.3-1.8.3H18.2c-.7 0-1.3-.1-1.9-.3c-2.4-.8-4.2-3.1-4.2-5.8c0-1.8.8-3.5 2.1-4.6c.6-.5 1.3-.9 2-1.2c.6-.2 1.3-.3 2-.3c2 0 3.7.9 4.9 2.4h.1c-1.3-2.4-3.7-4.1-6.6-4.3c1.1-3.7 4.5-6.4 8.5-6.4c.4 0 .9 0 1.3.1c.8.1 1.6.3 2.3.7c2.7 1.2 4.7 3.7 5.1 6.8V18c0-3.4-1.8-6.5-4.5-8.3C30.8 6.9 33.8 5 37.1 5m0-3C33 2 29.2 4.1 27 7.6h-.3c-.6-.1-1.2-.1-1.7-.1c-5.3 0-10 3.5-11.4 8.6l-.3 1.2c-.4.2-.7.5-1.1.8c-2 1.7-3.1 4.2-3.1 6.9c0 4 2.5 7.4 6.3 8.7c.9.3 1.9.5 2.9.5h26.2c.8 0 1.6-.1 2.4-.3c4.8-1.1 8.2-5.3 8.2-10.3c0-3.8-2-7.3-5.3-9.1c-.2-.1-.3-.2-.5-.3v-.1C49.2 7.4 43.8 2 37.1 2z"
          />
        </g>
      </g>
    </svg>
  );
};

export const WeatherImpactCard: React.FC<WeatherImpactCardProps> = ({
  weather,
  commodityName,
  farmerContext,
  sharedLiveWeather,
  isLoadingWeather,
}) => {
  const {
    t,
    translateCrop,
    translateClassification,
    translateDistrict,
    translateState,
  } = useLanguage();
  const gradientId = useId();
  const stateId = farmerContext?.stateId;
  const districtId = farmerContext?.districtId;

  // Use shared dashboard state when provided; otherwise fetch deduplicated live weather standalone
  const shouldFetchStandalone = sharedLiveWeather === undefined;
  const standalone = useLiveWeather(
    shouldFetchStandalone ? farmerContext : undefined,
    shouldFetchStandalone ? weather : undefined
  );

  const rawResolvedWeather =
    sharedLiveWeather !== undefined ? sharedLiveWeather : standalone.liveWeather ?? weather;
  const isLoadingLive =
    isLoadingWeather !== undefined ? isLoadingWeather : standalone.isLoading;

  // Guard against seeded fallback masquerading as live weather
  const activeWeather: WeatherSignal =
    rawResolvedWeather && rawResolvedWeather.classification !== 'SEEDED'
      ? rawResolvedWeather
      : isLoadingLive
        ? rawResolvedWeather || UNAVAILABLE_WEATHER_FALLBACK
        : UNAVAILABLE_WEATHER_FALLBACK;

  const isUnavailable =
    activeWeather.status === 'UNAVAILABLE' ||
    activeWeather.classification === 'UNAVAILABLE' ||
    activeWeather.impactLevel === 'UNAVAILABLE';

  const events = activeWeather.events || [];
  const hasSevereWeather =
    !isUnavailable &&
    (activeWeather.impactLevel === 'HIGH' || activeWeather.impactLevel === 'CRITICAL');
  const hasModerateWeather = !isUnavailable && activeWeather.impactLevel === 'MODERATE';
  const visualCondition = getWeatherVisualCondition(activeWeather);

  const getImpactBadge = () => {
    if (isUnavailable) {
      return {
        label: t('weather.unavailableStatusBadge'),
        badgeClass: styles.impactBadgeUnavailable,
        icon: <CloudOff className="w-3.5 h-3.5 text-slate-200 flex-shrink-0" aria-hidden="true" />,
        advice: t('weather.unavailableDesc'),
      };
    }
    if (hasSevereWeather) {
      return {
        label: t('weather.highImpactBadge'),
        badgeClass: styles.impactBadgeSevere,
        icon: <CloudRain className="w-3.5 h-3.5 text-rose-200 flex-shrink-0" aria-hidden="true" />,
        advice: t('weather.highImpactAdvice', { commodity: translateCrop(commodityName) }),
      };
    }
    if (hasModerateWeather) {
      return {
        label: t('weather.moderateBadge'),
        badgeClass: styles.impactBadgeModerate,
        icon: <CloudRain className="w-3.5 h-3.5 text-amber-200 flex-shrink-0" aria-hidden="true" />,
        advice: t('weather.moderateAdvice'),
      };
    }
    return {
      label: t('weather.clearBadge'),
      badgeClass: styles.impactBadgeClear,
      icon: <Sun className="w-3.5 h-3.5 text-emerald-200 flex-shrink-0" aria-hidden="true" />,
      advice: t('weather.clearAdvice'),
    };
  };

  const badge = getImpactBadge();
  const hasLiveTemp = !isUnavailable && typeof activeWeather.temperatureC === 'number';
  const hasRange =
    !isUnavailable &&
    typeof activeWeather.tempMaxC === 'number' &&
    typeof activeWeather.tempMinC === 'number';
  const formattedLocation =
    districtId && stateId
      ? `${translateDistrict(districtId)}, ${translateState(stateId)}`
      : activeWeather.locationName || null;
  const conditionText = !isUnavailable
    ? translateWmoCondition(
        activeWeather.weatherCode,
        activeWeather.conditionLabel,
        t('weather.conditions') as unknown as {
          clearSky: string;
          mainlyClear: string;
          partlyCloudy: string;
          overcast: string;
          fog: string;
          drizzle: string;
          rain: string;
          heavyRain: string;
          snow: string;
          showers: string;
          thunderstorm: string;
        }
      )
    : '';

  return (
    <article className={styles.card}>
      {/* Curved Purple Card Background SVG */}
      <svg
        fill="none"
        viewBox="0 0 342 175"
        preserveAspectRatio="none"
        xmlns="http://www.w3.org/2000/svg"
        className={styles.background}
        aria-hidden="true"
      >
        <path
          fill={`url(#${gradientId})`}
          d="M0 66.4396C0 31.6455 0 14.2484 11.326 5.24044C22.6519 -3.76754 39.6026 0.147978 73.5041 7.97901L307.903 62.1238C324.259 65.9018 332.436 67.7909 337.218 73.8031C342 79.8154 342 88.2086 342 104.995V131C342 151.742 342 162.113 335.556 168.556C329.113 175 318.742 175 298 175H44C23.2582 175 12.8873 175 6.44365 168.556C0 162.113 0 151.742 0 131V66.4396Z"
        />
        <defs>
          <linearGradient
            gradientUnits="userSpaceOnUse"
            y2="128"
            x2="354.142"
            y1="128"
            x1="0"
            id={gradientId}
          >
            <stop stopColor={isUnavailable ? '#475569' : '#5936B4'} />
            <stop stopColor={isUnavailable ? '#1e293b' : '#362A84'} offset="1" />
          </linearGradient>
        </defs>
      </svg>

      {/* Condition-Aware Animated Weather Graphic */}
      <div className={styles.cloud} aria-hidden="true">
        <WeatherConditionGraphic condition={visualCondition} />
      </div>

      {/* Header */}
      <header className={styles.header}>
        <div className={styles.heroMetrics}>
          {hasLiveTemp && (
            <p className={styles.mainText}>{Math.round(activeWeather.temperatureC as number)}°</p>
          )}
          <span className={`${styles.impactBadge} ${badge.badgeClass}`}>
            {badge.icon}
            <span>{badge.label}</span>
          </span>
        </div>
        <hgroup className={styles.titleGroup}>
          <h3 className={`${styles.title} font-heading`}>
            {isUnavailable ? t('weather.unavailableTitle') : t('weather.title')}
          </h3>
          <p className={styles.subtitle}>
            {isLoadingLive && !hasLiveTemp ? t('weather.loadingLive') : t('weather.subtitle')}
          </p>
        </hgroup>
      </header>

      {/* Live Open-Meteo Telemetry Row */}
      {(hasLiveTemp || (!isUnavailable && formattedLocation)) && (
        <div className={styles.liveSummary}>
          <div className={styles.liveSummaryLeft}>
            {hasRange && (
              <p className={styles.liveSummaryRange}>
                {t('weather.highLowTemp', {
                  max: Math.round(activeWeather.tempMaxC as number),
                  min: Math.round(activeWeather.tempMinC as number),
                })}
              </p>
            )}
            {formattedLocation && <p className={styles.liveSummaryLocation}>{formattedLocation}</p>}
            <div className={styles.liveSummaryMeta}>
              {typeof activeWeather.humidityPercent === 'number' && (
                <span className="inline-flex items-center gap-1">
                  <Droplets className="w-3 h-3" aria-hidden="true" />
                  {t('weather.humidityShort', {
                    value: Math.round(activeWeather.humidityPercent),
                  })}
                </span>
              )}
              {typeof activeWeather.windSpeedKmh === 'number' && (
                <span className="inline-flex items-center gap-1">
                  <Wind className="w-3 h-3" aria-hidden="true" />
                  {t('weather.windShort', {
                    value: Math.round(activeWeather.windSpeedKmh),
                  })}
                </span>
              )}
              {typeof activeWeather.precipitationMm === 'number' &&
                activeWeather.precipitationMm > 0 && (
                  <span>
                    {t('weather.precipShort', {
                      value: activeWeather.precipitationMm.toFixed(1),
                    })}
                  </span>
                )}
            </div>
          </div>
          {conditionText && <p className={styles.liveSummaryRight}>{conditionText}</p>}
        </div>
      )}

      {/* Decision-Centric Advisory */}
      <div className={styles.adviceBox}>
        <span className={styles.adviceHeading}>{t('weather.farmerSellingImpact')}</span>
        <p className={styles.adviceText}>{badge.advice}</p>
      </div>

      {/* Event Details / Live Source Provenance */}
      {!isUnavailable && events.length > 0 ? (
        <div className={styles.eventsList}>
          {events.map((evt, idx) => (
            <div key={idx} className={styles.info}>
              <div className={styles.infoLeft}>
                <AlertTriangle
                  className="w-3.5 h-3.5 text-amber-300 flex-shrink-0 mt-0.5"
                  aria-hidden="true"
                />
                <span className={styles.infoLeftText}>
                  {evt.eventType.replace(/_/g, ' ')}:{' '}
                  {evt.description || t('weather.activeAdvisory')}
                </span>
              </div>
              <span className={`${styles.infoRight} ${styles.textGray}`}>
                {translateClassification(evt.classification)}
              </span>
            </div>
          ))}
        </div>
      ) : (
        <div className={styles.info}>
          <div className={styles.infoLeft}>
            {isUnavailable ? (
              <CloudOff className="w-3.5 h-3.5 text-slate-300 flex-shrink-0 mt-0.5" aria-hidden="true" />
            ) : (
              <Radio className="w-3.5 h-3.5 text-emerald-300 flex-shrink-0 mt-0.5" aria-hidden="true" />
            )}
            <span className={styles.infoLeftText}>
              {activeWeather.classification === 'REAL' ||
              activeWeather.classification === 'CACHED_REAL'
                ? t('weather.liveSourceLabel')
                : activeWeather.sourceLabel}
            </span>
          </div>
          <span className={`${styles.infoRight} ${styles.textGray}`}>
            {translateClassification(activeWeather.classification)}
          </span>
        </div>
      )}
    </article>
  );
};
