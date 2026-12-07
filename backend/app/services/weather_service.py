"""
Weather & Meteorological Alert Service.
SSOT Reference: 02_DATA_AND_ML_SSOT.md, 13_JUDGE_PROOF_AND_P0_ACCEPTANCE.md
"""
import logging
import time
from threading import Lock
from typing import Dict, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.models import WeatherEventModel
from app.schemas.common import DataClassification, RiskLevel
from app.schemas.weather import WeatherEventDetail, WeatherSignal

logger = logging.getLogger("fasaldisha.weather")

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
_CACHE_TTL_SECONDS = 600  # 10 minutes
_weather_cache: Dict[Tuple[float, float], Tuple[float, WeatherSignal]] = {}
_cache_lock = Lock()

# WMO Weather interpretation codes (WW) -> (Condition Label, Base RiskLevel, Event Type)
_WMO_CODE_MAP: Dict[int, Tuple[str, RiskLevel, Optional[str]]] = {
    0: ("Clear Sky", RiskLevel.LOW, None),
    1: ("Mainly Clear", RiskLevel.LOW, None),
    2: ("Partly Cloudy", RiskLevel.LOW, None),
    3: ("Overcast", RiskLevel.LOW, "OVERCAST_CLOUD_COVER"),
    45: ("Fog", RiskLevel.LOW, "FOG_LOW_VISIBILITY"),
    48: ("Depositing Rime Fog", RiskLevel.LOW, "FOG_LOW_VISIBILITY"),
    51: ("Light Drizzle", RiskLevel.MODERATE, "LIGHT_DRIZZLE"),
    53: ("Moderate Drizzle", RiskLevel.MODERATE, "MODERATE_DRIZZLE"),
    55: ("Dense Drizzle", RiskLevel.MODERATE, "DENSE_DRIZZLE"),
    56: ("Light Freezing Drizzle", RiskLevel.MODERATE, "FREEZING_DRIZZLE"),
    57: ("Dense Freezing Drizzle", RiskLevel.HIGH, "FREEZING_DRIZZLE"),
    61: ("Slight Rain", RiskLevel.MODERATE, "LIGHT_RAINFALL"),
    63: ("Moderate Rain", RiskLevel.MODERATE, "MODERATE_RAINFALL"),
    65: ("Heavy Rain", RiskLevel.HIGH, "HEAVY_RAIN_AND_WATERLOGGING"),
    66: ("Light Freezing Rain", RiskLevel.MODERATE, "FREEZING_RAIN"),
    67: ("Heavy Freezing Rain", RiskLevel.HIGH, "HEAVY_FREEZING_RAIN"),
    71: ("Slight Snowfall", RiskLevel.MODERATE, "SNOWFALL"),
    73: ("Moderate Snowfall", RiskLevel.MODERATE, "SNOWFALL"),
    75: ("Heavy Snowfall", RiskLevel.HIGH, "HEAVY_SNOWFALL"),
    77: ("Snow Grains", RiskLevel.MODERATE, "SNOW_GRAINS"),
    80: ("Slight Rain Showers", RiskLevel.MODERATE, "RAIN_SHOWERS"),
    81: ("Moderate Rain Showers", RiskLevel.MODERATE, "RAIN_SHOWERS"),
    82: ("Violent Rain Showers", RiskLevel.HIGH, "HEAVY_RAIN_AND_WATERLOGGING"),
    85: ("Slight Snow Showers", RiskLevel.MODERATE, "SNOW_SHOWERS"),
    86: ("Heavy Snow Showers", RiskLevel.HIGH, "HEAVY_SNOW_SHOWERS"),
    95: ("Thunderstorm", RiskLevel.HIGH, "THUNDERSTORM_ALERT"),
    96: ("Thunderstorm with Slight Hail", RiskLevel.HIGH, "THUNDERSTORM_HAIL_ALERT"),
    99: ("Thunderstorm with Heavy Hail", RiskLevel.CRITICAL, "SEVERE_THUNDERSTORM_HAIL"),
}


