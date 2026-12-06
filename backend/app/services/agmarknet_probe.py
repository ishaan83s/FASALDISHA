"""Keyless startup diagnostics for the configured AGMARKNET HTTPS endpoint."""

import logging
import re
import socket
from urllib.parse import urlsplit

import httpx

from app.config.settings import settings


logger = logging.getLogger("fasaldisha.agmarknet")
PROBE_TIMEOUT_SECONDS = 4.0


def probe_agmarknet() -> None:
    """Log DNS, direct TCP by address family, and HTTPS without reading any quotes."""
    try:
        base_url = urlsplit(settings.DATA_GOV_BASE_URL)
        port = base_url.port or 443
        resource_id = settings.DATA_GOV_RESOURCE_ID_AGMARKNET.strip()
        if (
            base_url.scheme != "https"
            or not base_url.hostname
            or base_url.username is not None
            or base_url.query
            or base_url.fragment
            or not re.fullmatch(r"[a-zA-Z0-9-]+", resource_id)
        ):
            logger.warning("AGMARKNET probe: invalid HTTPS endpoint configuration")
            return
        endpoint = f"{base_url.geturl().rstrip('/')}/{resource_id}"
        httpx.URL(endpoint)
    except (ValueError, httpx.InvalidURL):
        logger.warning("AGMARKNET probe: invalid HTTPS endpoint configuration")
        return

    addresses = {}
    try:
        for family, _, _, _, address in socket.getaddrinfo(
            base_url.hostname, port, type=socket.SOCK_STREAM
        ):
            addresses.setdefault(family, address)
        logger.info("AGMARKNET probe: DNS families=%s", ",".join(f.name for f in addresses))
    except OSError as exc:
        logger.warning("AGMARKNET probe: DNS failed error=%s errno=%s", type(exc).__name__, exc.errno)

    for family, address in addresses.items():
        try:
            with socket.socket(family, socket.SOCK_STREAM) as connection:
                connection.settimeout(PROBE_TIMEOUT_SECONDS)
                connection.connect(address)
            logger.info("AGMARKNET probe: direct TCP family=%s outcome=connected", family.name)
        except OSError as exc:
            logger.warning(
                "AGMARKNET probe: direct TCP family=%s error=%s errno=%s",
                family.name, type(exc).__name__, exc.errno,
            )

    try:
        with httpx.Client(timeout=PROBE_TIMEOUT_SECONDS, follow_redirects=False) as client:
            with client.stream("GET", endpoint, params={"format": "json", "limit": 1}) as response:
                logger.info("AGMARKNET probe: keyless HTTPS status=%s", response.status_code)
    except (httpx.HTTPError, OSError, ValueError) as exc:
        logger.warning("AGMARKNET probe: keyless HTTPS failed error=%s", type(exc).__name__)
