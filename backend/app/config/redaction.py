"""
Shared Secret, API-Key, and Database Credential Redaction Utilities.
"""
from __future__ import annotations

import re
from typing import Optional
from urllib.parse import urlsplit

from app.config.settings import settings

_API_KEY_URL_PATTERN = re.compile(r"([?&]api-key=)[^&\s'\"]+", re.IGNORECASE)
_DB_URL_CREDS_PATTERN = re.compile(
    r"((?:postgres(?:ql)?(?:\+\w+)?|mysql(?:\+\w+)?|https?|redis|amqp)://[^:/\s@]+:)([^@\s/]+)(@)",
    re.IGNORECASE,
)
_KV_SECRET_PATTERN = re.compile(
    r"\b(password|pgpassword|api_key|relay_token|secret)\s*=\s*([^\s,'\";]+)",
    re.IGNORECASE,
)


def _extract_db_password(database_url: Optional[str]) -> Optional[str]:
    if not database_url:
        return None
    try:
        parsed = urlsplit(database_url.strip())
        return parsed.password
    except ValueError:
        return None


def redact_secrets(text: str, secret: Optional[str] = None) -> str:
    """
    Remove upstream API keys, bearer tokens, and database passwords/credentials
    from arbitrary strings, URLs, logs, and exception messages.
    """
    cleaned = _API_KEY_URL_PATTERN.sub(r"\1REDACTED", text or "")
    cleaned = _DB_URL_CREDS_PATTERN.sub(r"\1<REDACTED>\3", cleaned)
    cleaned = _KV_SECRET_PATTERN.sub(r"\1=<REDACTED>", cleaned)

    candidates = [
        secret,
        settings.DATA_GOV_API_KEY,
        settings.AGMARKNET_RELAY_TOKEN,
        _extract_db_password(settings.DATABASE_URL),
    ]
    for candidate in candidates:
        if candidate and candidate.strip():
            cleaned = cleaned.replace(candidate.strip(), "<REDACTED>")
    return cleaned


def mask_database_url(database_url: Optional[str]) -> str:
    """Return a display-safe database URL with any password replaced by `<REDACTED>`."""
    raw = (database_url or "").strip()
    if not raw:
        return "<unset>"
    if raw.startswith("sqlite"):
        return raw
    masked = _DB_URL_CREDS_PATTERN.sub(r"\1<REDACTED>\3", raw)
    db_pwd = _extract_db_password(raw)
    if db_pwd:
        masked = masked.replace(db_pwd, "<REDACTED>")
    return masked