def _describe_wmo_weather(
    weather_code: Optional[int],
    precipitation_mm: float,
    wind_speed_kmh: float,
    precip_prob: Optional[float],
) -> Tuple[str, RiskLevel, Optional[str]]:
    """Map WMO weather code and live measurements to human-readable condition & transit risk."""
    code = int(weather_code) if weather_code is not None else 0
    condition_label, impact_level, event_type = _WMO_CODE_MAP.get(
        code, ("Clear Sky", RiskLevel.LOW, None)
    )

    # Escalate based on observed precipitation or wind gusts
    if precipitation_mm >= 10.0:
        impact_level = RiskLevel.HIGH
        event_type = event_type or "HEAVY_RAIN_AND_WATERLOGGING"
    elif precipitation_mm >= 1.0 and impact_level == RiskLevel.LOW:
        impact_level = RiskLevel.MODERATE
        event_type = event_type or "ACTIVE_RAINFALL"
    elif wind_speed_kmh >= 45.0 and impact_level == RiskLevel.LOW:
        impact_level = RiskLevel.HIGH if wind_speed_kmh >= 60.0 else RiskLevel.MODERATE
        event_type = event_type or "HIGH_WIND_TRANSIT_ADVISORY"
    elif precip_prob is not None and precip_prob >= 70.0 and impact_level == RiskLevel.LOW:
        impact_level = RiskLevel.MODERATE
        event_type = event_type or "RAIN_PROBABILITY_ADVISORY"

    return condition_label, impact_level, event_type


