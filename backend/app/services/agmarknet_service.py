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
from datetime import datetime, timedelta, timezone
import logging
import math
import re
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
import uuid

import httpx
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config.redaction import redact_secrets
from app.config.settings import settings
from app.db.models import MandiModel, MandiPriceModel, MarketRefreshLeaseModel, MarketRefreshRunModel
from app.db.seed.india_catalog import EXPANDED_VERIFIED_MARKET_MAPPINGS
from app.db.session import SessionLocal
from app.utils.http_backoff import parse_retry_after_seconds

logger = logging.getLogger("fasaldisha.agmarknet")

AGMARKNET_SOURCE_LABEL = "AGMARKNET / data.gov.in"
ESTABLISHED_UNIT_QUINTAL = "INR/quintal"
SUPPORTED_PILOT_COMMODITIES: Tuple[str, ...] = ("onion", "tomato")
SUPPORTED_COMMODITIES: Tuple[str, ...] = (
    "onion",
    "tomato",
    "potato",
    "wheat",
    "soybean",
    "mustard",
    "cotton",
)
SUPPORTED_STATES: Tuple[str, ...] = (
    "maharashtra",
    "gujarat",
    "rajasthan",
    "madhya_pradesh",
    "punjab",
    "haryana",
    "uttar_pradesh",
    "karnataka",
    "telangana",
    "andhra_pradesh",
)

STATE_FILTER_NAMES: Dict[str, str] = {
    "maharashtra": "Maharashtra",
    "gujarat": "Gujarat",
    "rajasthan": "Rajasthan",
    "madhya_pradesh": "Madhya Pradesh",
    "punjab": "Punjab",
    "haryana": "Haryana",
    "uttar_pradesh": "Uttar Pradesh",
    "karnataka": "Karnataka",
    "telangana": "Telangana",
    "andhra_pradesh": "Andhra Pradesh",
}

COMMODITY_FILTER_NAMES: Dict[str, str] = {
    "onion": "Onion",
    "tomato": "Tomato",
    "potato": "Potato",
    "wheat": "Wheat",
    "soybean": "Soyabean",
    "mustard": "Mustard",
    "cotton": "Cotton",
}

_EXPLICIT_QUINTAL_UNITS = {
    "inr/quintal",
    "rs/quintal",
    "rs./quintal",
    "quintal",
    "inr per quintal",
    "rs per quintal",
}

