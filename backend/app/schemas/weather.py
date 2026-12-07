"""
Weather & Meteorological Alert Schemas.
SSOT Reference: 02_DATA_AND_ML_SSOT.md, 05_API_CONTRACT.md
"""
from typing import List, Optional
from app.schemas.common import (
    BaseSchema,
    DataClassification,
    RiskLevel,
)


class WeatherEventDetail(BaseSchema):
    event_id: Optional[str] = None
    event_type: str
    severity: RiskLevel = RiskLevel.LOW
    event_date: Optional[str] = None
    description: Optional[str] = None
    classification: DataClassification = DataClassification.SEEDED
    source_label: str = "Deterministic seeded weather scenario"


class WeatherSignal(BaseSchema):
    status: str = "ACTIVE"  # "ACTIVE" | "UNAVAILABLE"
    impact_level: RiskLevel = RiskLevel.LOW
    events: List[WeatherEventDetail] = []
    classification: DataClassification = DataClassification.SEEDED
    source_label: str = "Weather Impact Service"

    # Optional live meteorological telemetry (e.g., from Open-Meteo API)
    temperature_c: Optional[float] = None
    temp_max_c: Optional[float] = None
    temp_min_c: Optional[float] = None
    weather_code: Optional[int] = None
    condition_label: Optional[str] = None
    humidity_percent: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    precipitation_mm: Optional[float] = None
    precipitation_probability: Optional[float] = None
    location_name: Optional[str] = None
    observed_at: Optional[str] = None
    is_day: Optional[bool] = None