class WeatherService:
    @staticmethod
    def fetch_open_meteo_weather(
        latitude: float,
        longitude: float,
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
        location_name: Optional[str] = None,
    ) -> Optional[WeatherSignal]:
        """
        Fetch live weather conditions and today's min/max forecast from Open-Meteo.
        Uses a 10-minute in-memory TTL cache keyed on ~11km coordinate grid.
        Returns None if Open-Meteo is unreachable or returns an unexpected payload.
        """
        cache_key = (round(latitude, 1), round(longitude, 1))
        now = time.monotonic()

        with _cache_lock:
            cached = _weather_cache.get(cache_key)
            if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
                cached_signal = cached[1].model_copy(deep=True)
                cached_signal.classification = DataClassification.CACHED_REAL
                if location_name:
                    cached_signal.location_name = location_name
                return cached_signal

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
            "forecast_days": 1,
            "timezone": "auto",
        }

        try:
            response = httpx.get(OPEN_METEO_URL, params=params, timeout=4.0)
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            logger.warning(
                "Open-Meteo live fetch failed for (%.3f, %.3f): %s: %s",
                latitude,
                longitude,
                type(exc).__name__,
                exc,
            )
            return None

        current = payload.get("current") or {}
        daily = payload.get("daily") or {}

        temp_c = current.get("temperature_2m")
        humidity = current.get("relative_humidity_2m")
        precipitation = float(current.get("precipitation") or 0.0)
        wind_speed = float(current.get("wind_speed_10m") or 0.0)
        weather_code = current.get("weather_code")
        observed_at = current.get("time")
        raw_is_day = current.get("is_day")
        is_day = bool(int(raw_is_day)) if raw_is_day is not None else None

        daily_max_list = daily.get("temperature_2m_max") or []
        daily_min_list = daily.get("temperature_2m_min") or []
        daily_prob_list = daily.get("precipitation_probability_max") or []
        daily_date_list = daily.get("time") or []

        temp_max_c = float(daily_max_list[0]) if daily_max_list else temp_c
        temp_min_c = float(daily_min_list[0]) if daily_min_list else temp_c
        precip_prob = float(daily_prob_list[0]) if daily_prob_list else None
        event_date = str(daily_date_list[0]) if daily_date_list else None

        condition_label, impact_level, event_type = _describe_wmo_weather(
            weather_code=weather_code,
            precipitation_mm=precipitation,
            wind_speed_kmh=wind_speed,
            precip_prob=precip_prob,
        )

        resolved_loc = location_name
        if not resolved_loc and district_id:
            dist_title = district_id.replace("_", " ").strip().title()
            state_title = state_id.replace("_", " ").strip().title() if state_id else None
            resolved_loc = f"{dist_title}, {state_title}" if state_title else dist_title

        events = []
        if event_type and (impact_level != RiskLevel.LOW or (weather_code is not None and int(weather_code) >= 45)):
            area_label = resolved_loc or f"({latitude:.2f}°N, {longitude:.2f}°E)"
            events.append(
                WeatherEventDetail(
                    event_id=f"open_meteo_{cache_key[0]}_{cache_key[1]}",
                    event_type=event_type,
                    severity=impact_level,
                    event_date=event_date,
                    description=(
                        f"{condition_label} in {area_label} "
                        f"({precipitation:.1f} mm precip, {wind_speed:.0f} km/h wind)"
                    ),
                    classification=DataClassification.REAL,
                    source_label="Open-Meteo Live Forecast API",
                )
            )

        signal = WeatherSignal(
            status="ACTIVE",
            impact_level=impact_level,
            events=events,
            classification=DataClassification.REAL,
            source_label="Open-Meteo Live Forecast API",
            temperature_c=float(temp_c) if temp_c is not None else None,
            temp_max_c=float(temp_max_c) if temp_max_c is not None else None,
            temp_min_c=float(temp_min_c) if temp_min_c is not None else None,
            weather_code=int(weather_code) if weather_code is not None else None,
            condition_label=condition_label,
            humidity_percent=float(humidity) if humidity is not None else None,
            wind_speed_kmh=wind_speed,
            precipitation_mm=precipitation,
            precipitation_probability=precip_prob,
            location_name=resolved_loc,
            observed_at=str(observed_at) if observed_at else None,
            is_day=is_day,
        )

        with _cache_lock:
            _weather_cache[cache_key] = (now, signal.model_copy(deep=True))

        return signal

    @staticmethod
    def get_live_weather(
        latitude: float,
        longitude: float,
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
        location_name: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> WeatherSignal:
        """
        Dedicated live weather lookup for the Weather Card.
        Prioritizes live Open-Meteo data and falls back to get_weather_signal only if offline.
        """
        live = WeatherService.fetch_open_meteo_weather(
            latitude=latitude,
            longitude=longitude,
            state_id=state_id,
            district_id=district_id,
            location_name=location_name,
        )
        if live is not None:
            return live

        return WeatherService.get_weather_signal(
            latitude=latitude,
            longitude=longitude,
            state_id=state_id,
            district_id=district_id,
            db=db,
        )

    @staticmethod
    def get_weather_signal(
        latitude: float,
        longitude: float,
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
        db: Optional[Session] = None,
        force_seeded_scenario: Optional[bool] = None,
    ) -> WeatherSignal:
        """
        Retrieves active weather impact and meteorological alerts.
        Prioritizes:
        1. Database registered alerts / deterministic seeded severe weather scenario (for judge demo when enabled)
        2. Live Open-Meteo meteorological forecast API (REAL / CACHED_REAL)
        3. Normal baseline fallback if offline
        """
        use_seeded_demo = (
            force_seeded_scenario
            if force_seeded_scenario is not None
            else settings.SEEDED_RISK_OVERRIDE_SCENARIO_ENABLED
        )

        # Check DB for active weather events in proximity
        if db and use_seeded_demo:
            event = None
            if district_id:
                event = (
                    db.query(WeatherEventModel)
                    .filter(
                        WeatherEventModel.district_id == district_id.lower().strip(),
                        WeatherEventModel.active == True,
                    )
                    .first()
                )

            if event:
                sev = RiskLevel(event.severity) if event.severity in RiskLevel.__members__ else RiskLevel.HIGH
                return WeatherSignal(
                    status="ACTIVE",
                    impact_level=sev,
                    events=[
                        WeatherEventDetail(
                            event_id=event.event_id,
                            event_type=event.event_type,
                            severity=sev,
                            event_date=event.event_date,
                            description=f"Meteorological Alert: {event.event_type} in {district_id}",
                            classification=DataClassification(event.classification),
                            source_label=event.source_label,
                        )
                    ],
                    classification=DataClassification(event.classification),
                    source_label=event.source_label,
                )

        # If deterministic demo scenario is enabled and in Pune district
        if use_seeded_demo and district_id and district_id.lower().strip() == "pune":
            return WeatherSignal(
                status="ACTIVE",
                impact_level=RiskLevel.HIGH,
                events=[
                    WeatherEventDetail(
                        event_id="demo_pune_waterlogging",
                        event_type="UNSEASONAL_HEAVY_RAINFALL",
                        severity=RiskLevel.HIGH,
                        event_date="2026-08-21",
                        description="Severe unseasonal rain leading to mandi waterlogging and transit delays",
                        classification=DataClassification.SEEDED,
                        source_label="Deterministic Seeded Weather Fixture (Judge Demo)",
                    )
                ],
                classification=DataClassification.SEEDED,
                source_label="Deterministic Seeded Weather Fixture (Judge Demo)",
            )

        # Live Open-Meteo weather lookup for all other locations
        live_signal = WeatherService.fetch_open_meteo_weather(
            latitude=latitude,
            longitude=longitude,
            state_id=state_id,
            district_id=district_id,
        )
        if live_signal is not None:
            return live_signal

        # Offline fallback normal baseline
        return WeatherSignal(
            status="ACTIVE",
            impact_level=RiskLevel.LOW,
            events=[],
            classification=DataClassification.SEEDED,
            source_label="IMD Baseline Agro-Meteorological Advisory (Normal)",
        )
