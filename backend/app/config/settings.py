"""
Application Settings using Pydantic BaseSettings.
"""
from pathlib import Path
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_PROJECT_DIR = _BACKEND_DIR.parent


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

    # Database URL: defaults to local SQLite for instant zero-dependency local dev/testing.
    # Note: When a PostgreSQL URL is configured, FasalDisha will never fall back silently to SQLite.
    DATABASE_URL: str = "sqlite:///./fasal_disha.db"
    DB_SSL_MODE: str = ""
    DB_SSL_ROOT_CERT: str = ""
    DB_CONNECT_TIMEOUT_SECONDS: int = 10
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 5
    DB_POOL_TIMEOUT_SECONDS: int = 15
    DB_POOL_RECYCLE_SECONDS: int = 300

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
    AGMARKNET_PERIODIC_REFRESH_ENABLED: bool = False
    AGMARKNET_PERIODIC_REFRESH_INTERVAL_SECONDS: int = 21600
    AGMARKNET_PERIODIC_STARTUP_CATCHUP_ENABLED: bool = True
    AGMARKNET_RATE_LIMIT_COOLDOWN_SECONDS: int = 900
    AGMARKNET_RATE_LIMIT_MAX_COOLDOWN_SECONDS: int = 3600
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

    # Open-Meteo Weather Caching & Rate-Limit Protection
    OPEN_METEO_CACHE_TTL_SECONDS: int = 600
    OPEN_METEO_RATE_LIMIT_COOLDOWN_SECONDS: int = 300
    OPEN_METEO_RATE_LIMIT_MAX_COOLDOWN_SECONDS: int = 1800
    OPEN_METEO_STALE_FALLBACK_MAX_AGE_SECONDS: int = 10800

    model_config = SettingsConfigDict(
        # Neon CLI writes the workspace-level .env.local. Backend-specific
        # files can override it; real process environment always takes priority.
        # These files are server-only and must never use a VITE_ secret prefix.
        env_file=(
            _PROJECT_DIR / ".env.local",
            _BACKEND_DIR / ".env",
            _BACKEND_DIR / ".env.local",
        ),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
