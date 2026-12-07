"""
FasalDisha Backend FastAPI Application Entry Point.
SSOT Reference: 01_SYSTEM_ARCHITECTURE.md, 05_API_CONTRACT.md
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config.redaction import redact_secrets
from app.config.settings import settings
from app.db.session import init_db
from app.db.seed.seed_data import seed_database
from app.services.agmarknet_probe import probe_agmarknet
from app.services.agmarknet_service import (
    AgmarknetRefreshService,
    install_httpx_log_redaction_filter,
)
from app.services.refresh_scheduler import periodic_agmarknet_refresh_loop
from app.api.routes import (
    health_router,
    geography_router,
    crops_router,
    analysis_router,
    weather_router,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
install_httpx_log_redaction_filter()
logger = logging.getLogger("fasaldisha.api")
logger.setLevel(logging.INFO)


async def _execute_startup_agmarknet_refresh() -> None:
    """Run configured multi-state AGMARKNET refresh in a worker thread without blocking app startup."""
    try:
        outcome = await asyncio.to_thread(
            AgmarknetRefreshService.refresh_spot_prices,
            None,
            settings.AGMARKNET_REFRESH_STATES,
            settings.AGMARKNET_REFRESH_COMMODITIES,
            settings.AGMARKNET_REFRESH_DISTRICT or None,
            None,
        )
        safe_summary = redact_secrets(outcome.summary)
        if outcome.status == "SUCCESS":
            logger.info(
                "Startup AGMARKNET refresh completed: status=%s classification=%s "
                "quotes_stored=%d quotes_skipped=%d summary=%s",
                outcome.status,
                outcome.result_classification,
                outcome.quotes_stored,
                outcome.quotes_skipped,
                safe_summary,
            )
        else:
            logger.warning(
                "Startup AGMARKNET refresh finished without importing new quotes: "
                "status=%s classification=%s summary=%s",
                outcome.status,
                outcome.result_classification,
                safe_summary,
            )
    except asyncio.CancelledError:
        logger.info("Startup AGMARKNET background refresh cancelled during shutdown.")
        raise
    except Exception as exc:
        logger.warning(
            "Startup AGMARKNET background refresh failed: %s",
            redact_secrets(str(exc)),
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event: initialize database schema, seed data, and pre-warm ML resources on startup."""
    logger.info("Initializing FasalDisha database and seeding data...")
    init_db()
    seed_database()

    # Pre-warm ML model loading and log status
    try:
        from ml.forecast_engine import _load_ml_model
        model, encoders, features = _load_ml_model()
        if model is not None:
            logger.info("FasalDisha ML Subsystem: LIVE XGBoost inference active.")
        else:
            logger.warning("FasalDisha ML Subsystem: Running in contract-compliant PRECOMPUTED fallback mode.")
    except Exception as e:
        logger.warning("FasalDisha ML Subsystem startup check notice (%s: %s).", type(e).__name__, e)

    startup_refresh_task: asyncio.Task | None = None
    periodic_refresh_task: asyncio.Task | None = None
    periodic_stop_event: asyncio.Event | None = None

    if settings.AGMARKNET_PERIODIC_REFRESH_ENABLED:
        logger.info(
            "AGMARKNET_PERIODIC_REFRESH_ENABLED is active: scheduling background refresh every %ds (startup_catchup=%s).",
            settings.AGMARKNET_PERIODIC_REFRESH_INTERVAL_SECONDS,
            settings.AGMARKNET_PERIODIC_STARTUP_CATCHUP_ENABLED,
        )
        periodic_stop_event = asyncio.Event()
        periodic_refresh_task = asyncio.create_task(
            periodic_agmarknet_refresh_loop(stop_event=periodic_stop_event)
        )
    elif settings.AGMARKNET_REFRESH_ON_STARTUP:
        logger.info(
            "AGMARKNET_REFRESH_ON_STARTUP enabled: scheduling background multi-state refresh."
        )
        startup_refresh_task = asyncio.create_task(_execute_startup_agmarknet_refresh())

    app.state.startup_refresh_task = startup_refresh_task
    app.state.periodic_refresh_task = periodic_refresh_task
    app.state.periodic_refresh_stop_event = periodic_stop_event

    startup_probe_task = None
    if settings.AGMARKNET_PROBE_ON_STARTUP:
        startup_probe_task = asyncio.create_task(asyncio.to_thread(probe_agmarknet))

    try:
        yield
    finally:
        if periodic_stop_event is not None:
            periodic_stop_event.set()
        pending = [
            task
            for task in (startup_refresh_task, periodic_refresh_task, startup_probe_task)
            if task is not None and not task.done()
        ]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)


app = FastAPI(
    title="FasalDisha API",
    description="AI-Driven Crop Price Forecasting & Market Routing App (PS9)",
    version="2.1.0",
    lifespan=lifespan,
)

# CORS Configuration
origins = settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Exception Handlers conforming to SSOT 05 API Envelope
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle 422 validation errors with global envelope."""
    error_msg = "; ".join(f"{'.'.join(str(loc) for loc in err['loc'])}: {err['msg']}" for err in exc.errors())
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "data": None,
            "error": {
                "code": "INVALID_INPUT",
                "message": error_msg,
            },
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP errors with global envelope."""
    code_map = {
        404: "NOT_FOUND",
        422: "INVALID_INPUT",
        400: "BAD_REQUEST",
        500: "INTERNAL_ERROR",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "data": None,
            "error": {
                "code": code_map.get(exc.status_code, "ERROR"),
                "message": str(exc.detail),
            },
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Handle unexpected internal errors without leaking stack traces."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "data": None,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred during analysis orchestration.",
            },
        },
    )


# Include API Routers
app.include_router(health_router)
app.include_router(geography_router)
app.include_router(crops_router)
app.include_router(analysis_router)
app.include_router(weather_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=True,
    )
