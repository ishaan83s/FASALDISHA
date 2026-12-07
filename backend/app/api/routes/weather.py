"""
Live Weather Forecast Routes (Open-Meteo Integration).
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import APIEnvelope
from app.schemas.weather import WeatherSignal
from app.services.weather_service import WeatherService

router = APIRouter(prefix="/weather", tags=["Weather"])


@router.get("/live", response_model=APIEnvelope[WeatherSignal])
def get_live_weather(
    latitude: float = Query(..., ge=-90.0, le=90.0, description="Location Latitude"),
    longitude: float = Query(..., ge=-180.0, le=180.0, description="Location Longitude"),
    state_id: Optional[str] = Query(None, alias="stateId"),
    district_id: Optional[str] = Query(None, alias="districtId"),
    location_name: Optional[str] = Query(None, alias="locationName"),
    db: Session = Depends(get_db),
):
    """
    Fetch live meteorological conditions and today's min/max forecast
    from Open-Meteo for the requested coordinates.
    """
    signal = WeatherService.get_live_weather(
        latitude=latitude,
        longitude=longitude,
        state_id=state_id,
        district_id=district_id,
        location_name=location_name,
        db=db,
    )
    return APIEnvelope(success=True, data=signal, error=None)
