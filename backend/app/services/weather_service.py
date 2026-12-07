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


def _unavailable_weather_signal(source_label: str = "Open-Meteo Live Forecast API (Unavailable)") -> WeatherSignal:
    """Return an explicit, truthful UNAVAILABLE weather signal without fabricated metrics."""
    return WeatherSignal(
        status="UNAVAILABLE",
        impact_level=RiskLevel.UNAVAILABLE,
        events=[],
        classification=DataClassification.UNAVAILABLE,
        source_label=source_label,
    )


def _describe_wmo_weather(
    weather_code: Optional[int],
    precipitation_mm: Optional[float],
    wind_speed_kmh: Optional[float],
    precip_prob: Optional[float],
) -> Tuple[Optional[str], RiskLevel, Optional[str]]:
    """Map WMO weather code and live measurements to condition & transit risk without fabricating missing values."""
    if weather_code is not None:
        code = int(weather_code)
        mapped = _WMO_CODE_MAP.get(code)
        if mapped:
            condition_label, impact_level, event_type = mapped
        else:
            condition_label = f"WMO Code {code}"
            impact_level = RiskLevel.UNAVAILABLE
            event_type = None
    else:
        condition_label = None
        impact_level = RiskLevel.UNAVAILABLE
        event_type = None

    # Escalate based on actually observed precipitation or wind gusts
    if precipitation_mm is not None and precipitation_mm >= 10.0:
        impact_level = RiskLevel.HIGH
        event_type = event_type or "HEAVY_RAIN_AND_WATERLOGGING"
    elif precipitation_mm is not None and precipitation_mm >= 1.0 and impact_level in (RiskLevel.LOW, RiskLevel.UNAVAILABLE):
        impact_level = RiskLevel.MODERATE
        event_type = event_type or "ACTIVE_RAINFALL"
    elif wind_speed_kmh is not None and wind_speed_kmh >= 45.0 and impact_level in (RiskLevel.LOW, RiskLevel.UNAVAILABLE):
        impact_level = RiskLevel.HIGH if wind_speed_kmh >= 60.0 else RiskLevel.MODERATE
        event_type = event_type or "HIGH_WIND_TRANSIT_ADVISORY"
    elif precip_prob is not None and precip_prob >= 70.0 and impact_level in (RiskLevel.LOW, RiskLevel.UNAVAILABLE):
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
        Returns None if Open-Meteo is unreachable or returns an empty/invalid payload.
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

        if not isinstance(payload, dict):
            logger.warning("Open-Meteo returned non-object JSON payload for (%.3f, %.3f).", latitude, longitude)
            return None

        current = payload.get("current")
        if not isinstance(current, dict) or (
            current.get("temperature_2m") is None and current.get("weather_code") is None
        ):
            logger.warning("Open-Meteo returned empty or incomplete 'current' payload for (%.3f, %.3f).", latitude, longitude)
            return None

        daily = payload.get("daily") or {}

        raw_temp = current.get("temperature_2m")
        raw_humidity = current.get("relative_humidity_2m")
        raw_precip = current.get("precipitation")
        raw_wind = current.get("wind_speed_10m")
        raw_code = current.get("weather_code")
        observed_at = current.get("time")
        raw_is_day = current.get("is_day")

        temp_c = float(raw_temp) if raw_temp is not None else None
        humidity = float(raw_humidity) if raw_humidity is not None else None
        precipitation = float(raw_precip) if raw_precip is not None else None
        wind_speed = float(raw_wind) if raw_wind is not None else None
        weather_code = int(raw_code) if raw_code is not None else None
        is_day = bool(int(raw_is_day)) if raw_is_day is not None else None

        daily_max_list = daily.get("temperature_2m_max") or []
        daily_min_list = daily.get("temperature_2m_min") or []
        daily_prob_list = daily.get("precipitation_probability_max") or []
        daily_date_list = daily.get("time") or []

        temp_max_c = float(daily_max_list[0]) if daily_max_list and daily_max_list[0] is not None else None
        temp_min_c = float(daily_min_list[0]) if daily_min_list and daily_min_list[0] is not None else None
        precip_prob = float(daily_prob_list[0]) if daily_prob_list and daily_prob_list[0] is not None else None
        event_date = str(daily_date_list[0]) if daily_date_list and daily_date_list[0] is not None else None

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
        if event_type and (
            impact_level in (RiskLevel.MODERATE, RiskLevel.HIGH, RiskLevel.CRITICAL)
            or (weather_code is not None and weather_code >= 45)
        ):
            area_label = resolved_loc or f"({latitude:.2f}°N, {longitude:.2f}°E)"
            metric_parts = []
            if precipitation is not None:
                metric_parts.append(f"{precipitation:.1f} mm precip")
            if wind_speed is not None:
                metric_parts.append(f"{wind_speed:.0f} km/h wind")
            metrics_suffix = f" ({', '.join(metric_parts)})" if metric_parts else ""
            events.append(
                WeatherEventDetail(
                    event_id=f"open_meteo_{cache_key[0]}_{cache_key[1]}",
                    event_type=event_type,
                    severity=impact_level,
                    event_date=event_date,
                    description=f"{condition_label or event_type.replace('_', ' ')} in {area_label}{metrics_suffix}",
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
            temperature_c=temp_c,
            temp_max_c=temp_max_c,
            temp_min_c=temp_min_c,
            weather_code=weather_code,
            condition_label=condition_label,
            humidity_percent=humidity,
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
        Dedicated live weather lookup for the Weather Card and Regional Hero.
        Never falls back to seeded demo data; returns explicit UNAVAILABLE if Open-Meteo fails.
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

        return _unavailable_weather_signal()

    @staticmethod
    def get_weather_signal(
        latitude: float,
        longitude: float,
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
        db: Optional[Session] = None,
        force_seeded_scenario: Optional[bool] = None,
        demo_mode: bool = False,
    ) -> WeatherSignal:
        """
        Retrieves weather impact and meteorological alerts:
        - Explicit demo_mode=True: uses deterministic seeded demo fixtures when configured.
        - Normal mode (demo_mode=False): uses live Open-Meteo API (REAL / CACHED_REAL) or
          returns explicit UNAVAILABLE without ever substituting seeded or sunny fallbacks.
        """
        use_seeded_demo = (
            force_seeded_scenario
            if force_seeded_scenario is not None
            else settings.SEEDED_RISK_OVERRIDE_SCENARIO_ENABLED
        )

        if demo_mode and use_seeded_demo:
            # Check DB for active seeded weather events in proximity
            if db:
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

            # Deterministic demo scenario for Pune district
            if district_id and district_id.lower().strip() == "pune":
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

            # Deterministic demo baseline for non-Pune demo districts
            return WeatherSignal(
                status="ACTIVE",
                impact_level=RiskLevel.LOW,
                events=[],
                classification=DataClassification.SEEDED,
                source_label="IMD Baseline Agro-Meteorological Advisory (Normal)",
            )

        # Normal mode (or seeded demo disabled): strictly live Open-Meteo or explicit UNAVAILABLE
        live_signal = WeatherService.fetch_open_meteo_weather(
            latitude=latitude,
            longitude=longitude,
            state_id=state_id,
            district_id=district_id,
        )
        if live_signal is not None:
            return live_signal

        return _unavailable_weather_signal()
