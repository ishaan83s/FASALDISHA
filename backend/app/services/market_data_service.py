"""
Market Data Service: Authentic Live Spot Price Access & Legacy Baseline Lookup.
SSOT Reference: 02_DATA_AND_ML_SSOT.md, 04_DATABASE_CONTRACT.md
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.models import MandiModel, MandiPriceModel, MarketRefreshRunModel
from app.schemas.analysis import (
    ComparableQuoteGroup,
    LivePriceComparison,
    LivePriceObservation,
    LiveQuoteFreshness,
    RefreshStatusSummary,
)
from app.schemas.common import DataClassification
from app.schemas.geography import Commodity
from app.services.agmarknet_service import normalize_whitespace

_IST = timezone(timedelta(hours=5, minutes=30))
_LIVE_SOURCE_CLASSES = ("REAL", "CACHED_REAL")
_LIVE_UNIT = "INR/quintal"

LIVE_COMPARISON_SCOPE_NOTE = (
    "Reported spot price comparison from verified market observations only. "
    "Batch totals reflect estimated gross sale value (modal price x quantity). "
    "Excludes synthetic buyer demand, Day 7 ML forecasts, straight-line transport costs, "
    "and hold/sell timing advice."
)


def _current_ist_date() -> date:
    return datetime.now(_IST).date()


def _parse_iso_date(date_str: Optional[str]) -> Optional[date]:
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _clean_optional_str(value: Optional[str]) -> Optional[str]:
    cleaned = normalize_whitespace(value)
    return cleaned if cleaned else None


class MarketDataService:
    @staticmethod
    def _query_live_rows_for_mandi(
        mandi_id: str,
        commodity_id: str,
        db: Session,
    ) -> List[MandiPriceModel]:
        """
        Fetch latest reported live quotes for one mandi and commodity.
        Strictly excludes seeded demo rows (`source_classification == 'SEEDED'`,
        `source == 'SEEDED'`, or null `fetched_at`). Keeps distinct `(variety, grade)`
        entries on the mandi's latest reporting date separate.
        """
        rows = (
            db.query(MandiPriceModel)
            .filter(
                MandiPriceModel.mandi_id == mandi_id,
                MandiPriceModel.commodity_id == commodity_id.lower().strip(),
                MandiPriceModel.source_classification.in_(_LIVE_SOURCE_CLASSES),
                MandiPriceModel.source != "SEEDED",
                MandiPriceModel.fetched_at.isnot(None),
                MandiPriceModel.unit == _LIVE_UNIT,
                MandiPriceModel.modal_price > 0,
            )
            .order_by(MandiPriceModel.price_date.desc(), MandiPriceModel.fetched_at.desc())
            .all()
        )
        if not rows:
            return []

        valid_rows = [r for r in rows if _parse_iso_date(r.price_date) is not None]
        if not valid_rows:
            return []

        latest_date = max(r.price_date for r in valid_rows)
        latest_rows = [r for r in valid_rows if r.price_date == latest_date]
        latest_rows.sort(
            key=lambda r: (
                normalize_whitespace(r.variety).lower(),
                normalize_whitespace(r.grade).lower(),
                r.source or "",
            )
        )
        return latest_rows

    @classmethod
    def get_latest_live_price(
        cls,
        mandi_id: str,
        commodity_id: str,
        db: Session,
        reference_date: Optional[date] = None,
    ) -> Tuple[Optional[float], DataClassification, Optional[MandiPriceModel]]:
        """
        Strict live-price scalar lookup (zero seeded or hardcoded fallback).
        Returns `(None, UNAVAILABLE, None)` if no verified imported observation exists.
        """
        live_rows = cls._query_live_rows_for_mandi(mandi_id=mandi_id, commodity_id=commodity_id, db=db)
        if not live_rows:
            return (None, DataClassification.UNAVAILABLE, None)

        # Deterministic selection for scalar pipeline input without collapsing stored rows:
        # prefer 'Local' benchmark variety if reported, otherwise first alphabetically.
        selected = next(
            (r for r in live_rows if normalize_whitespace(r.variety).lower() == "local"),
            live_rows[0],
        )
        ref_date = reference_date or _current_ist_date()
        parsed_date = _parse_iso_date(selected.price_date)
        age_days = max(0, (ref_date - parsed_date).days) if parsed_date else 999
        classification = (
            DataClassification.REAL
            if age_days <= settings.LIVE_PRICE_CURRENT_MAX_AGE_DAYS
            else DataClassification.CACHED_REAL
        )
        return (selected.modal_price, classification, selected)

    @staticmethod
    def get_legacy_seeded_baseline_price(
        mandi_id: str,
        commodity_id: str,
        db: Session,
    ) -> Tuple[Optional[float], DataClassification]:
        """
        Legacy seeded demo row lookup for non-live compatibility paths only.
        Never reads hardcoded constant dictionaries and never executes on the live-price path.
        """
        seeded = (
            db.query(MandiPriceModel)
            .filter(
                MandiPriceModel.mandi_id == mandi_id,
                MandiPriceModel.commodity_id == commodity_id.lower().strip(),
                MandiPriceModel.source_classification == DataClassification.SEEDED.value,
            )
            .order_by(MandiPriceModel.price_date.desc())
            .first()
        )
        if seeded and seeded.modal_price > 0:
            return (seeded.modal_price, DataClassification.SEEDED)
        return (None, DataClassification.UNAVAILABLE)

    @classmethod
    def get_latest_price(
        cls,
        mandi_id: str,
        commodity_id: str,
        db: Session,
        allow_seeded_baseline: bool = False,
        reference_date: Optional[date] = None,
    ) -> Tuple[Optional[float], DataClassification]:
        """
        Primary price accessor. By default enforces the strict live-price path
        (zero seeded or hardcoded fallback). Callers supporting legacy seeded demo
        baselines must opt in explicitly via `allow_seeded_baseline=True`.
        """
        live_price, live_class, _ = cls.get_latest_live_price(
            mandi_id=mandi_id,
            commodity_id=commodity_id,
            db=db,
            reference_date=reference_date,
        )
        if live_price is not None:
            return (live_price, live_class)
        if allow_seeded_baseline:
            return cls.get_legacy_seeded_baseline_price(mandi_id=mandi_id, commodity_id=commodity_id, db=db)
        return (None, DataClassification.UNAVAILABLE)

    @staticmethod
    def _get_refresh_status(db: Session) -> RefreshStatusSummary:
        latest_attempt = (
            db.query(MarketRefreshRunModel)
            .order_by(MarketRefreshRunModel.started_at.desc())
            .first()
        )
        if not latest_attempt:
            return RefreshStatusSummary(status="NEVER_RUN")

        latest_success = (
            db.query(MarketRefreshRunModel)
            .filter(MarketRefreshRunModel.status == "SUCCESS")
            .order_by(MarketRefreshRunModel.started_at.desc())
            .first()
        )
        return RefreshStatusSummary(
            status=latest_attempt.status,
            last_attempt_at=(
                latest_attempt.finished_at.isoformat()
                if latest_attempt.finished_at
                else latest_attempt.started_at.isoformat()
            ),
            last_success_at=(
                (latest_success.finished_at or latest_success.started_at).isoformat()
                if latest_success
                else None
            ),
        )

    @classmethod
    def build_live_price_comparison(
        cls,
        commodity: Commodity,
        nearby_matches: List[Tuple[MandiModel, float]],
        quantity_quintals: float,
        db: Session,
        reference_date: Optional[date] = None,
    ) -> LivePriceComparison:
        """
        Build honest reported-price comparison strictly from imported authentic quotes.
        - Never falls back to seeded demo rows or hardcoded modal prices.
        - Never collapses distinct varieties or grades.
        - Compares only quotes matching crop, variety, grade (where supplied),
          compatible unit (`INR/quintal`), and comparable reporting date.
        - Retains mandis handling the crop even when a quote is missing.
        """
        ref_date = reference_date or _current_ist_date()
        max_age_current = max(0, int(settings.LIVE_PRICE_CURRENT_MAX_AGE_DAYS))
        date_window = max(0, int(settings.LIVE_PRICE_COMPARABLE_DATE_WINDOW_DAYS))
        refresh_status = cls._get_refresh_status(db)

        observations: List[LivePriceObservation] = []
        available_quotes: List[LivePriceObservation] = []

        for mandi_model, dist_km in nearby_matches:
            live_rows = cls._query_live_rows_for_mandi(
                mandi_id=mandi_model.mandi_id,
                commodity_id=commodity.commodity_id,
                db=db,
            )
            if not live_rows:
                reason = (
                    f"Mandi actively trades {commodity.commodity_name}; no verified AGMARKNET quote "
                    "is available for this market."
                )
                if refresh_status.status == "FAILED":
                    reason = (
                        f"Mandi actively trades {commodity.commodity_name}; latest feed refresh failed "
                        "and no prior real quote is cached."
                    )
                observations.append(
                    LivePriceObservation(
                        mandi_id=mandi_model.mandi_id,
                        mandi_name=mandi_model.mandi_name,
                        district_id=mandi_model.district_id,
                        state_id=mandi_model.state_id,
                        latitude=mandi_model.latitude,
                        longitude=mandi_model.longitude,
                        distance_km=dist_km,
                        handles_commodity=True,
                        commodity_id=commodity.commodity_id,
                        commodity_name=commodity.commodity_name,
                        freshness=LiveQuoteFreshness.UNAVAILABLE,
                        classification=DataClassification.UNAVAILABLE,
                        status_reason=reason,
                    )
                )
                continue

            for row in live_rows:
                parsed_date = _parse_iso_date(row.price_date)
                age_days = max(0, (ref_date - parsed_date).days) if parsed_date else 0
                if age_days <= max_age_current:
                    freshness = LiveQuoteFreshness.CURRENT
                    classification = DataClassification.REAL
                    status_reason = (
                        f"Current reported quote ({row.price_date}, age {age_days}d <= {max_age_current}d limit)."
                    )
                else:
                    freshness = LiveQuoteFreshness.DATED_LAST_KNOWN
                    classification = DataClassification.CACHED_REAL
                    status_reason = (
                        f"Dated last-known quote preserved from {row.price_date} ({age_days} days old)."
                    )

                row_unit_basis = getattr(row, "unit_provenance", None) or "UPSTREAM_OMITTED_CONVENTION"
                if row_unit_basis != "UPSTREAM_EXPLICIT":
                    status_reason = (
                        f"{status_reason} Upstream feed omitted unit; INR/quintal convention "
                        "applied under per-commodity wholesale bounds."
                    )

                gross_val = round(row.modal_price * quantity_quintals, 2)
                obs = LivePriceObservation(
                    mandi_id=mandi_model.mandi_id,
                    mandi_name=mandi_model.mandi_name,
                    district_id=mandi_model.district_id,
                    state_id=mandi_model.state_id,
                    latitude=mandi_model.latitude,
                    longitude=mandi_model.longitude,
                    distance_km=dist_km,
                    provider_market_name=row.provider_market_name,
                    provider_market_id=row.provider_market_id,
                    handles_commodity=True,
                    commodity_id=commodity.commodity_id,
                    commodity_name=commodity.commodity_name,
                    variety=_clean_optional_str(row.variety),
                    grade=_clean_optional_str(row.grade),
                    min_price=row.min_price,
                    modal_price=row.modal_price,
                    max_price=row.max_price,
                    unit=row.unit,
                    unit_basis=row_unit_basis,
                    estimated_gross_sale_value=gross_val,
                    reported_date=row.price_date,
                    age_days=age_days,
                    freshness=freshness,
                    classification=classification,
                    source=row.source,
                    fetched_at=row.fetched_at.isoformat() if row.fetched_at else None,
                    status_reason=status_reason,
                )
                observations.append(obs)
                available_quotes.append(obs)

        # Group strictly by (commodity, variety, grade, unit) then comparable reporting date window
        by_attr: Dict[Tuple[str, str, str, str], List[LivePriceObservation]] = defaultdict(list)
        for obs in available_quotes:
            attr_key = (
                obs.commodity_id,
                normalize_whitespace(obs.variety).lower(),
                normalize_whitespace(obs.grade).lower(),
                normalize_whitespace(obs.unit).upper(),
            )
            by_attr[attr_key].append(obs)

        comparable_groups: List[ComparableQuoteGroup] = []
        for attr_key, group_obs in by_attr.items():
            # Sort newest reporting date first, then distance ascending
            dated_items = sorted(
                group_obs,
                key=lambda q: (q.reported_date or "", -q.distance_km),
                reverse=True,
            )

            clusters: List[List[LivePriceObservation]] = []
            for item in dated_items:
                item_date = _parse_iso_date(item.reported_date)
                if not item_date:
                    continue
                placed = False
                for cl in clusters:
                    anchor_date = _parse_iso_date(cl[0].reported_date)
                    if anchor_date and abs((anchor_date - item_date).days) <= date_window:
                        cl.append(item)
                        placed = True
                        break
                if not placed:
                    clusters.append([item])

            for cl in clusters:
                distinct_mandis = {q.mandi_id for q in cl}
                if len(distinct_mandis) < 2:
                    continue
                sorted_quotes = sorted(cl, key=lambda q: (q.distance_km, q.mandi_name))
                dates = sorted({q.reported_date for q in sorted_quotes if q.reported_date})
                date_label = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"
                sample = sorted_quotes[0]
                g_key = "|".join([
                    attr_key[0],
                    attr_key[1] or "-",
                    attr_key[2] or "-",
                    attr_key[3],
                    date_label,
                ])
                comparable_groups.append(
                    ComparableQuoteGroup(
                        group_key=g_key,
                        commodity_name=commodity.commodity_name,
                        variety=sample.variety,
                        grade=sample.grade,
                        unit=sample.unit or _LIVE_UNIT,
                        reported_date_window=date_label,
                        comparable_mandi_count=len(distinct_mandis),
                        comparison_available=True,
                        quotes=sorted_quotes,
                    )
                )

        comparable_groups.sort(
            key=lambda g: (
                1 if any(q.freshness == LiveQuoteFreshness.CURRENT for q in g.quotes) else 0,
                g.comparable_mandi_count,
                g.reported_date_window,
            ),
            reverse=True,
        )

        # Sort flat observation list: available quotes first by distance, then missing-quote mandis
        observations.sort(
            key=lambda o: (
                1 if o.freshness == LiveQuoteFreshness.UNAVAILABLE else 0,
                o.distance_km,
                o.mandi_name,
                (o.variety or "").lower(),
                (o.grade or "").lower(),
            )
        )

        comparison_available = len(comparable_groups) > 0
        comparable_mandi_count = (
            max(g.comparable_mandi_count for g in comparable_groups)
            if comparable_groups
            else (1 if len(available_quotes) == 1 else 0)
        )

        unavailable_reason: Optional[str] = None
        if not comparison_available:
            if not available_quotes:
                if refresh_status.status == "FAILED":
                    unavailable_reason = "Mandi prices are temporarily unavailable. Please try again later."
                else:
                    unavailable_reason = (
                        "Comparison unavailable: no verified AGMARKNET spot quotes have been imported yet "
                        "for nearby mandis. Seeded demo prices are excluded."
                    )
            elif len(available_quotes) == 1:
                only = available_quotes[0]
                v_label = only.variety or "Unspecified variety"
                g_label = only.grade or "Unspecified grade"
                unavailable_reason = (
                    f"Comparison unavailable: only 1 verified quote is available "
                    f"({only.mandi_name} • {v_label} / {g_label} on {only.reported_date}). "
                    "At least 2 markets with matching crop, variety, grade, unit, and comparable reporting date are required."
                )
            else:
                distinct_specs = sorted(
                    {
                        f"{q.variety or '-'}/{q.grade or '-'} ({q.reported_date})"
                        for q in available_quotes
                    }
                )
                unavailable_reason = (
                    "Comparison unavailable: available quotes cannot be compared because they differ in "
                    f"variety, grade, or reporting date ({'; '.join(distinct_specs[:4])}). "
                    "At least 2 distinct markets must share matching crop, variety, grade, compatible unit, and comparable reporting date."
                )

        scope_note = LIVE_COMPARISON_SCOPE_NOTE
        if any(q.unit_basis and q.unit_basis != "UPSTREAM_EXPLICIT" for q in available_quotes):
            scope_note = (
                f"{LIVE_COMPARISON_SCOPE_NOTE} Upstream feed omitted row-level unit metadata; "
                "INR/quintal convention is disclosed explicitly under per-commodity wholesale sanity bounds."
            )

        return LivePriceComparison(
            title="Reported Mandi Price Comparison",
            commodity_id=commodity.commodity_id,
            commodity_name=commodity.commodity_name,
            quantity_quintals=quantity_quintals,
            freshness_rule_current_max_age_days=max_age_current,
            comparable_date_window_days=date_window,
            comparison_available=comparison_available,
            comparable_mandi_count=comparable_mandi_count,
            unavailable_reason=unavailable_reason,
            scope_note=scope_note,
            comparable_groups=comparable_groups,
            observations=observations,
            refresh_status=refresh_status,
        )
