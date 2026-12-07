import { useEffect, useState } from 'react';
import type { FarmerContext, WeatherSignal } from '../types';
import { apiClient } from '../api/client';

const liveWeatherRequestCache = new Map<string, Promise<WeatherSignal | null>>();
const liveWeatherValueCache = new Map<string, { data: WeatherSignal; expiresAt: number }>();
const CLIENT_TTL_MS = 5 * 60 * 1000; // 5 minutes

function fetchDeduplicatedLiveWeather(
  coordKey: string,
  latitude: number,
  longitude: number,
  stateId?: string,
  districtId?: string
): Promise<WeatherSignal | null> {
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
    .catch(() => null)
    .finally(() => {
      liveWeatherRequestCache.delete(coordKey);
    });

  liveWeatherRequestCache.set(coordKey, requestPromise);
  return requestPromise;
}

/**
 * Fetches live Open-Meteo weather for farmer coordinates with deduplication and clean fallback.
 */
export function useLiveWeather(farmerContext?: FarmerContext) {
  const latitude = farmerContext?.latitude;
  const longitude = farmerContext?.longitude;
  const stateId = farmerContext?.stateId;
  const districtId = farmerContext?.districtId;

  const coordKey =
    typeof latitude === 'number' && typeof longitude === 'number'
      ? `${latitude.toFixed(2)},${longitude.toFixed(2)},${stateId || ''},${districtId || ''}`
      : null;

  const [state, setState] = useState<{
    coordKey: string;
    data: WeatherSignal | null;
  } | null>(null);

  useEffect(() => {
    if (typeof latitude !== 'number' || typeof longitude !== 'number' || !coordKey) {
      return;
    }

    let cancelled = false;

    fetchDeduplicatedLiveWeather(coordKey, latitude, longitude, stateId, districtId).then(
      (res) => {
        if (!cancelled) {
          setState({ coordKey, data: res });
        }
      }
    );

    return () => {
      cancelled = true;
    };
  }, [latitude, longitude, stateId, districtId, coordKey]);

  const liveWeather = coordKey && state?.coordKey === coordKey ? state.data : null;
  const isLoading = Boolean(coordKey && state?.coordKey !== coordKey);

  return { liveWeather, isLoading };
}
