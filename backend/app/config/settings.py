"""
Application Settings using Pydantic BaseSettings.
"""
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "FasalDisha-Backend"
    APP_ENV: str = "development"
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    LOG_LEVEL: str = "INFO"

    # CORS origins
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]

    @field_validator("CORS_ORIGINS", "AGMARKNET_REFRESH_STATES", "AGMARKNET_REFRESH_COMMODITIES", mode="before")
    def parse_csv_lists(cls, v):
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    # Database URL: defaults to local SQLite for instant zero-dependency fallback
    DATABASE_URL: str = "sqlite:///./fasal_disha.db"

    # Decision Engine Parameters
    RADIUS_KM_DEFAULT: float = 100.0
    RADIUS_KM_MAX: float = 300.0
    TRANSPORT_RATE_PER_QUINTAL_PER_KM: float = 2.5
    PEAK_ALERT_THRESHOLD: float = 0.05
    SEEDED_RISK_OVERRIDE_SCENARIO_ENABLED: bool = True

    # AGMARKNET / data.gov.in Live Spot Price Configuration
    DATA_GOV_API_KEY: str = ""
    DATA_GOV_BASE_URL: str = "https://api.data.gov.in/resource"
    DATA_GOV_RESOURCE_ID_AGMARKNET: str = "9ef84268-d588-465a-a308-a864a43d0070"
    AGMARKNET_TIMEOUT_SECONDS: float = 15.0
    AGMARKNET_MAX_RETRIES: int = 2
    AGMARKNET_PAGE_LIMIT: int = 500
    AGMARKNET_REFRESH_ON_STARTUP: bool = False
    AGMARKNET_REFRESH_STATES: Union[List[str], str] = [
        "maharashtra",
        "gujarat",
        "rajasthan",
    ]
    AGMARKNET_REFRESH_COMMODITIES: Union[List[str], str] = [
        "onion",
        "tomato",
        "potato",
        "wheat",
        "soybean",
        "mustard",
        "cotton",
    ]
    AGMARKNET_REFRESH_DISTRICT: str = ""
    AGMARKNET_PROBE_ON_STARTUP: bool = False
    AGMARKNET_RELAY_URL: str = ""
    AGMARKNET_RELAY_TOKEN: str = ""
    LIVE_PRICE_CURRENT_MAX_AGE_DAYS: int = 1
    LIVE_PRICE_COMPARABLE_DATE_WINDOW_DAYS: int = 0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