_REFRESH_PROCESS_LOCK = threading.Lock()
_REFRESH_LEASE_NAME = "agmarknet_spot_refresh"
_REFRESH_LEASE_TTL_SECONDS = 1200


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
    Strictly maps exact supported AGMARKNET commodity names so related crops
    like `Onion Green`, `Mustard Oil`, or `Cotton Seed` are excluded cleanly.
    """
    cleaned = normalize_whitespace(raw_commodity).lower()
    exact_map = {
        "onion": "onion",
        "tomato": "tomato",
        "potato": "potato",
        "wheat": "wheat",
        "soyabean": "soybean",
        "soybean": "soybean",
        "mustard": "mustard",
        "cotton": "cotton",
    }
    return exact_map.get(cleaned)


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


# Verified APMC identities across Maharashtra, Gujarat, and Rajasthan from AGMARKNET / data.gov.in.
# Sub-markets are kept strictly distinct; ambiguous combined aliases are rejected.
def _build_verified_market_mappings() -> Dict[Tuple[str, str, str], VerifiedMarketMapping]:
    entries = [
        # Maharashtra — Pune (sub-yards kept strictly separate)
        ("maharashtra", "pune", "apmc pune", "mandi_pune_gultekdi", "164", "APMC Pune"),
        ("maharashtra", "pune", "apmc pune(gultekdi)", "mandi_pune_gultekdi", "164", "APMC Pune"),
        ("maharashtra", "pune", "pune(pimpri)", "mandi_pune_pimpri", "2148", "Pune(Pimpri)"),
        ("maharashtra", "pune", "apmc pune(pimpri)", "mandi_pune_pimpri", "2148", "Pune(Pimpri)"),
        ("maharashtra", "pune", "pune(moshi)", "mandi_pune_moshi", "3450", "Pune(Moshi)"),
        ("maharashtra", "pune", "apmc pune(moshi)", "mandi_pune_moshi", "3450", "Pune(Moshi)"),
        ("maharashtra", "pune", "khed(chakan)", "mandi_pune_chakan", "mh-pune-chakan", "Khed(Chakan)"),
        ("maharashtra", "pune", "chakan", "mandi_pune_chakan", "mh-pune-chakan", "Khed(Chakan)"),
        ("maharashtra", "pune", "shirur", "mandi_pune_shirur", "mh-pune-shirur", "Shirur"),
        ("maharashtra", "pune", "junnar(narayangaon)", "mandi_pune_junnar", "mh-pune-junnar", "Junnar(Narayangaon)"),
        ("maharashtra", "pune", "narayangaon", "mandi_pune_junnar", "mh-pune-junnar", "Junnar(Narayangaon)"),
        ("maharashtra", "pune", "baramati", "mandi_pune_baramati", "mh-pune-baramati", "Baramati"),
        # Maharashtra — Ahmednagar/Ahilyanagar, Nashik, Solapur, Nagpur, Kolhapur, Chhatrapati Sambhajinagar
        ("maharashtra", "ahmednagar", "ahmednagar", "mandi_ahmednagar", "mh-ahmednagar", "Ahmednagar"),
        ("maharashtra", "ahilyanagar", "ahmednagar", "mandi_ahmednagar", "mh-ahmednagar", "Ahmednagar"),
        ("maharashtra", "ahilyanagar", "apmc ahilyanagar", "mandi_ahmednagar", "mh-ahmednagar", "APMC Ahilyanagar"),
        ("maharashtra", "ahmednagar", "apmc ahilyanagar", "mandi_ahmednagar", "mh-ahmednagar", "APMC Ahilyanagar"),
        ("maharashtra", "ahmednagar", "shrigonda", "mandi_shrigonda", "mh-shrigonda", "Shrigonda"),
        ("maharashtra", "ahilyanagar", "shrigonda", "mandi_shrigonda", "mh-shrigonda", "Shrigonda"),
        ("maharashtra", "nashik", "lasalgaon", "mandi_nashik_lasalgaon", "mh-lasalgaon", "Lasalgaon"),
        ("maharashtra", "nashik", "apmc lasalgaon", "mandi_nashik_lasalgaon", "mh-lasalgaon", "APMC Lasalgaon"),
        ("maharashtra", "nashik", "lasalgaon(vinchur)", "mandi_nashik_lasalgaon", "mh-lasalgaon", "Lasalgaon(Vinchur)"),
        ("maharashtra", "nashik", "pimpalgaon", "mandi_nashik_pimpalgaon", "mh-pimpalgaon", "Pimpalgaon"),
        ("maharashtra", "nashik", "pimpalgaon baswant", "mandi_nashik_pimpalgaon", "mh-pimpalgaon", "Pimpalgaon Baswant"),
        ("maharashtra", "nashik", "apmc pimpalgaon baswant", "mandi_nashik_pimpalgaon", "mh-pimpalgaon", "APMC Pimpalgaon Baswant"),
        ("maharashtra", "solapur", "solapur", "mandi_solapur", "mh-solapur", "Solapur"),
        ("maharashtra", "solapur", "apmc solapur", "mandi_solapur", "mh-solapur", "APMC Solapur"),
        ("maharashtra", "nagpur", "nagpur", "mandi_nagpur", "mh-nagpur", "Nagpur"),
        ("maharashtra", "nagpur", "apmc nagpur", "mandi_nagpur", "mh-nagpur", "APMC Nagpur"),
        ("maharashtra", "nagpur", "nagpur(kalamna)", "mandi_nagpur", "mh-nagpur", "Nagpur(Kalamna)"),
        ("maharashtra", "kolhapur", "kolhapur", "mandi_kolhapur", "mh-kolhapur", "Kolhapur"),
        ("maharashtra", "kolhapur", "apmc kolhapur", "mandi_kolhapur", "mh-kolhapur", "APMC Kolhapur"),
        ("maharashtra", "aurangabad", "aurangabad", "mandi_csn", "mh-csn", "Chhatrapati Sambhajinagar"),
        ("maharashtra", "chhatrapati sambhajinagar", "chhatrapati sambhajinagar", "mandi_csn", "mh-csn", "Chhatrapati Sambhajinagar"),
        ("maharashtra", "chhatrapati sambhajinagar", "apmc chhatrapati sambhajinagar", "mandi_csn", "mh-csn", "APMC Chhatrapati Sambhajinagar"),
        ("maharashtra", "chhatrapati sambhajinagar", "apmc chattrapati sambhajinagar", "mandi_csn", "mh-csn", "APMC Chattrapati Sambhajinagar"),
        ("maharashtra", "chattrapati sambhajinagar", "apmc chattrapati sambhajinagar", "mandi_csn", "mh-csn", "APMC Chattrapati Sambhajinagar"),
        # Gujarat (distinct physical yards kept strictly separate; Vasana & Kadi Cotton Yard never conflated)
        ("gujarat", "ahmedabad", "ahmedabad", "mandi_ahmedabad_jamalpur", "gj-ahmedabad", "Ahmedabad"),
        ("gujarat", "ahmedabad", "ahmedabad(chimanbhai patal market vasana) apmc", "mandi_ahmedabad_vasana", "gj-ahm-vasana", "Ahmedabad(Chimanbhai Patal Market Vasana) APMC"),
        ("gujarat", "ahmedabad", "ahmedabad(chimanbhai patel market vasana) apmc", "mandi_ahmedabad_vasana", "gj-ahm-vasana", "Ahmedabad(Chimanbhai Patel Market Vasana) APMC"),
        ("gujarat", "ahmedabad", "viramgam", "mandi_viramgam", "gj-viramgam", "Viramgam"),
        ("gujarat", "ahmedabad", "viramgam apmc", "mandi_viramgam", "gj-viramgam", "Viramgam APMC"),
        ("gujarat", "ahmedabad", "dhandhuka", "mandi_dhandhuka", "gj-dhandhuka", "Dhandhuka"),
        ("gujarat", "ahmedabad", "dhandhuka apmc", "mandi_dhandhuka", "gj-dhandhuka", "Dhandhuka APMC"),
        ("gujarat", "ahmedabad", "bavla", "mandi_bavla", "gj-bavla", "Bavla"),
        ("gujarat", "ahmedabad", "apmc bavla", "mandi_bavla", "gj-bavla", "Bavla"),
        ("gujarat", "ahmedabad", "bavla apmc", "mandi_bavla", "gj-bavla", "Bavla APMC"),
        ("gujarat", "ahmedabad", "dholka", "mandi_dholka", "gj-dholka", "Dholka"),
        ("gujarat", "ahmedabad", "apmc dholka", "mandi_dholka", "gj-dholka", "Dholka"),
        ("gujarat", "ahmedabad", "dholka apmc", "mandi_dholka", "gj-dholka", "Dholka APMC"),
        ("gujarat", "ahmedabad", "sanand", "mandi_sanand", "gj-sanand", "Sanand"),
        ("gujarat", "ahmedabad", "apmc sanand", "mandi_sanand", "gj-sanand", "Sanand"),
        ("gujarat", "ahmedabad", "sanand apmc", "mandi_sanand", "gj-sanand", "Sanand APMC"),
        ("gujarat", "mehsana", "kadi", "mandi_kadi", "gj-kadi", "Kadi"),
        ("gujarat", "mehsana", "apmc kadi", "mandi_kadi", "gj-kadi", "Kadi"),
        ("gujarat", "mehsana", "kadi apmc", "mandi_kadi", "gj-kadi", "Kadi APMC"),
        ("gujarat", "mahesana", "kadi", "mandi_kadi", "gj-kadi", "Kadi"),
        ("gujarat", "mehsana", "kadi(kadi cotton yard) apmc", "mandi_kadi_cotton_yard", "gj-kadi-cotton", "Kadi(Kadi cotton Yard) APMC"),
        ("gujarat", "mahesana", "kadi(kadi cotton yard) apmc", "mandi_kadi_cotton_yard", "gj-kadi-cotton", "Kadi(Kadi cotton Yard) APMC"),
        ("gujarat", "mehsana", "unjha", "mandi_unjha", "gj-unjha", "Unjha"),
        ("gujarat", "mehsana", "apmc unjha", "mandi_unjha", "gj-unjha", "Unjha"),
        ("gujarat", "mehsana", "unjha apmc", "mandi_unjha", "gj-unjha", "Unjha APMC"),
        ("gujarat", "mahesana", "unjha", "mandi_unjha", "gj-unjha", "Unjha"),
        ("gujarat", "surat", "surat", "mandi_surat", "gj-surat", "Surat"),
        ("gujarat", "surat", "surat apmc", "mandi_surat", "gj-surat", "Surat APMC"),
        ("gujarat", "rajkot", "rajkot", "mandi_rajkot", "gj-rajkot", "Rajkot"),
        ("gujarat", "rajkot", "rajkot apmc", "mandi_rajkot", "gj-rajkot", "Rajkot APMC"),
        ("gujarat", "rajkot", "gondal", "mandi_gondal", "gj-gondal", "Gondal"),
        ("gujarat", "rajkot", "gondal apmc", "mandi_gondal", "gj-gondal", "Gondal APMC"),
        ("gujarat", "rajkot", "jetpur(dist.rajkot) apmc", "mandi_jetpur", "gj-jetpur", "Jetpur(Dist.Rajkot) APMC"),
        ("gujarat", "rajkot", "jasdan", "mandi_jasdan", "gj-jasdan", "Jasdan"),
        ("gujarat", "rajkot", "jasdan apmc", "mandi_jasdan", "gj-jasdan", "JASDAN APMC"),
        ("gujarat", "rajkot", "dhoraji", "mandi_dhoraji", "gj-dhoraji", "Dhoraji"),
        ("gujarat", "rajkot", "dhoraji apmc", "mandi_dhoraji", "gj-dhoraji", "Dhoraji APMC"),
        ("gujarat", "vadodara", "vadodara", "mandi_vadodara", "gj-vadodara", "Vadodara"),
        ("gujarat", "vadodara", "vadodara apmc", "mandi_vadodara", "gj-vadodara", "Vadodara APMC"),
        ("gujarat", "junagadh", "junagadh", "mandi_junagadh", "gj-junagadh", "Junagadh"),
        ("gujarat", "junagadh", "junagadh apmc", "mandi_junagadh", "gj-junagadh", "Junagadh APMC"),
        # Rajasthan
        ("rajasthan", "kota", "kota", "mandi_kota_bhamashah", "rj-kota", "Kota"),
        ("rajasthan", "kota", "kota apmc", "mandi_kota_bhamashah", "rj-kota", "Kota APMC"),
        ("rajasthan", "kota", "kota(fv)", "mandi_kota_bhamashah", "rj-kota", "Kota"),
        ("rajasthan", "kota", "kota(grain)", "mandi_kota_bhamashah", "rj-kota", "Kota"),
        ("rajasthan", "kota", "ramganjmandi", "mandi_ramganjmandi", "rj-ramganjmandi", "Ramganjmandi"),
        ("rajasthan", "kota", "ramganjmandi apmc", "mandi_ramganjmandi", "rj-ramganjmandi", "Ramganjmandi APMC"),
        ("rajasthan", "kota", "ramganj mandi", "mandi_ramganjmandi", "rj-ramganjmandi", "Ramganjmandi"),
        ("rajasthan", "kota", "ramganj mandi apmc", "mandi_ramganjmandi", "rj-ramganjmandi", "Ramganjmandi APMC"),
        ("rajasthan", "bundi", "bundi", "mandi_bundi", "rj-bundi", "Bundi"),
        ("rajasthan", "bundi", "apmc bundi", "mandi_bundi", "rj-bundi", "Bundi"),
        ("rajasthan", "bundi", "bundi apmc", "mandi_bundi", "rj-bundi", "Bundi APMC"),
        ("rajasthan", "bundi", "keshoraipatan", "mandi_keshoraipatan", "rj-keshoraipatan", "Keshoraipatan"),
        ("rajasthan", "bundi", "keshoraipatan apmc", "mandi_keshoraipatan", "rj-keshoraipatan", "Keshoraipatan APMC"),
        ("rajasthan", "bundi", "dei", "mandi_dei", "rj-dei", "Dei"),
        ("rajasthan", "bundi", "dei apmc", "mandi_dei", "rj-dei", "Dei APMC"),
        ("rajasthan", "baran", "baran", "mandi_baran", "rj-baran", "Baran"),
        ("rajasthan", "baran", "apmc baran", "mandi_baran", "rj-baran", "Baran"),
        ("rajasthan", "baran", "baran apmc", "mandi_baran", "rj-baran", "Baran APMC"),
        ("rajasthan", "baran", "atru", "mandi_atru", "rj-atru", "Atru"),
        ("rajasthan", "baran", "atru apmc", "mandi_atru", "rj-atru", "Atru APMC"),
        ("rajasthan", "jaipur", "jaipur(f&v)", "mandi_jaipur_muhana", "rj-jaipur-muhana", "Jaipur(F&V)"),
        ("rajasthan", "jaipur", "jaipur(muhana)", "mandi_jaipur_muhana", "rj-jaipur-muhana", "Jaipur(F&V)"),
        ("rajasthan", "jaipur", "jaipur(grain)", "mandi_jaipur_muhana", "rj-jaipur-muhana", "Jaipur(Grain)"),
        ("rajasthan", "jaipur", "chomu", "mandi_jaipur_chomu", "rj-chomu", "Chomu"),
        ("rajasthan", "jaipur", "chomu(f&v)", "mandi_jaipur_chomu", "rj-chomu", "Chomu"),
        ("rajasthan", "alwar", "alwar", "mandi_alwar", "rj-alwar", "Alwar"),
        ("rajasthan", "jodhpur", "jodhpur(grain)", "mandi_jodhpur", "rj-jodhpur", "Jodhpur(Grain)"),
        ("rajasthan", "jodhpur", "jodhpur(f&v)", "mandi_jodhpur", "rj-jodhpur", "Jodhpur(F&V)"),
        ("rajasthan", "jodhpur", "jodhpur", "mandi_jodhpur", "rj-jodhpur", "Jodhpur"),
        ("rajasthan", "sikar", "sikar", "mandi_sikar", "rj-sikar", "Sikar"),
        ("rajasthan", "bikaner", "bikaner", "mandi_bikaner", "rj-bikaner", "Bikaner"),
    ]
    for st, dist, mkt, mid in EXPANDED_VERIFIED_MARKET_MAPPINGS:
        entries.append(
            (st, dist, normalize_market_key(mkt), mid, f"{st[:2]}-{mid.replace('mandi_', '')}", mkt.title())
        )
    return {
        (st, dist, normalize_market_key(mkt)): VerifiedMarketMapping(
            mandi_id=mid,
            provider_market_id=pid,
            canonical_provider_name=cname,
            state_name=st,
            district_name=dist,
        )
        for st, dist, mkt, mid, pid, cname in entries
    }


VERIFIED_MARKET_MAPPINGS: Dict[Tuple[str, str, str], VerifiedMarketMapping] = (
    _build_verified_market_mappings()
)

AMBIGUOUS_MARKET_NAMES = {
    "pune",
    "apmc",
    "pune apmc",
    "pune market",
    "pune mandi",
    "pune sub-market",
    "pimpri moshi",
    "pune(pimpri/moshi)",
    "jaipur",
    "ahmedabad(bavla/dholka)",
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


# Per-commodity wholesale quintal lower sanity bounds used ONLY when upstream AGMARKNET
# payloads omit an explicit unit field (never applying raw vegetable bounds blindly to
# grains, oilseeds, or cotton).
COMMODITY_MIN_QUINTAL_MODAL: Dict[str, float] = {
    "onion": 100.0,
    "tomato": 100.0,
    "potato": 100.0,
    "wheat": 500.0,
    "soybean": 1000.0,
    "mustard": 1000.0,
    "cotton": 1000.0,
}

UNIT_PROVENANCE_EXPLICIT = "UPSTREAM_EXPLICIT"
UNIT_PROVENANCE_OMITTED_CONVENTION = "UPSTREAM_OMITTED_CONVENTION"


def inspect_quintal_unit(
    record: Dict[str, Any],
    commodity_id: str,
    min_price: float,
    modal_price: float,
    max_price: float,
) -> Tuple[Optional[str], Optional[str], str]:
    """
    Validate and establish `INR/quintal` unit and track whether upstream explicitly supplied
    unit metadata (`UPSTREAM_EXPLICIT`) or omitted it (`UPSTREAM_OMITTED_CONVENTION`).
    """
    explicit_unit = normalize_whitespace(record.get("unit") or record.get("price_unit")).lower()
    if explicit_unit:
        if explicit_unit in _EXPLICIT_QUINTAL_UNITS:
            return ESTABLISHED_UNIT_QUINTAL, None, UNIT_PROVENANCE_EXPLICIT
        return None, f"unsupported_unit:{explicit_unit}", "UNESTABLISHED"

    if commodity_id not in SUPPORTED_COMMODITIES or commodity_id not in COMMODITY_MIN_QUINTAL_MODAL:
        return None, f"unit_not_established_for_commodity:{commodity_id}", "UNESTABLISHED"

    min_expected_modal = COMMODITY_MIN_QUINTAL_MODAL[commodity_id]
    if (
        modal_price < min_expected_modal
        or min_price <= 0.0
        or max_price < modal_price
        or modal_price < min_price
    ):
        return None, "unit_not_established_or_price_anomaly", "UNESTABLISHED"

    return ESTABLISHED_UNIT_QUINTAL, None, UNIT_PROVENANCE_OMITTED_CONVENTION


def establish_quintal_unit(
    record: Dict[str, Any],
    commodity_id: str,
    min_price: float,
    modal_price: float,
    max_price: float,
) -> Tuple[Optional[str], Optional[str]]:
    """Backward-compatible wrapper returning `(unit, error_reason)`."""
    unit, err, _ = inspect_quintal_unit(
        record=record,
        commodity_id=commodity_id,
        min_price=min_price,
        modal_price=modal_price,
        max_price=max_price,
    )
    return unit, err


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


class AgmarknetRateLimitError(AgmarknetFetchError):
    """Raised when upstream returns HTTP 429 so schedulers can apply Retry-After backoff."""

    def __init__(self, message: str, retry_after_seconds: float) -> None:
        super().__init__(message)
        self.retry_after_seconds = float(retry_after_seconds)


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
    result_classification: str = "FAILED"  # IMPORTED_QUOTES | ZERO_USABLE_QUOTES | SKIPPED_MISSING_CONFIG | SKIPPED_CONCURRENT_REFRESH | RATE_LIMITED | FAILED
    summary: str = ""
    pages_fetched: int = 0
    records_fetched: int = 0
    quotes_stored: int = 0
    quotes_skipped: int = 0
    skip_reasons: Dict[str, int] = field(default_factory=dict)
    unmapped_markets: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    retry_after_seconds: Optional[float] = None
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
        district: Optional[str],
        commodity: str,
        offset: int,
    ) -> Dict[str, Any]:
        endpoint = self.relay_url or f"{self.base_url}/{self.resource_id}"
        params: Dict[str, Any] = {
            "format": "json",
            "limit": self.page_limit,
            "offset": offset,
            "filters[state]": state,
            "filters[commodity]": commodity,
        }
        if district:
            params["filters[district]"] = district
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
                if response.status_code == 429:
                    raw_retry = response.headers.get("Retry-After")
                    parsed_wait = parse_retry_after_seconds(
                        raw_retry,
                        default_seconds=0.0,
                        max_seconds=settings.AGMARKNET_RATE_LIMIT_MAX_COOLDOWN_SECONDS,
                    )
                    if attempt + 1 < attempts and parsed_wait <= 5.0:
                        self._sleep(parsed_wait if parsed_wait > 0 else min(2.0 ** attempt, 4.0))
                        continue
                    effective_cooldown = (
                        parsed_wait
                        if parsed_wait > 0
                        else float(settings.AGMARKNET_RATE_LIMIT_COOLDOWN_SECONDS)
                    )
                    raise AgmarknetRateLimitError(
                        f"AGMARKNET request rate-limited (HTTP 429); cooldown {int(round(effective_cooldown))}s",
                        retry_after_seconds=effective_cooldown,
                    )
                if response.status_code >= 500:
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
            except AgmarknetRateLimitError:
                raise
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
        district: Optional[str] = "Pune",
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
    unit_provenance: str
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

            unit, unit_err, unit_provenance = inspect_quintal_unit(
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
                unit_provenance=unit_provenance,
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
        target_state: str = "Maharashtra",
        target_district: Optional[str] = "Pune",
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
            target_state=target_state,
            target_district=target_district or "ALL",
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

    @staticmethod
    def _acquire_db_lease(bind_engine: Any, owner_id: str, ttl_seconds: int = _REFRESH_LEASE_TTL_SECONDS) -> bool:
        if bind_engine is None:
            return True
        try:
            with bind_engine.connect() as conn:
                if not inspect(conn).has_table("market_refresh_leases"):
                    return True
        except Exception:
            return True

        SessionCls = sessionmaker(autocommit=False, autoflush=False, bind=bind_engine)
        now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
        expires_naive = now_naive + timedelta(seconds=max(30, int(ttl_seconds)))
        lease_db = SessionCls()
        try:
            lease_db.query(MarketRefreshLeaseModel).filter(
                MarketRefreshLeaseModel.lock_name == _REFRESH_LEASE_NAME,
                MarketRefreshLeaseModel.expires_at <= now_naive,
            ).delete(synchronize_session=False)
            lease_db.commit()

            lease_db.add(
                MarketRefreshLeaseModel(
                    lock_name=_REFRESH_LEASE_NAME,
                    owner_id=owner_id,
                    acquired_at=now_naive,
                    expires_at=expires_naive,
                )
            )
            lease_db.commit()
            return True
        except IntegrityError:
            lease_db.rollback()
            return False
        finally:
            lease_db.close()

    @staticmethod
    def _release_db_lease(bind_engine: Any, owner_id: str) -> None:
        if bind_engine is None:
            return
        try:
            with bind_engine.connect() as conn:
                if not inspect(conn).has_table("market_refresh_leases"):
                    return
        except Exception:
            return

        SessionCls = sessionmaker(autocommit=False, autoflush=False, bind=bind_engine)
        lease_db = SessionCls()
        try:
            lease_db.query(MarketRefreshLeaseModel).filter(
                MarketRefreshLeaseModel.lock_name == _REFRESH_LEASE_NAME,
                MarketRefreshLeaseModel.owner_id == owner_id,
            ).delete(synchronize_session=False)
            lease_db.commit()
        except Exception:
            lease_db.rollback()
        finally:
            lease_db.close()

    @classmethod
    def refresh_spot_prices(
        cls,
        db: Optional[Session] = None,
        states: Sequence[str] = SUPPORTED_STATES,
        commodities: Sequence[str] = SUPPORTED_COMMODITIES,
        district: Optional[str] = None,
        client: Optional[AgmarknetClient] = None,
        use_process_lock: bool = True,
    ) -> RefreshOutcome:
        """
        Execute an atomic, idempotent, non-overlapping spot price refresh across supported states & commodities.
        Failed, rate-limited, or concurrent skipped refreshes preserve every prior stored quote and date untouched.
        """
        own_session = db is None
        session = db or SessionLocal()
        started_at = datetime.now(timezone.utc)
        target_states = [
            s.lower().strip() for s in states if s.lower().strip() in STATE_FILTER_NAMES
        ]
        if not target_states:
            target_states = list(SUPPORTED_STATES)

        target_ids = [
            c.lower().strip() for c in commodities if c.lower().strip() in COMMODITY_FILTER_NAMES
        ]
        if not target_ids:
            target_ids = list(SUPPORTED_COMMODITIES)

        state_label = ",".join(STATE_FILTER_NAMES[s] for s in target_states)
        district_label = normalize_whitespace(district) or "ALL"
        agmarknet_client = client or AgmarknetClient()

        process_lock_acquired = True
        if use_process_lock:
            process_lock_acquired = _REFRESH_PROCESS_LOCK.acquire(blocking=False)
        if not process_lock_acquired:
            finished_at = datetime.now(timezone.utc)
            if own_session:
                session.close()
            logger.info("AGMARKNET refresh skipped because another refresh is active in this process.")
            return RefreshOutcome(
                run_id="",
                status="SKIPPED",
                target_commodities=target_ids,
                result_classification="SKIPPED_CONCURRENT_REFRESH",
                summary="Refresh skipped: another refresh is already running; prior cached quotes preserved.",
                started_at=started_at.isoformat(),
                finished_at=finished_at.isoformat(),
            )

        lease_owner = str(uuid.uuid4())
        lease_acquired = False
        bind_engine = None
        try:
            bind_engine = session.get_bind()
            lease_acquired = cls._acquire_db_lease(bind_engine, lease_owner)
            if not lease_acquired:
                finished_at = datetime.now(timezone.utc)
                logger.info("AGMARKNET refresh skipped because an active database refresh lease exists.")
                return RefreshOutcome(
                    run_id="",
                    status="SKIPPED",
                    target_commodities=target_ids,
                    result_classification="SKIPPED_CONCURRENT_REFRESH",
                    summary="Refresh skipped: another worker holds the active refresh lease; prior cached quotes preserved.",
                    started_at=started_at.isoformat(),
                    finished_at=finished_at.isoformat(),
                )

            batches: List[FetchBatchResult] = []
            for state_id in target_states:
                state_filter = STATE_FILTER_NAMES[state_id]
                for comm_id in target_ids:
                    filter_name = COMMODITY_FILTER_NAMES[comm_id]
                    batches.append(
                        agmarknet_client.fetch_spot_records(
                            commodity_name=filter_name,
                            state=state_filter,
                            district=district,
                        )
                    )

            fetched_at = datetime.now(timezone.utc)
            all_raw_records: List[Dict[str, Any]] = []
            total_pages = 0
            for batch in batches:
                total_pages += batch.pages_fetched
                all_raw_records.extend(batch.records)

            if not all_raw_records:
                raise AgmarknetFetchError(
                    "AGMARKNET returned no records for the requested markets; prior quotes preserved."
                )

            quotes, skip_reasons, unmapped = cls.validate_and_normalize_records(
                raw_records=all_raw_records,
                target_commodity_ids=target_ids,
                fetched_at=fetched_at,
            )

            known_mandi_ids = {
                row[0] for row in session.query(MandiModel.mandi_id).all()
            }

            existing_quote_map: Dict[Tuple[str, str, str, str, str, str, str], MandiPriceModel] = {}
            seen_commodities = {q.commodity_id for q in quotes if q.mandi_id in known_mandi_ids}
            seen_dates = {q.price_date for q in quotes if q.mandi_id in known_mandi_ids}
            if seen_commodities and seen_dates:
                existing_rows = (
                    session.query(MandiPriceModel)
                    .filter(
                        MandiPriceModel.commodity_id.in_(list(seen_commodities)),
                        MandiPriceModel.price_date.in_(list(seen_dates)),
                        MandiPriceModel.source == AGMARKNET_SOURCE_LABEL,
                    )
                    .all()
                )
                for row in existing_rows:
                    key = (
                        row.mandi_id,
                        row.commodity_id,
                        row.price_date,
                        normalize_whitespace(row.variety).lower(),
                        normalize_whitespace(row.grade).lower(),
                        row.unit,
                        row.source,
                    )
                    existing_quote_map[key] = row

            stored_count = 0
            for q in quotes:
                if q.mandi_id not in known_mandi_ids:
                    skip_reasons["missing_catalog_mandi"] = skip_reasons.get("missing_catalog_mandi", 0) + 1
                    continue

                lookup_key = (
                    q.mandi_id,
                    q.commodity_id,
                    q.price_date,
                    q.variety.lower(),
                    q.grade.lower(),
                    q.unit,
                    q.source,
                )
                existing = existing_quote_map.get(lookup_key)

                if existing:
                    existing.min_price = q.min_price
                    existing.modal_price = q.modal_price
                    existing.max_price = q.max_price
                    existing.provider_market_name = q.provider_market_name
                    existing.provider_market_id = q.provider_market_id
                    existing.variety = q.variety
                    existing.grade = q.grade
                    existing.unit_provenance = q.unit_provenance
                    existing.source_classification = "REAL"
                    existing.fetched_at = q.fetched_at
                else:
                    new_row = MandiPriceModel(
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
                        unit_provenance=q.unit_provenance,
                        source=q.source,
                        fetched_at=q.fetched_at,
                    )
                    session.add(new_row)
                    existing_quote_map[lookup_key] = new_row
                stored_count += 1

            finished_at = datetime.now(timezone.utc)
            skipped_total = sum(skip_reasons.values())
            run = MarketRefreshRunModel(
                provider="AGMARKNET",
                resource_id=agmarknet_client.resource_id,
                status="SUCCESS",
                target_state=state_label,
                target_district=district_label,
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
                f"Imported or updated {stored_count} usable quote(s) across {state_label} "
                f"(fetched={len(all_raw_records)}, skipped={skipped_total})."
                if stored_count > 0
                else (
                    f"Feed succeeded with 0 usable quotes across {state_label} "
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
                target_state=state_label,
                target_district=district_label,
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

        except AgmarknetRateLimitError as exc:
            session.rollback()
            finished_at = datetime.now(timezone.utc)
            sanitized = redact_secrets(str(exc), agmarknet_client.api_key)
            logger.warning("AGMARKNET spot price refresh rate-limited: %s", sanitized)
            run = cls._record_run(
                db=session,
                status="FAILED",
                target_commodities=target_ids,
                started_at=started_at,
                finished_at=finished_at,
                target_state=state_label,
                target_district=district_label,
                error_message=sanitized,
            )
            return RefreshOutcome(
                run_id=run.run_id,
                status="FAILED",
                target_commodities=target_ids,
                result_classification="RATE_LIMITED",
                summary=f"Refresh rate-limited: {run.error_message}; prior cached quotes preserved.",
                error_message=run.error_message,
                retry_after_seconds=exc.retry_after_seconds,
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
                target_state=state_label,
                target_district=district_label,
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
            if lease_acquired:
                cls._release_db_lease(bind_engine, lease_owner)
            if use_process_lock and process_lock_acquired:
                _REFRESH_PROCESS_LOCK.release()
            if own_session:
                session.close()

    @classmethod
    def refresh_pune_spot_prices(
        cls,
        db: Optional[Session] = None,
        commodities: Sequence[str] = SUPPORTED_PILOT_COMMODITIES,
        client: Optional[AgmarknetClient] = None,
    ) -> RefreshOutcome:
        """
        Execute an atomic, idempotent Pune spot price refresh for Onion and Tomato.
        Preserved compatibility wrapper over `refresh_spot_prices`.
        """
        target_ids = [c.lower().strip() for c in commodities if c.lower().strip() in {"onion", "tomato"}]
        if not target_ids:
            target_ids = list(SUPPORTED_PILOT_COMMODITIES)
        return cls.refresh_spot_prices(
            db=db,
            states=("maharashtra",),
            commodities=target_ids,
            district="Pune",
            client=client,
        )


def run_scheduled_mandi_price_refresh() -> RefreshOutcome:
    """Scheduler-compatible entry point for periodic background mandi price refreshes."""
    return AgmarknetRefreshService.refresh_spot_prices(
        states=settings.AGMARKNET_REFRESH_STATES,
        commodities=settings.AGMARKNET_REFRESH_COMMODITIES,
    )
