"""
Geography Service: Manages States, Districts, and Commodity Catalogs.
SSOT Reference: 01_SYSTEM_ARCHITECTURE.md, 04_DATABASE_CONTRACT.md
"""
from typing import Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.db.models import StateModel, DistrictModel, CommodityModel, MandiModel, MandiPriceModel
from app.db.seed.india_catalog import COVERAGE_UNMAPPED, COVERAGE_VERIFIED, get_state_catalog_entry
from app.schemas.geography import (
    State,
    District,
    Commodity,
    ResolvedLocation,
    CoverageOverview,
    StateCoverageSummary,
)
from app.schemas.common import DataClassification, PerishabilityClass, CropGroup


class GeographyService:
    @staticmethod
    def _district_counts_by_state(db: Session) -> Dict[str, int]:
        rows = (
            db.query(DistrictModel.state_id, func.count(DistrictModel.district_id))
            .filter(DistrictModel.active == True)
            .group_by(DistrictModel.state_id)
            .all()
        )
        return {state_id: int(count) for state_id, count in rows}

    @staticmethod
    def _mandi_counts_by_state(db: Session) -> Dict[str, int]:
        rows = (
            db.query(MandiModel.state_id, func.count(MandiModel.mandi_id))
            .filter(MandiModel.active == True)
            .group_by(MandiModel.state_id)
            .all()
        )
        return {state_id: int(count) for state_id, count in rows}

    @staticmethod
    def _mandi_counts_by_district(db: Session, state_id: str) -> Dict[str, int]:
        rows = (
            db.query(MandiModel.district_id, func.count(MandiModel.mandi_id))
            .filter(MandiModel.state_id == state_id, MandiModel.active == True)
            .group_by(MandiModel.district_id)
            .all()
        )
        return {district_id: int(count) for district_id, count in rows}

    @staticmethod
    def _live_quote_counts_by_state(db: Session) -> Dict[str, int]:
        rows = (
            db.query(MandiModel.state_id, func.count(MandiPriceModel.price_id))
            .join(MandiModel, MandiModel.mandi_id == MandiPriceModel.mandi_id)
            .filter(MandiPriceModel.source_classification.in_(["REAL", "CACHED_REAL"]))
            .group_by(MandiModel.state_id)
            .all()
        )
        return {state_id: int(count) for state_id, count in rows}

    @staticmethod
    def _live_quote_counts_by_district(db: Session, state_id: str) -> Dict[str, int]:
        rows = (
            db.query(MandiModel.district_id, func.count(MandiPriceModel.price_id))
            .join(MandiModel, MandiModel.mandi_id == MandiPriceModel.mandi_id)
            .filter(
                MandiModel.state_id == state_id,
                MandiPriceModel.source_classification.in_(["REAL", "CACHED_REAL"]),
            )
            .group_by(MandiModel.district_id)
            .all()
        )
        return {district_id: int(count) for district_id, count in rows}

    @staticmethod
    def get_states(db: Session) -> List[State]:
        states = db.query(StateModel).filter(StateModel.active == True).all()
        district_counts = GeographyService._district_counts_by_state(db)
        mandi_counts = GeographyService._mandi_counts_by_state(db)
        quote_counts = GeographyService._live_quote_counts_by_state(db)

        enriched: List[State] = []
        for s in states:
            d_count = district_counts.get(s.state_id, 0)
            m_count = mandi_counts.get(s.state_id, 0)
            q_count = quote_counts.get(s.state_id, 0)
            catalog_entry = get_state_catalog_entry(s.state_id)
            verified = m_count > 0
            coverage_status = COVERAGE_VERIFIED if verified else COVERAGE_UNMAPPED
            coverage_note = (
                catalog_entry.coverage_note
                if catalog_entry
                else (
                    f"{m_count} verified APMC mandis mapped across {d_count} districts."
                    if verified
                    else "No verified AGMARKNET mandi mappings in catalog yet."
                )
            )
            enriched.append(
                State(
                    state_id=s.state_id,
                    state_name=s.state_name,
                    active=s.active,
                    source_classification=DataClassification(s.source_classification),
                    district_count=d_count,
                    mandi_count=m_count,
                    live_quote_count=q_count,
                    coverage_status=coverage_status,
                    coverage_note=coverage_note,
                )
            )

        # Keep verified AGMARKNET states first (preserving showcase priority), then alphabetical unmapped states
        priority = {
            "maharashtra": 0,
            "gujarat": 1,
            "rajasthan": 2,
            "madhya_pradesh": 3,
            "punjab": 4,
            "haryana": 5,
            "uttar_pradesh": 6,
            "karnataka": 7,
            "telangana": 8,
            "andhra_pradesh": 9,
        }
        enriched.sort(
            key=lambda st: (
                0 if st.coverage_status == COVERAGE_VERIFIED else 1,
                priority.get(st.state_id, 100),
                st.state_name,
            )
        )
        return enriched

    @staticmethod
    def get_districts(state_id: str, db: Session) -> List[District]:
        normalized_state = state_id.lower().strip()
        districts = (
            db.query(DistrictModel)
            .filter(DistrictModel.state_id == normalized_state, DistrictModel.active == True)
            .all()
        )
        mandi_counts = GeographyService._mandi_counts_by_district(db, normalized_state)
        quote_counts = GeographyService._live_quote_counts_by_district(db, normalized_state)
        return [
            District(
                district_id=d.district_id,
                state_id=d.state_id,
                district_name=d.district_name,
                latitude=d.latitude,
                longitude=d.longitude,
                active=d.active,
                source_classification=DataClassification(d.source_classification),
                mandi_count=mandi_counts.get(d.district_id, 0),
                live_quote_count=quote_counts.get(d.district_id, 0),
                coverage_status=(
                    COVERAGE_VERIFIED if mandi_counts.get(d.district_id, 0) > 0 else COVERAGE_UNMAPPED
                ),
            )
            for d in districts
        ]

    @staticmethod
    def get_coverage_overview(db: Session) -> CoverageOverview:
        states = GeographyService.get_states(db)
        verified_states = [s for s in states if s.coverage_status == COVERAGE_VERIFIED]
        unmapped_states = [s for s in states if s.coverage_status != COVERAGE_VERIFIED]
        return CoverageOverview(
            total_states=len(states),
            verified_mandi_states=len(verified_states),
            unmapped_states=len(unmapped_states),
            verified_districts=sum(s.district_count for s in verified_states),
            verified_mandis=sum(s.mandi_count for s in verified_states),
            total_live_quotes=sum(s.live_quote_count for s in states),
            states=[
                StateCoverageSummary(
                    state_id=s.state_id,
                    state_name=s.state_name,
                    district_count=s.district_count,
                    mandi_count=s.mandi_count,
                    live_quote_count=s.live_quote_count,
                    coverage_status=s.coverage_status,
                    coverage_note=s.coverage_note,
                )
                for s in states
            ],
        )

    @staticmethod
    def get_district_by_id(district_id: str, db: Session) -> Optional[District]:
        d = (
            db.query(DistrictModel)
            .filter(DistrictModel.district_id == district_id.lower().strip(), DistrictModel.active == True)
            .first()
        )
        if not d:
            return None
        return District(
            district_id=d.district_id,
            state_id=d.state_id,
            district_name=d.district_name,
            latitude=d.latitude,
            longitude=d.longitude,
            active=d.active,
            source_classification=DataClassification(d.source_classification),
        )

    @staticmethod
    def resolve_location(
        latitude: float,
        longitude: float,
        db: Session,
        max_confidence_radius_km: float = 120.0,
    ) -> ResolvedLocation:
        """
        Resolves device GPS coordinates against the supported geography catalog.
        Finds the nearest supported district reference centroid using Haversine distance.
        If nearest district is within max_confidence_radius_km, returns RESOLVED administrative context.
        If coordinates are outside supported regions, returns OUT_OF_BOUNDS without guessing.
        """
        from app.services.mandi_service import haversine_distance

        all_districts = (
            db.query(DistrictModel, StateModel.state_name)
            .join(StateModel, StateModel.state_id == DistrictModel.state_id)
            .filter(DistrictModel.active == True, StateModel.active == True)
            .all()
        )

        if not all_districts:
            return ResolvedLocation(
                latitude=latitude,
                longitude=longitude,
                in_supported_region=False,
                display_name="Geography catalog unavailable",
                source="GPS",
                resolution_status="OUT_OF_BOUNDS",
            )

        best_dist = float("inf")
        best_match = None
        best_state_name = ""

        for d_model, state_name in all_districts:
            if d_model.latitude is not None and d_model.longitude is not None:
                dist = haversine_distance(latitude, longitude, d_model.latitude, d_model.longitude)
                if dist < best_dist:
                    best_dist = dist
                    best_match = d_model
                    best_state_name = state_name

        if best_match and best_dist <= max_confidence_radius_km:
            return ResolvedLocation(
                state_id=best_match.state_id,
                state_name=best_state_name,
                district_id=best_match.district_id,
                district_name=best_match.district_name,
                latitude=latitude,
                longitude=longitude,
                distance_km=best_dist,
                in_supported_region=True,
                display_name=f"{best_match.district_name}, {best_state_name} (GPS)",
                source="GPS",
                resolution_status="RESOLVED",
            )

        return ResolvedLocation(
            state_id=None,
            state_name=None,
            district_id=None,
            district_name=None,
            latitude=latitude,
            longitude=longitude,
            distance_km=best_dist if best_match else None,
            in_supported_region=False,
            display_name=(
                f"Location ({latitude:.2f}°N, {longitude:.2f}°E) is outside supported coverage regions "
                f"(nearest mapped agricultural district: {best_match.district_name}, {best_state_name} at {best_dist:.0f} km)"
                if best_match
                else f"Location ({latitude:.2f}°N, {longitude:.2f}°E) is outside supported coverage regions"
            ),
            source="GPS",
            resolution_status="OUT_OF_BOUNDS",
        )

    @staticmethod
    def get_commodities(
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> List[Commodity]:
        query = db.query(CommodityModel).filter(CommodityModel.active == True) if db else []
        commodities = query.all() if db else []
        return [
            Commodity(
                commodity_id=c.commodity_id,
                commodity_name=c.commodity_name,
                commodity_category=c.commodity_category,
                perishability_class=PerishabilityClass(c.perishability_class),
                crop_group=CropGroup(c.legacy_crop_group),
                unit=c.unit,
                active=c.active,
            )
            for c in commodities
        ]

    @staticmethod
    def get_commodity_by_id(commodity_id: str, db: Session) -> Optional[Commodity]:
        c = db.query(CommodityModel).filter(CommodityModel.commodity_id == commodity_id.lower().strip()).first()
        if not c:
            return None
        return Commodity(
            commodity_id=c.commodity_id,
            commodity_name=c.commodity_name,
            commodity_category=c.commodity_category,
            perishability_class=PerishabilityClass(c.perishability_class),
            crop_group=CropGroup(c.legacy_crop_group),
            unit=c.unit,
            active=c.active,
        )
