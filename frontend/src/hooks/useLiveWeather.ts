import { useEffect, useRef, useState } from 'react';
import type { FarmerContext, WeatherSignal } from '../types';
import { apiClient } from '../api/client';

const liveWeatherRequestCache = new Map<string, Promise<WeatherSignal>>();
const liveWeatherValueCache = new Map<string, { data: WeatherSignal; expiresAt: number }>();
const CLIENT_TTL_MS = 5 * 60 * 1000; // 5 minutes

export const UNAVAILABLE_WEATHER_FALLBACK: WeatherSignal = {
  status: 'UNAVAILABLE',
  impactLevel: 'UNAVAILABLE',
  events: [],
  classification: 'UNAVAILABLE',
  sourceLabel: 'Open-Meteo Live Forecast API (Unavailable)',
};

function hasVerifiedOpenMeteoResponse(weather?: WeatherSignal | null): boolean {
  if (!weather) return false;
  if (weather.classification === 'REAL' || weather.classification === 'CACHED_REAL') {
    return true;
  }
  return (
    weather.classification === 'UNAVAILABLE' &&
    weather.sourceLabel.toLowerCase().includes('open-meteo')
  );
}

function fetchDeduplicatedLiveWeather(
  coordKey: string,
  latitude: number,
  longitude: number,
  stateId?: string,
  districtId?: string
): Promise<WeatherSignal> {
  const cached = liveWeatherValueCache.get(coordKey);
  if (cached && cached.expiresAt > Date.now()) {
    return Promise.resolve(cached.data);
  }

  const existingPromise = liveWeatherRequestCache.get(coordKey);
  if (existingPromise) {
    return existingPromise;
  }

  const requestPromise = apiClient
    .getLiveWeather(latitude, longitude, stateId, districtId)
    .then((res) => {
      liveWeatherValueCache.set(coordKey, {
        data: res,
        expiresAt: Date.now() + CLIENT_TTL_MS,
      });
      return res;
    })
    .catch(() => UNAVAILABLE_WEATHER_FALLBACK)
    .finally(() => {
      liveWeatherRequestCache.delete(coordKey);
    });

  liveWeatherRequestCache.set(coordKey, requestPromise);
  return requestPromise;
}

/**
 * Shared dashboard-level live Open-Meteo weather hook.
 * Reuses weather already fetched during POST /analysis/run when available,
 * deduplicates concurrent requests, and prevents stale location overrides.
 */
export function useLiveWeather(
  farmerContext?: FarmerContext,
  initialWeather?: WeatherSignal | null
) {
  const latitude = farmerContext?.latitude;
  const longitude = farmerContext?.longitude;
  const stateId = farmerContext?.stateId;
  const districtId = farmerContext?.districtId;

  const coordKey =
    typeof latitude === 'number' && typeof longitude === 'number'
      ? `${latitude.toFixed(2)},${longitude.toFixed(2)},${stateId || ''},${districtId || ''}`
      : null;

  const alreadyHasOpenMeteo = hasVerifiedOpenMeteoResponse(initialWeather);
  const activeCoordRef = useRef<string | null>(coordKey);

  const [state, setState] = useState<{
    coordKey: string;
    data: WeatherSignal;
  } | null>(null);

  useEffect(() => {
    activeCoordRef.current = coordKey;
    if (
      typeof latitude !== 'number' ||
      typeof longitude !== 'number' ||
      !coordKey ||
      alreadyHasOpenMeteo
    ) {
      return;
    }

    let cancelled = false;

    fetchDeduplicatedLiveWeather(coordKey, latitude, longitude, stateId, districtId).then(
      (res) => {
        if (!cancelled && activeCoordRef.current === coordKey) {
          setState({ coordKey, data: res });
        }
      }
    );

    return () => {
      cancelled = true;
    };
  }, [latitude, longitude, stateId, districtId, coordKey, alreadyHasOpenMeteo]);

  if (alreadyHasOpenMeteo && initialWeather) {
    return {
      liveWeather: initialWeather,
      isLoading: false,
    };
  }

  const liveWeather =
    coordKey && state?.coordKey === coordKey ? state.data : null;
  const isLoading = Boolean(coordKey && !alreadyHasOpenMeteo && state?.coordKey !== coordKey);

  return { liveWeather, isLoading };
}
