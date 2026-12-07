"""
AGMARKNET / data.gov.in Spot Price Ingestion Client & Refresh Service.

Source-Specific Unit Convention (Resource 9ef84268-d588-465a-a308-a864a43d0070):
- Upstream AGMARKNET records in data.gov.in daily mandi spot price responses omit a
  per-row `unit` field in standard payloads.
- Per AGMARKNET/DMI wholesale reporting conventions for our verified pilot commodities
  (`onion`, `tomato`), modal/min/max prices are denominated in Indian Rupees per quintal
  (`INR/quintal`).
- Quotes carrying an explicit non-quintal unit or failing quintal-scale sanity bounds
  when unit is omitted (`modal_price < 100.0`, e.g., bunch/kg anomalies like Onion Green)
  are excluded with reason `unit_not_established` rather than guessed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import math
import re
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import httpx
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.models import MandiModel, MandiPriceModel, MarketRefreshRunModel
from app.db.session import SessionLocal

logger = logging.getLogger("fasaldisha.agmarknet")

AGMARKNET_SOURCE_LABEL = "AGMARKNET / data.gov.in"
ESTABLISHED_UNIT_QUINTAL = "INR/quintal"
SUPPORTED_PILOT_COMMODITIES: Tuple[str, ...] = ("onion", "tomato")

_EXPLICIT_QUINTAL_UNITS = {
    "inr/quintal",
    "rs/quintal",
    "rs./quintal",
    "quintal",
    "inr per quintal",
    "rs per quintal",
}

_API_KEY_URL_PATTERN = re.compile(r"([?&]api-key=)[^&\s'\"]+", re.IGNORECASE)


def redact_secrets(text: str, secret: Optional[str] = None) -> str:
    """Strip data.gov.in api-key values from URLs, logs, and exception strings."""
    cleaned = _API_KEY_URL_PATTERN.sub(r"\1REDACTED", text or "")
    for candidate in (secret, settings.DATA_GOV_API_KEY, settings.AGMARKNET_RELAY_TOKEN):
        if candidate and candidate.strip():
            cleaned = cleaned.replace(candidate.strip(), "<REDACTED>")
    return cleaned


def _sanitize_log_arg(value: Any) -> Any:
    """Redact secret-bearing strings or URL objects inside logging record arguments."""
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    rendered = str(value)
    redacted = redact_secrets(rendered)
    return redacted if redacted != rendered else value


class HttpxSecretRedactionFilter(logging.Filter):
    """Redact data.gov.in api-key values and secrets at the HTTPX logger source."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        elif record.msg is not None:
            record.msg = _sanitize_log_arg(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(_sanitize_log_arg(arg) for arg in record.args)
        elif isinstance(record.args, dict):
            record.args = {key: _sanitize_log_arg(val) for key, val in record.args.items()}
        if isinstance(record.exc_text, str):
            record.exc_text = redact_secrets(record.exc_text)
        return True


def install_httpx_log_redaction_filter(
    target_logger: Optional[logging.Logger] = None,
) -> HttpxSecretRedactionFilter:
    """Attach HttpxSecretRedactionFilter once to the HTTPX logger before propagation."""
    httpx_logger = target_logger or logging.getLogger("httpx")
    for existing in httpx_logger.filters:
        if isinstance(existing, HttpxSecretRedactionFilter):
            return existing
    log_filter = HttpxSecretRedactionFilter()
    httpx_logger.addFilter(log_filter)
    return log_filter


install_httpx_log_redaction_filter()


def normalize_whitespace(value: Optional[str]) -> str:
    """Trim and collapse consecutive whitespace."""
    return re.sub(r"\s+", " ", str(value or "").strip())


def normalize_market_key(value: Optional[str]) -> str:
    """Normalize provider market names while preserving parenthetical sub-yard qualifiers."""
    collapsed = normalize_whitespace(value).lower()
    collapsed = re.sub(r"\s*\(\s*", "(", collapsed)
    collapsed = re.sub(r"\s*\)\s*", ")", collapsed)
    return collapsed.strip()


def normalize_commodity_id(raw_commodity: Optional[str]) -> Optional[str]:
    """
    Exact commodity matching after normalization.
    Strictly returns canonical IDs only for supported exact names (`onion`, `tomato`),
    so related commodities like `Onion Green` are excluded cleanly.
    """
    cleaned = normalize_whitespace(raw_commodity).lower()
    if cleaned == "onion":
        return "onion"
    if cleaned == "tomato":
        return "tomato"
    return None


def parse_agmarknet_date(raw_date: Optional[str]) -> Optional[str]:
    """Parse upstream `DD/MM/YYYY` or ISO `YYYY-MM-DD` date into canonical `YYYY-MM-DD`."""
    val = normalize_whitespace(raw_date)
    if not val:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(val, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


@dataclass(frozen=True)
class VerifiedMarketMapping:
    mandi_id: str
    provider_market_id: str
    canonical_provider_name: str
    state_name: str
    district_name: str


# Verified Pune APMC identities from AGMARKNET / data.gov.in feasibility evidence.
# Sub-markets are kept strictly distinct; ambiguous aliases are rejected.
VERIFIED_MARKET_MAPPINGS: Dict[Tuple[str, str, str], VerifiedMarketMapping] = {
    ("maharashtra", "pune", "apmc pune"): VerifiedMarketMapping(
        mandi_id="mandi_pune_gultekdi",
        provider_market_id="164",
        canonical_provider_name="APMC Pune",
        state_name="maharashtra",
        district_name="pune",
    ),
    ("maharashtra", "pune", "apmc pune(gultekdi)"): VerifiedMarketMapping(
        mandi_id="mandi_pune_gultekdi",
        provider_market_id="164",
        canonical_provider_name="APMC Pune",
        state_name="maharashtra",
        district_name="pune",
    ),
    ("maharashtra", "pune", "pune(pimpri)"): VerifiedMarketMapping(
        mandi_id="mandi_pune_pimpri",
        provider_market_id="2148",
        canonical_provider_name="Pune(Pimpri)",
        state_name="maharashtra",
        district_name="pune",
    ),
    ("maharashtra", "pune", "apmc pune(pimpri)"): VerifiedMarketMapping(
        mandi_id="mandi_pune_pimpri",
        provider_market_id="2148",
        canonical_provider_name="Pune(Pimpri)",
        state_name="maharashtra",
        district_name="pune",
    ),
    ("maharashtra", "pune", "pune(moshi)"): VerifiedMarketMapping(
        mandi_id="mandi_pune_moshi",
        provider_market_id="3450",
        canonical_provider_name="Pune(Moshi)",
        state_name="maharashtra",
        district_name="pune",
    ),
    ("maharashtra", "pune", "apmc pune(moshi)"): VerifiedMarketMapping(
        mandi_id="mandi_pune_moshi",
        provider_market_id="3450",
        canonical_provider_name="Pune(Moshi)",
        state_name="maharashtra",
        district_name="pune",
    ),
}

AMBIGUOUS_MARKET_NAMES = {
    "pune",
    "apmc",
    "pune apmc",
    "pune market",
    "pune mandi",
    "pune sub-market",
    "pimpri moshi",
    "pune(pimpri/moshi)",
}


@dataclass(frozen=True)
class MarketResolutionResult:
    mapping: Optional[VerifiedMarketMapping]
    status: str  # MAPPED | AMBIGUOUS | UNMAPPED
    reason: Optional[str] = None


def resolve_provider_market(
    state_name: Optional[str],
    district_name: Optional[str],
    market_name: Optional[str],
) -> MarketResolutionResult:
    """
    Resolve an upstream `(state, district, market)` strictly without guessing.
    Rejects bare/ambiguous names such as `'Pune'` or combined tokens.
    """
    state_norm = normalize_whitespace(state_name).lower()
    district_norm = normalize_whitespace(district_name).lower()
    market_norm = normalize_market_key(market_name)

    if not state_norm or not district_norm or not market_norm:
        return MarketResolutionResult(
            mapping=None,
            status="AMBIGUOUS",
            reason="Missing state, district, or provider market name",
        )

    if market_norm in AMBIGUOUS_MARKET_NAMES:
        return MarketResolutionResult(
            mapping=None,
            status="AMBIGUOUS",
            reason=f"Ambiguous provider market identity '{normalize_whitespace(market_name)}'",
        )

    matched_subyard_tokens = sum(
        1 for tok in ("gultekdi", "pimpri", "moshi") if tok in market_norm
    )
    if matched_subyard_tokens > 1:
        return MarketResolutionResult(
            mapping=None,
            status="AMBIGUOUS",
            reason=f"Multiple Pune sub-yards referenced in '{normalize_whitespace(market_name)}'",
        )

    lookup_key = (state_norm, district_norm, market_norm)
    mapping = VERIFIED_MARKET_MAPPINGS.get(lookup_key)
    if mapping:
        return MarketResolutionResult(mapping=mapping, status="MAPPED")

    return MarketResolutionResult(
        mapping=None,
        status="UNMAPPED",
        reason=f"No verified mandi mapping for ({state_norm}, {district_norm}, {market_norm})",
    )


def establish_quintal_unit(
    record: Dict[str, Any],
    commodity_id: str,
    min_price: float,
    modal_price: float,
    max_price: float,
) -> Tuple[Optional[str], Optional[str]]:
    """
    Validate and establish `INR/quintal` unit according to documented AGMARKNET convention.
    Excludes explicit non-quintal quotes and omitted-unit scale outliers (`modal_price < 100`).
    """
    explicit_unit = normalize_whitespace(record.get("unit") or record.get("price_unit")).lower()
    if explicit_unit:
        if explicit_unit in _EXPLICIT_QUINTAL_UNITS:
            return ESTABLISHED_UNIT_QUINTAL, None
        return None, f"unsupported_unit:{explicit_unit}"

    if commodity_id not in SUPPORTED_PILOT_COMMODITIES:
        return None, f"unit_not_established_for_commodity:{commodity_id}"

    # AGMARKNET 9ef84268 omits unit on wholesale quintal quotes, whereas retail/bundle rows
    # (e.g. Rs 15-20) indicate non-quintal pricing that cannot safely be labeled INR/quintal.
    if modal_price < 100.0 or min_price <= 0.0 or max_price < modal_price or modal_price < min_price:
        return None, "unit_not_established_or_price_anomaly"

    return ESTABLISHED_UNIT_QUINTAL, None


def _parse_positive_float(val: Any) -> Optional[float]:
    try:
        parsed = float(val)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed) or parsed <= 0.0:
        return None
    return round(parsed, 2)


class AgmarknetConfigError(RuntimeError):
    """Raised when DATA_GOV_API_KEY or client config is missing/invalid."""


class AgmarknetFetchError(RuntimeError):
    """Raised when an upstream AGMARKNET HTTP call fails after bounded retries."""


@dataclass
class FetchBatchResult:
    commodity_filter: str
    pages_fetched: int
    records: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class RefreshOutcome:
    run_id: str
    status: str  # SUCCESS | FAILED | SKIPPED
    target_commodities: List[str]
    result_classification: str = "FAILED"  # IMPORTED_QUOTES | ZERO_USABLE_QUOTES | SKIPPED_MISSING_CONFIG | FAILED
    summary: str = ""
    pages_fetched: int = 0
    records_fetched: int = 0
    quotes_stored: int = 0
    quotes_skipped: int = 0
    skip_reasons: Dict[str, int] = field(default_factory=dict)
    unmapped_markets: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    started_at: str = ""
    finished_at: str = ""


class AgmarknetClient:
    """HTTP client for data.gov.in AGMARKNET spot price resource."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        resource_id: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        page_limit: Optional[int] = None,
        http_client: Optional[httpx.Client] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.api_key = (settings.DATA_GOV_API_KEY if api_key is None else api_key).strip()
        self.base_url = (base_url or settings.DATA_GOV_BASE_URL).rstrip("/")
        self.resource_id = (resource_id or settings.DATA_GOV_RESOURCE_ID_AGMARKNET).strip()
        self.relay_url = settings.AGMARKNET_RELAY_URL.strip()
        self.relay_token = settings.AGMARKNET_RELAY_TOKEN.strip()
        self.timeout_seconds = float(timeout_seconds or settings.AGMARKNET_TIMEOUT_SECONDS)
        self.max_retries = int(max_retries if max_retries is not None else settings.AGMARKNET_MAX_RETRIES)
        self.page_limit = int(page_limit or settings.AGMARKNET_PAGE_LIMIT)
        self._injected_client = http_client
        self._sleep = sleep_fn

    def _request_page(
        self,
        client: httpx.Client,
        state: str,
        district: str,
        commodity: str,
        offset: int,
    ) -> Dict[str, Any]:
        endpoint = self.relay_url or f"{self.base_url}/{self.resource_id}"
        params = {
            "format": "json",
            "limit": self.page_limit,
            "offset": offset,
            "filters[state]": state,
            "filters[district]": district,
            "filters[commodity]": commodity,
        }
        headers = None
        if self.relay_url:
            headers = {"Authorization": f"Bearer {self.relay_token}"}
        else:
            params["api-key"] = self.api_key

        last_error: Optional[Exception] = None
        attempts = max(1, self.max_retries + 1)
        for attempt in range(attempts):
            try:
                if headers is None:
                    response = client.get(endpoint, params=params, timeout=self.timeout_seconds)
                else:
                    response = client.get(
                        endpoint, params=params, headers=headers, timeout=self.timeout_seconds,
                        follow_redirects=False,
                    )
                if response.status_code in (400, 401, 403, 404):
                    if self.relay_url:
                        raise AgmarknetFetchError(
                            f"AGMARKNET relay request rejected (HTTP {response.status_code})"
                        )
                    detail = redact_secrets(response.text[:300], self.api_key)
                    raise AgmarknetFetchError(
                        f"AGMARKNET request rejected (HTTP {response.status_code}): {detail}"
                    )
                if response.status_code >= 500 or response.status_code == 429:
                    raise httpx.HTTPStatusError(
                        f"Transient upstream status {response.status_code}",
                        request=response.request,
                        response=response,
                    )
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
                    raise AgmarknetFetchError("Malformed AGMARKNET response payload (missing records list)")
                return payload
            except AgmarknetFetchError:
                raise
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError, ValueError) as exc:
                last_error = exc
                if attempt + 1 < attempts:
                    self._sleep(min(2.0 ** attempt, 4.0))
                    continue
                sanitized = redact_secrets(str(exc), self.api_key)
                raise AgmarknetFetchError(
                    f"AGMARKNET request failed after {attempts} attempt(s): {sanitized}"
                ) from exc

        raise AgmarknetFetchError(redact_secrets(str(last_error), self.api_key))

    def fetch_spot_records(
        self,
        commodity_name: str,
        state: str = "Maharashtra",
        district: str = "Pune",
        max_pages: int = 20,
    ) -> FetchBatchResult:
        """Fetch all paginated spot records for one commodity/district."""
        if self.relay_url:
            try:
                relay = httpx.URL(self.relay_url)
            except httpx.InvalidURL:
                raise AgmarknetConfigError("AGMARKNET_RELAY_URL must be a valid HTTPS endpoint.") from None
            if relay.scheme != "https" or not relay.host or relay.userinfo or relay.query or relay.fragment:
                raise AgmarknetConfigError("AGMARKNET_RELAY_URL must be a valid HTTPS endpoint.")
            if not self.relay_token:
                raise AgmarknetConfigError("AGMARKNET_RELAY_TOKEN is required when the relay is enabled.")
        elif self.relay_token:
            raise AgmarknetConfigError("AGMARKNET_RELAY_URL is required when a relay token is configured.")
        elif not self.api_key:
            raise AgmarknetConfigError(
                "DATA_GOV_API_KEY is not configured in backend environment."
            )

        all_records: List[Dict[str, Any]] = []
        pages_fetched = 0
        offset = 0

        def _paginate(client: httpx.Client) -> None:
            nonlocal pages_fetched, offset
            while pages_fetched < max_pages:
                payload = self._request_page(
                    client=client,
                    state=state,
                    district=district,
                    commodity=commodity_name,
                    offset=offset,
                )
                pages_fetched += 1
                batch = payload.get("records") or []
                all_records.extend(batch)

                total_raw = payload.get("total")
                try:
                    total_count = int(total_raw) if total_raw is not None else None
                except (TypeError, ValueError):
                    total_count = None

                if len(batch) < self.page_limit:
                    break
                offset += len(batch)
                if total_count is not None and offset >= total_count:
                    break

        if self._injected_client is not None:
            _paginate(self._injected_client)
        else:
            with httpx.Client() as client:
                _paginate(client)

        return FetchBatchResult(
            commodity_filter=commodity_name,
            pages_fetched=pages_fetched,
            records=all_records,
        )


@dataclass
class ValidatedQuote:
    mandi_id: str
    commodity_id: str
    price_date: str
    min_price: float
    modal_price: float
    max_price: float
    provider_market_name: str
    provider_market_id: str
    variety: str
    grade: str
    unit: str
    source: str
    fetched_at: datetime


class AgmarknetRefreshService:
    """Coordinates fetching, validating, normalizing, and idempotently persisting spot quotes."""

    @staticmethod
    def validate_and_normalize_records(
        raw_records: Iterable[Dict[str, Any]],
        target_commodity_ids: Sequence[str],
        fetched_at: datetime,
    ) -> Tuple[List[ValidatedQuote], Dict[str, int], List[str]]:
        """
        Validate raw AGMARKNET records strictly.
        Preserves distinct `(variety, grade)` combinations without collapsing them.
        """
        allowed_ids = {c.lower().strip() for c in target_commodity_ids}
        deduped: Dict[Tuple[str, str, str, str, str, str, str], ValidatedQuote] = {}
        skip_reasons: Dict[str, int] = {}
        unmapped_markets: set[str] = set()

        def _skip(reason: str) -> None:
            skip_reasons[reason] = skip_reasons.get(reason, 0) + 1

        for record in raw_records:
            if not isinstance(record, dict):
                _skip("malformed_record")
                continue

            commodity_id = normalize_commodity_id(record.get("commodity"))
            if not commodity_id or commodity_id not in allowed_ids:
                _skip("non_target_commodity")
                continue

            market_res = resolve_provider_market(
                state_name=record.get("state"),
                district_name=record.get("district"),
                market_name=record.get("market"),
            )
            if market_res.status != "MAPPED" or not market_res.mapping:
                raw_mkt = normalize_whitespace(record.get("market")) or "<empty>"
                unmapped_markets.add(f"{market_res.status}:{raw_mkt}")
                _skip(
                    "ambiguous_market_mapping"
                    if market_res.status == "AMBIGUOUS"
                    else "unmapped_market"
                )
                continue

            iso_date = parse_agmarknet_date(record.get("arrival_date"))
            if not iso_date:
                _skip("invalid_arrival_date")
                continue

            min_p = _parse_positive_float(record.get("min_price"))
            modal_p = _parse_positive_float(record.get("modal_price"))
            max_p = _parse_positive_float(record.get("max_price"))
            if min_p is None or modal_p is None or max_p is None or not (min_p <= modal_p <= max_p):
                _skip("invalid_price_values")
                continue

            unit, unit_err = establish_quintal_unit(
                record=record,
                commodity_id=commodity_id,
                min_price=min_p,
                modal_price=modal_p,
                max_price=max_p,
            )
            if not unit:
                _skip(unit_err or "unit_not_established")
                continue

            variety = normalize_whitespace(record.get("variety"))
            grade = normalize_whitespace(record.get("grade"))

            quote = ValidatedQuote(
                mandi_id=market_res.mapping.mandi_id,
                commodity_id=commodity_id,
                price_date=iso_date,
                min_price=min_p,
                modal_price=modal_p,
                max_price=max_p,
                provider_market_name=market_res.mapping.canonical_provider_name,
                provider_market_id=market_res.mapping.provider_market_id,
                variety=variety,
                grade=grade,
                unit=unit,
                source=AGMARKNET_SOURCE_LABEL,
                fetched_at=fetched_at,
            )

            dedupe_key = (
                quote.mandi_id,
                quote.commodity_id,
                quote.price_date,
                quote.variety.lower(),
                quote.grade.lower(),
                quote.unit,
                quote.source,
            )
            deduped[dedupe_key] = quote

        return list(deduped.values()), skip_reasons, sorted(unmapped_markets)

    @staticmethod
    def _record_run(
        db: Session,
        status: str,
        target_commodities: List[str],
        started_at: datetime,
        finished_at: datetime,
        pages_fetched: int = 0,
        records_fetched: int = 0,
        quotes_stored: int = 0,
        quotes_skipped: int = 0,
        unmapped_markets: Optional[List[str]] = None,
        error_message: Optional[str] = None,
    ) -> MarketRefreshRunModel:
        run = MarketRefreshRunModel(
            provider="AGMARKNET",
            resource_id=settings.DATA_GOV_RESOURCE_ID_AGMARKNET,
            status=status,
            target_state="Maharashtra",
            target_district="Pune",
            target_commodities=list(target_commodities),
            pages_fetched=pages_fetched,
            records_fetched=records_fetched,
            quotes_stored=quotes_stored,
            quotes_skipped=quotes_skipped,
            unmapped_markets=list(unmapped_markets or []),
            error_message=redact_secrets(error_message or "")[:500] or None,
            started_at=started_at,
            finished_at=finished_at,
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    @classmethod
    def refresh_pune_spot_prices(
        cls,
        db: Optional[Session] = None,
        commodities: Sequence[str] = SUPPORTED_PILOT_COMMODITIES,
        client: Optional[AgmarknetClient] = None,
    ) -> RefreshOutcome:
        """
        Execute an atomic, idempotent Pune spot price refresh for Onion and Tomato.
        Failed or incomplete fetches preserve every prior stored quote untouched.
        """
        own_session = db is None
        session = db or SessionLocal()
        started_at = datetime.now(timezone.utc)
        target_ids = [c.lower().strip() for c in commodities if c.lower().strip() in {"onion", "tomato"}]
        if not target_ids:
            target_ids = list(SUPPORTED_PILOT_COMMODITIES)

        agmarknet_client = client or AgmarknetClient()

        try:
            batches: List[FetchBatchResult] = []
            for comm_id in target_ids:
                filter_name = "Onion" if comm_id == "onion" else "Tomato"
                batches.append(
                    agmarknet_client.fetch_spot_records(
                        commodity_name=filter_name,
                        state="Maharashtra",
                        district="Pune",
                    )
                )

            fetched_at = datetime.now(timezone.utc)
            all_raw_records: List[Dict[str, Any]] = []
            total_pages = 0
            for batch in batches:
                total_pages += batch.pages_fetched
                all_raw_records.extend(batch.records)

            quotes, skip_reasons, unmapped = cls.validate_and_normalize_records(
                raw_records=all_raw_records,
                target_commodity_ids=target_ids,
                fetched_at=fetched_at,
            )

            known_mandi_ids = {
                row[0] for row in session.query(MandiModel.mandi_id).all()
            }

            stored_count = 0
            for q in quotes:
                if q.mandi_id not in known_mandi_ids:
                    skip_reasons["missing_catalog_mandi"] = skip_reasons.get("missing_catalog_mandi", 0) + 1
                    continue

                existing_candidates = (
                    session.query(MandiPriceModel)
                    .filter(
                        MandiPriceModel.mandi_id == q.mandi_id,
                        MandiPriceModel.commodity_id == q.commodity_id,
                        MandiPriceModel.price_date == q.price_date,
                        MandiPriceModel.unit == q.unit,
                        MandiPriceModel.source == q.source,
                    )
                    .all()
                )
                existing = next(
                    (
                        row
                        for row in existing_candidates
                        if normalize_whitespace(row.variety).lower() == q.variety.lower()
                        and normalize_whitespace(row.grade).lower() == q.grade.lower()
                    ),
                    None,
                )

                if existing:
                    existing.min_price = q.min_price
                    existing.modal_price = q.modal_price
                    existing.max_price = q.max_price
                    existing.provider_market_name = q.provider_market_name
                    existing.provider_market_id = q.provider_market_id
                    existing.variety = q.variety
                    existing.grade = q.grade
                    existing.source_classification = "REAL"
                    existing.fetched_at = q.fetched_at
                else:
                    session.add(
                        MandiPriceModel(
                            mandi_id=q.mandi_id,
                            commodity_id=q.commodity_id,
                            price_date=q.price_date,
                            min_price=q.min_price,
                            modal_price=q.modal_price,
                            max_price=q.max_price,
                            source_classification="REAL",
                            provider_market_name=q.provider_market_name,
                            provider_market_id=q.provider_market_id,
                            variety=q.variety,
                            grade=q.grade,
                            unit=q.unit,
                            source=q.source,
                            fetched_at=q.fetched_at,
                        )
                    )
                stored_count += 1

            finished_at = datetime.now(timezone.utc)
            skipped_total = sum(skip_reasons.values())
            run = MarketRefreshRunModel(
                provider="AGMARKNET",
                resource_id=agmarknet_client.resource_id,
                status="SUCCESS",
                target_state="Maharashtra",
                target_district="Pune",
                target_commodities=target_ids,
                pages_fetched=total_pages,
                records_fetched=len(all_raw_records),
                quotes_stored=stored_count,
                quotes_skipped=skipped_total,
                unmapped_markets=unmapped,
                error_message=None,
                started_at=started_at,
                finished_at=finished_at,
            )
            session.add(run)
            session.commit()
            session.refresh(run)

            result_classification = (
                "IMPORTED_QUOTES" if stored_count > 0 else "ZERO_USABLE_QUOTES"
            )
            summary = (
                f"Imported or updated {stored_count} usable quote(s) "
                f"(fetched={len(all_raw_records)}, skipped={skipped_total})."
                if stored_count > 0
                else (
                    f"Feed succeeded with 0 usable quotes "
                    f"(fetched={len(all_raw_records)}, skipped={skipped_total}); "
                    "prior cached quotes preserved."
                )
            )
            return RefreshOutcome(
                run_id=run.run_id,
                status=run.status,
                target_commodities=target_ids,
                result_classification=result_classification,
                summary=summary,
                pages_fetched=total_pages,
                records_fetched=len(all_raw_records),
                quotes_stored=stored_count,
                quotes_skipped=skipped_total,
                skip_reasons=skip_reasons,
                unmapped_markets=unmapped,
                started_at=started_at.isoformat(),
                finished_at=finished_at.isoformat(),
            )

        except AgmarknetConfigError as exc:
            session.rollback()
            finished_at = datetime.now(timezone.utc)
            sanitized = redact_secrets(str(exc), agmarknet_client.api_key)
            run = cls._record_run(
                db=session,
                status="SKIPPED",
                target_commodities=target_ids,
                started_at=started_at,
                finished_at=finished_at,
                error_message=sanitized,
            )
            return RefreshOutcome(
                run_id=run.run_id,
                status="SKIPPED",
                target_commodities=target_ids,
                result_classification="SKIPPED_MISSING_CONFIG",
                summary=f"Refresh skipped: {run.error_message}",
                error_message=run.error_message,
                started_at=started_at.isoformat(),
                finished_at=finished_at.isoformat(),
            )

        except Exception as exc:
            session.rollback()
            finished_at = datetime.now(timezone.utc)
            sanitized = redact_secrets(str(exc), agmarknet_client.api_key)
            logger.warning("AGMARKNET spot price refresh failed: %s", sanitized)
            run = cls._record_run(
                db=session,
                status="FAILED",
                target_commodities=target_ids,
                started_at=started_at,
                finished_at=finished_at,
                error_message=sanitized,
            )
            return RefreshOutcome(
                run_id=run.run_id,
                status="FAILED",
                target_commodities=target_ids,
                result_classification="FAILED",
                summary=f"Refresh failed: {run.error_message}; prior cached quotes preserved.",
                error_message=run.error_message,
                started_at=started_at.isoformat(),
                finished_at=finished_at.isoformat(),
            )

        finally:
            if own_session:
                session.close()


def run_scheduled_mandi_price_refresh() -> RefreshOutcome:
    """Scheduler-compatible entry point for periodic background mandi price refreshes."""
    return AgmarknetRefreshService.refresh_pune_spot_prices()
