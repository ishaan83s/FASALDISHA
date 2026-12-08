"""
Shared HTTP Rate-Limit (`Retry-After`) Parsing Utility.
"""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Optional


def parse_retry_after_seconds(
    header_value: Optional[str],
    default_seconds: float,
    max_seconds: float,
    now_utc: Optional[datetime] = None,
) -> float:
    """
    Parse numeric or HTTP-date `Retry-After` header into bounded non-negative seconds.
    Falls back to `default_seconds` when header is absent or malformed.
    """
    raw = str(header_value or "").strip()
    if not raw:
        return min(max(0.0, float(default_seconds)), float(max_seconds))

    try:
        numeric = float(raw)
        return min(max(0.0, numeric), float(max_seconds))
    except ValueError:
        pass

    try:
        target_dt = parsedate_to_datetime(raw)
        if target_dt.tzinfo is None:
            target_dt = target_dt.replace(tzinfo=timezone.utc)
        ref_now = now_utc or datetime.now(timezone.utc)
        if ref_now.tzinfo is None:
            ref_now = ref_now.replace(tzinfo=timezone.utc)
        delta = (target_dt.astimezone(timezone.utc) - ref_now.astimezone(timezone.utc)).total_seconds()
        return min(max(0.0, delta), float(max_seconds))
    except (TypeError, ValueError, OverflowError):
        return min(max(0.0, float(default_seconds)), float(max_seconds))
