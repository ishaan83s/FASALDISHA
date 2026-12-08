"""
Opt-In FastAPI Lifecycle Periodic Market Refresh Coordinator.

Designed cleanly around Render + Neon persistence boundaries:
- Disabled by default (`AGMARKNET_PERIODIC_REFRESH_ENABLED=false`) so dev & tests stay deterministic.
- Supports configurable intervals (6h / 21,600s default), startup catch-up when overdue,
  graceful asyncio cancellation on shutdown, and HTTP 429 `Retry-After` backoff.
- Important hosting boundary: when deployed on a Free web tier that sleeps while idle,
  in-process periodic scheduling pauses while asleep and resumes/catches up on wake;
  true unattended always-on execution requires an external paid cron or worker.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.config.redaction import redact_secrets
from app.config.settings import settings
from app.db.models import MarketRefreshRunModel
from app.db.session import SessionLocal
from app.services.agmarknet_service import RefreshOutcome, run_scheduled_mandi_price_refresh

logger = logging.getLogger("fasaldisha.scheduler")


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize naive (SQLite/Postgres TIMESTAMP) or aware datetimes into UTC aware."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_initial_refresh_delay_seconds(
    db: Session,
    interval_seconds: int,
    startup_catchup_enabled: bool = True,
    now_utc: Optional[datetime] = None,
) -> float:
    """
    Determine initial wait before first scheduled refresh using persisted `MarketRefreshRunModel` history.
    Returns `0.0` when overdue and `startup_catchup_enabled` is True.
    """
    safe_interval = max(1.0, float(interval_seconds))
    latest_success = (
        db.query(MarketRefreshRunModel)
        .filter(
            MarketRefreshRunModel.provider == "AGMARKNET",
            MarketRefreshRunModel.status == "SUCCESS",
        )
        .order_by(MarketRefreshRunModel.finished_at.desc(), MarketRefreshRunModel.started_at.desc())
        .first()
    )
    if latest_success is None:
        return 0.0 if startup_catchup_enabled else safe_interval

    last_ts = ensure_utc(latest_success.finished_at or latest_success.started_at)
    if last_ts is None:
        return 0.0 if startup_catchup_enabled else safe_interval

    ref_now = ensure_utc(now_utc) or datetime.now(timezone.utc)
    elapsed = max(0.0, (ref_now - last_ts).total_seconds())
    if elapsed >= safe_interval:
        return 0.0 if startup_catchup_enabled else safe_interval
    return max(1.0, safe_interval - elapsed)


def next_wait_seconds_after_outcome(
    outcome: RefreshOutcome,
    interval_seconds: int,
    cooldown_fallback_seconds: int,
    max_cooldown_seconds: int,
) -> float:
    """Select next sleep interval honoring provider `Retry-After` on HTTP 429 rate limits."""
    safe_interval = max(1.0, float(interval_seconds))
    if outcome.result_classification == "RATE_LIMITED" and outcome.retry_after_seconds is not None:
        return max(1.0, min(float(outcome.retry_after_seconds), float(max_cooldown_seconds)))
    if outcome.status == "FAILED":
        return min(safe_interval, max(1.0, float(cooldown_fallback_seconds)))
    return safe_interval


async def periodic_agmarknet_refresh_loop(
    stop_event: asyncio.Event,
    interval_seconds: Optional[int] = None,
    startup_catchup_enabled: Optional[bool] = None,
    cooldown_fallback_seconds: Optional[int] = None,
    max_cooldown_seconds: Optional[int] = None,
    refresh_fn: Callable[[], RefreshOutcome] = run_scheduled_mandi_price_refresh,
    session_factory: Callable[[], Session] = SessionLocal,
) -> None:
    """
    Background asyncio loop executing non-overlapping periodic AGMARKNET refreshes
    with startup catch-up, provider 429 backoff, and immediate cancellation on shutdown.
    """
    eff_interval = int(
        settings.AGMARKNET_PERIODIC_REFRESH_INTERVAL_SECONDS
        if interval_seconds is None
        else interval_seconds
    )
    eff_catchup = bool(
        settings.AGMARKNET_PERIODIC_STARTUP_CATCHUP_ENABLED
        if startup_catchup_enabled is None
        else startup_catchup_enabled
    )
    eff_cooldown_fallback = int(
        settings.AGMARKNET_RATE_LIMIT_COOLDOWN_SECONDS
        if cooldown_fallback_seconds is None
        else cooldown_fallback_seconds
    )
    eff_max_cooldown = int(
        settings.AGMARKNET_RATE_LIMIT_MAX_COOLDOWN_SECONDS
        if max_cooldown_seconds is None
        else max_cooldown_seconds
    )

    def _read_initial_delay() -> float:
        db = session_factory()
        try:
            return compute_initial_refresh_delay_seconds(
                db=db,
                interval_seconds=eff_interval,
                startup_catchup_enabled=eff_catchup,
            )
        finally:
            db.close()

    try:
        next_wait = await asyncio.to_thread(_read_initial_delay)
    except asyncio.CancelledError:
        logger.info("Periodic AGMARKNET scheduler cancelled before initial delay check.")
        raise
    except Exception as exc:
        logger.warning(
            "Could not inspect last refresh run; using default interval: %s",
            redact_secrets(str(exc)),
        )
        next_wait = 0.0 if eff_catchup else max(1.0, float(eff_interval))

    logger.info(
        "Periodic AGMARKNET refresh scheduler active (interval=%ds, startup_catchup=%s, first_run_in=%.0fs).",
        eff_interval,
        eff_catchup,
        next_wait,
    )

    try:
        while not stop_event.is_set():
            if next_wait > 0:
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=next_wait)
                    break
                except asyncio.TimeoutError:
                    pass

            if stop_event.is_set():
                break

            try:
                outcome = await asyncio.to_thread(refresh_fn)
                logger.info(
                    "Periodic AGMARKNET refresh tick finished: status=%s classification=%s quotes_stored=%d summary=%s",
                    outcome.status,
                    outcome.result_classification,
                    outcome.quotes_stored,
                    redact_secrets(outcome.summary),
                )
                next_wait = next_wait_seconds_after_outcome(
                    outcome=outcome,
                    interval_seconds=eff_interval,
                    cooldown_fallback_seconds=eff_cooldown_fallback,
                    max_cooldown_seconds=eff_max_cooldown,
                )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning(
                    "Periodic AGMARKNET refresh tick raised unexpected error: %s",
                    redact_secrets(str(exc)),
                )
                next_wait = min(max(1.0, float(eff_interval)), max(1.0, float(eff_cooldown_fallback)))
    except asyncio.CancelledError:
        logger.info("Periodic AGMARKNET refresh scheduler stopped cleanly on shutdown.")
        raise
