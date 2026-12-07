"""
Initial Seed Data & India Agricultural Market Catalog Seeder.
SSOT Reference: 02_DATA_AND_ML_SSOT.md, 04_DATABASE_CONTRACT.md, 13_JUDGE_PROOF_AND_P0_ACCEPTANCE.md
"""
from typing import List, Dict, Any, Optional
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from app.db.session import SessionLocal, init_db
from app.db.models import (
    StateModel,
    DistrictModel,
    CommodityModel,
    MandiModel,
    MandiCommodityModel,
    MandiPriceModel,
    BuyerModel,
    WeatherEventModel,
)
from app.db.seed.india_catalog import (
    INDIA_STATES_CATALOG,
    EXPANDED_VERIFIED_DISTRICTS,
    EXPANDED_VERIFIED_MANDIS,
    EXPANDED_LIVE_ONLY_MANDI_IDS,
)

STATES: List[Dict[str, Any]] = [
    {
        "state_id": entry.state_id,
        "state_name": entry.state_name,
        "active": True,
        "source_classification": "REAL",
    }
    for entry in INDIA_STATES_CATALOG
]

DISTRICTS: List[Dict[str, Any]] = [
    # Maharashtra
    {"district_id": "pune", "state_id": "maharashtra", "district_name": "Pune", "latitude": 18.5204, "longitude": 73.8567, "active": True},
    {"district_id": "nashik", "state_id": "maharashtra", "district_name": "Nashik", "latitude": 20.0000, "longitude": 73.7800, "active": True},
    {"district_id": "ahmednagar", "state_id": "maharashtra", "district_name": "Ahmednagar", "latitude": 19.0952, "longitude": 74.7496, "active": True},
    {"district_id": "solapur", "state_id": "maharashtra", "district_name": "Solapur", "latitude": 17.6599, "longitude": 75.9064, "active": True},
    {"district_id": "kolhapur", "state_id": "maharashtra", "district_name": "Kolhapur", "latitude": 16.7050, "longitude": 74.2433, "active": True},
    {"district_id": "nagpur", "state_id": "maharashtra", "district_name": "Nagpur", "latitude": 21.1458, "longitude": 79.0882, "active": True},
    {"district_id": "chhatrapati_sambhajinagar", "state_id": "maharashtra", "district_name": "Chhatrapati Sambhajinagar", "latitude": 19.8762, "longitude": 75.3433, "active": True},
    # Gujarat
    {"district_id": "ahmedabad", "state_id": "gujarat", "district_name": "Ahmedabad", "latitude": 23.0225, "longitude": 72.5714, "active": True},
    {"district_id": "surat", "state_id": "gujarat", "district_name": "Surat", "latitude": 21.1702, "longitude": 72.8311, "active": True},
    {"district_id": "rajkot", "state_id": "gujarat", "district_name": "Rajkot", "latitude": 22.3039, "longitude": 70.8022, "active": True},
    {"district_id": "vadodara", "state_id": "gujarat", "district_name": "Vadodara", "latitude": 22.3072, "longitude": 73.1812, "active": True},
    {"district_id": "junagadh", "state_id": "gujarat", "district_name": "Junagadh", "latitude": 21.5222, "longitude": 70.4579, "active": True},
    {"district_id": "mehsana", "state_id": "gujarat", "district_name": "Mehsana", "latitude": 23.5880, "longitude": 72.3693, "active": True},
    # Rajasthan
    {"district_id": "jaipur", "state_id": "rajasthan", "district_name": "Jaipur", "latitude": 26.9124, "longitude": 75.7873, "active": True},
    {"district_id": "jodhpur", "state_id": "rajasthan", "district_name": "Jodhpur", "latitude": 26.2389, "longitude": 73.0243, "active": True},
    {"district_id": "kota", "state_id": "rajasthan", "district_name": "Kota", "latitude": 25.1800, "longitude": 75.8300, "active": True},
    {"district_id": "bundi", "state_id": "rajasthan", "district_name": "Bundi", "latitude": 25.4375, "longitude": 75.6463, "active": True},
    {"district_id": "baran", "state_id": "rajasthan", "district_name": "Baran", "latitude": 25.0946, "longitude": 76.5094, "active": True},
    {"district_id": "alwar", "state_id": "rajasthan", "district_name": "Alwar", "latitude": 27.5530, "longitude": 76.6346, "active": True},
    {"district_id": "sikar", "state_id": "rajasthan", "district_name": "Sikar", "latitude": 27.6094, "longitude": 75.1398, "active": True},
    {"district_id": "bikaner", "state_id": "rajasthan", "district_name": "Bikaner", "latitude": 28.0229, "longitude": 73.3119, "active": True},
    *EXPANDED_VERIFIED_DISTRICTS,
]

COMMODITIES: List[Dict[str, Any]] = [
    {
        "commodity_id": "onion",
        "commodity_name": "Onion",
        "commodity_category": "Vegetable",
        "perishability_class": "MODERATELY_PERISHABLE",
        "legacy_crop_group": "PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
    {
        "commodity_id": "tomato",
        "commodity_name": "Tomato",
        "commodity_category": "Vegetable",
        "perishability_class": "HIGHLY_PERISHABLE",
        "legacy_crop_group": "PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
    {
        "commodity_id": "potato",
        "commodity_name": "Potato",
        "commodity_category": "Vegetable",
        "perishability_class": "MODERATELY_PERISHABLE",
        "legacy_crop_group": "PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
    {
        "commodity_id": "wheat",
        "commodity_name": "Wheat",
        "commodity_category": "Cereal",
        "perishability_class": "NON_PERISHABLE",
        "legacy_crop_group": "NON_PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
    {
        "commodity_id": "soybean",
        "commodity_name": "Soybean",
        "commodity_category": "Oilseed",
        "perishability_class": "NON_PERISHABLE",
        "legacy_crop_group": "NON_PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
    {
        "commodity_id": "mustard",
        "commodity_name": "Mustard",
        "commodity_category": "Oilseed",
        "perishability_class": "NON_PERISHABLE",
        "legacy_crop_group": "NON_PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
    {
        "commodity_id": "cotton",
        "commodity_name": "Cotton",
        "commodity_category": "Fiber",
        "perishability_class": "NON_PERISHABLE",
        "legacy_crop_group": "NON_PERISHABLE",
        "unit": "quintal",
        "active": True,
    },
]

MANDIS: List[Dict[str, Any]] = [
    # Maharashtra - Pune Region
    {"mandi_id": "mandi_pune_gultekdi", "mandi_name": "APMC Pune (Gultekdi)", "state_id": "maharashtra", "district_id": "pune", "latitude": 18.4975, "longitude": 73.8644, "active": True},
    {"mandi_id": "mandi_pune_pimpri", "mandi_name": "APMC Pimpri Sub-Market, Pune", "state_id": "maharashtra", "district_id": "pune", "latitude": 18.6239, "longitude": 73.8005, "active": True},
    {"mandi_id": "mandi_pune_moshi", "mandi_name": "APMC Moshi Sub-Market, Pune", "state_id": "maharashtra", "district_id": "pune", "latitude": 18.6626, "longitude": 73.8467, "active": True},
    {"mandi_id": "mandi_pune_chakan", "mandi_name": "APMC Chakan (Khed)", "state_id": "maharashtra", "district_id": "pune", "latitude": 18.7562, "longitude": 73.8596, "active": True},
    {"mandi_id": "mandi_pune_shirur", "mandi_name": "APMC Shirur", "state_id": "maharashtra", "district_id": "pune", "latitude": 18.8277, "longitude": 74.3779, "active": True},
    {"mandi_id": "mandi_pune_junnar", "mandi_name": "APMC Narayangaon (Junnar)", "state_id": "maharashtra", "district_id": "pune", "latitude": 19.1200, "longitude": 73.9700, "active": True},
    {"mandi_id": "mandi_pune_baramati", "mandi_name": "APMC Baramati", "state_id": "maharashtra", "district_id": "pune", "latitude": 18.1517, "longitude": 74.5772, "active": True},
    
    # Maharashtra - Ahmednagar & Nashik (cross-boundary eligible from Pune)
    {"mandi_id": "mandi_ahmednagar", "mandi_name": "APMC Ahmednagar", "state_id": "maharashtra", "district_id": "ahmednagar", "latitude": 19.0952, "longitude": 74.7496, "active": True},
    {"mandi_id": "mandi_shrigonda", "mandi_name": "APMC Shrigonda", "state_id": "maharashtra", "district_id": "ahmednagar", "latitude": 18.6167, "longitude": 74.6833, "active": True},
    {"mandi_id": "mandi_nashik_lasalgaon", "mandi_name": "APMC Lasalgaon (Asia's Largest Onion Market)", "state_id": "maharashtra", "district_id": "nashik", "latitude": 20.1477, "longitude": 74.2289, "active": True},
    {"mandi_id": "mandi_nashik_pimpalgaon", "mandi_name": "APMC Pimpalgaon Baswant", "state_id": "maharashtra", "district_id": "nashik", "latitude": 20.1700, "longitude": 73.9800, "active": True},
    {"mandi_id": "mandi_solapur", "mandi_name": "APMC Solapur", "state_id": "maharashtra", "district_id": "solapur", "latitude": 17.6599, "longitude": 75.9064, "active": True},
    {"mandi_id": "mandi_nagpur", "mandi_name": "APMC Nagpur (Kalamna)", "state_id": "maharashtra", "district_id": "nagpur", "latitude": 21.1458, "longitude": 79.0882, "active": True},
    {"mandi_id": "mandi_kolhapur", "mandi_name": "APMC Kolhapur", "state_id": "maharashtra", "district_id": "kolhapur", "latitude": 16.7050, "longitude": 74.2433, "active": True},
    {"mandi_id": "mandi_csn", "mandi_name": "APMC Chhatrapati Sambhajinagar", "state_id": "maharashtra", "district_id": "chhatrapati_sambhajinagar", "latitude": 19.8762, "longitude": 75.3433, "active": True},

    # Gujarat
    {"mandi_id": "mandi_ahmedabad_jamalpur", "mandi_name": "APMC Ahmedabad (Jamalpur)", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 23.0120, "longitude": 72.5782, "active": True},
    {"mandi_id": "mandi_ahmedabad_vasana", "mandi_name": "APMC Ahmedabad (Chimanbhai Patel Market, Vasana)", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 23.0035, "longitude": 72.5458, "active": True},
    {"mandi_id": "mandi_viramgam", "mandi_name": "APMC Viramgam", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 23.1256, "longitude": 72.0501, "active": True},
    {"mandi_id": "mandi_dhandhuka", "mandi_name": "APMC Dhandhuka", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 22.3819, "longitude": 71.9866, "active": True},
    {"mandi_id": "mandi_bavla", "mandi_name": "APMC Bavla", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 22.8335, "longitude": 72.3643, "active": True},
    {"mandi_id": "mandi_dholka", "mandi_name": "APMC Dholka", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 22.7273, "longitude": 72.4413, "active": True},
    {"mandi_id": "mandi_sanand", "mandi_name": "APMC Sanand", "state_id": "gujarat", "district_id": "ahmedabad", "latitude": 22.9800, "longitude": 72.3800, "active": True},
    {"mandi_id": "mandi_kadi", "mandi_name": "APMC Kadi", "state_id": "gujarat", "district_id": "mehsana", "latitude": 23.2991, "longitude": 72.3336, "active": True},
    {"mandi_id": "mandi_kadi_cotton_yard", "mandi_name": "APMC Kadi (Cotton Yard)", "state_id": "gujarat", "district_id": "mehsana", "latitude": 23.3009, "longitude": 72.3322, "active": True},
    {"mandi_id": "mandi_surat", "mandi_name": "APMC Surat", "state_id": "gujarat", "district_id": "surat", "latitude": 21.1702, "longitude": 72.8311, "active": True},
    {"mandi_id": "mandi_rajkot", "mandi_name": "APMC Rajkot (Bedi)", "state_id": "gujarat", "district_id": "rajkot", "latitude": 22.3039, "longitude": 70.8022, "active": True},
    {"mandi_id": "mandi_gondal", "mandi_name": "APMC Gondal", "state_id": "gujarat", "district_id": "rajkot", "latitude": 21.9619, "longitude": 70.7963, "active": True},
    {"mandi_id": "mandi_jetpur", "mandi_name": "APMC Jetpur (Rajkot)", "state_id": "gujarat", "district_id": "rajkot", "latitude": 21.7542, "longitude": 70.6222, "active": True},
    {"mandi_id": "mandi_jasdan", "mandi_name": "APMC Jasdan", "state_id": "gujarat", "district_id": "rajkot", "latitude": 22.0300, "longitude": 71.2000, "active": True},
    {"mandi_id": "mandi_dhoraji", "mandi_name": "APMC Dhoraji", "state_id": "gujarat", "district_id": "rajkot", "latitude": 21.7337, "longitude": 70.4499, "active": True},
    {"mandi_id": "mandi_unjha", "mandi_name": "APMC Unjha", "state_id": "gujarat", "district_id": "mehsana", "latitude": 23.8039, "longitude": 72.3944, "active": True},
    {"mandi_id": "mandi_vadodara", "mandi_name": "APMC Vadodara", "state_id": "gujarat", "district_id": "vadodara", "latitude": 22.3072, "longitude": 73.1812, "active": True},
    {"mandi_id": "mandi_junagadh", "mandi_name": "APMC Junagadh", "state_id": "gujarat", "district_id": "junagadh", "latitude": 21.5222, "longitude": 70.4579, "active": True},

    # Rajasthan
    {"mandi_id": "mandi_jaipur_muhana", "mandi_name": "APMC Jaipur (Muhana Mandi)", "state_id": "rajasthan", "district_id": "jaipur", "latitude": 26.8012, "longitude": 75.7601, "active": True},
    {"mandi_id": "mandi_jaipur_chomu", "mandi_name": "APMC Chomu", "state_id": "rajasthan", "district_id": "jaipur", "latitude": 27.1706, "longitude": 75.7228, "active": True},
    {"mandi_id": "mandi_alwar", "mandi_name": "APMC Alwar", "state_id": "rajasthan", "district_id": "alwar", "latitude": 27.5530, "longitude": 76.6346, "active": True},
    {"mandi_id": "mandi_kota_bhamashah", "mandi_name": "APMC Kota (Bhamashah)", "state_id": "rajasthan", "district_id": "kota", "latitude": 25.1767, "longitude": 75.8648, "active": True},
    {"mandi_id": "mandi_ramganjmandi", "mandi_name": "APMC Ramganjmandi", "state_id": "rajasthan", "district_id": "kota", "latitude": 24.6472, "longitude": 75.9444, "active": True},
    {"mandi_id": "mandi_bundi", "mandi_name": "APMC Bundi", "state_id": "rajasthan", "district_id": "bundi", "latitude": 25.4375, "longitude": 75.6463, "active": True},
    {"mandi_id": "mandi_keshoraipatan", "mandi_name": "APMC Keshoraipatan", "state_id": "rajasthan", "district_id": "bundi", "latitude": 25.2915, "longitude": 75.9400, "active": True},
    {"mandi_id": "mandi_dei", "mandi_name": "APMC Dei", "state_id": "rajasthan", "district_id": "bundi", "latitude": 25.6782, "longitude": 75.9289, "active": True},
    {"mandi_id": "mandi_baran", "mandi_name": "APMC Baran", "state_id": "rajasthan", "district_id": "baran", "latitude": 25.0946, "longitude": 76.5094, "active": True},
    {"mandi_id": "mandi_atru", "mandi_name": "APMC Atru", "state_id": "rajasthan", "district_id": "baran", "latitude": 24.8756, "longitude": 76.6611, "active": True},
    {"mandi_id": "mandi_jodhpur", "mandi_name": "APMC Jodhpur (Bhagat Ki Kothi)", "state_id": "rajasthan", "district_id": "jodhpur", "latitude": 26.2500, "longitude": 73.0200, "active": True},
    {"mandi_id": "mandi_sikar", "mandi_name": "APMC Sikar", "state_id": "rajasthan", "district_id": "sikar", "latitude": 27.6094, "longitude": 75.1398, "active": True},
    {"mandi_id": "mandi_bikaner", "mandi_name": "APMC Bikaner", "state_id": "rajasthan", "district_id": "bikaner", "latitude": 28.0229, "longitude": 73.3119, "active": True},
    *EXPANDED_VERIFIED_MANDIS,
]


def seed_database(target_engine: Optional[Engine] = None):
    """Seed catalog, availability, legacy baselines, and demo weather idempotently using bulk lookups."""
    init_db(target_engine=target_engine)
    db = (
        sessionmaker(autocommit=False, autoflush=False, bind=target_engine)()
        if target_engine is not None
        else SessionLocal()
    )
    try:
        # 1. Seed States
        existing_state_ids = {row[0] for row in db.query(StateModel.state_id).all()}
        new_states = [
            StateModel(**state_data)
            for state_data in STATES
            if state_data["state_id"] not in existing_state_ids
        ]
        if new_states:
            db.add_all(new_states)

        # 2. Seed Districts (update coordinates non-destructively when changed)
        existing_districts = {d.district_id: d for d in db.query(DistrictModel).all()}
        new_districts = []
        for dist_data in DISTRICTS:
            existing = existing_districts.get(dist_data["district_id"])
            if existing is None:
                new_districts.append(DistrictModel(**dist_data))
            else:
                new_lat = dist_data.get("latitude")
                new_lon = dist_data.get("longitude")
                if existing.latitude != new_lat or existing.longitude != new_lon:
                    existing.latitude = new_lat
                    existing.longitude = new_lon
        if new_districts:
            db.add_all(new_districts)

        # 3. Seed Commodities
        existing_comm_ids = {row[0] for row in db.query(CommodityModel.commodity_id).all()}
        new_commodities = [
            CommodityModel(**comm_data)
            for comm_data in COMMODITIES
            if comm_data["commodity_id"] not in existing_comm_ids
        ]
        if new_commodities:
            db.add_all(new_commodities)

        # 4. Seed Mandis
        existing_mandi_ids = {row[0] for row in db.query(MandiModel.mandi_id).all()}
        new_mandis = [
            MandiModel(**mandi_data)
            for mandi_data in MANDIS
            if mandi_data["mandi_id"] not in existing_mandi_ids
        ]
        if new_mandis:
            db.add_all(new_mandis)

        db.commit()

        # 5. Seed Mandi Commodities Availability
        live_pilot_only_mandis = {"mandi_pune_pimpri", "mandi_pune_moshi"}
        live_pilot_commodities = {"onion", "tomato"}
        yard_restricted_commodities = {
            "mandi_ahmedabad_vasana": {"onion", "tomato", "potato"},
            "mandi_kadi_cotton_yard": {"cotton"},
        }
        live_catalog_only_mandis = live_pilot_only_mandis | {
            "mandi_ahmedabad_vasana",
            "mandi_viramgam",
            "mandi_dhandhuka",
            "mandi_bavla",
            "mandi_dholka",
            "mandi_sanand",
            "mandi_kadi",
            "mandi_kadi_cotton_yard",
            "mandi_jetpur",
            "mandi_jasdan",
            "mandi_dhoraji",
            "mandi_vadodara",
            "mandi_junagadh",
            "mandi_ramganjmandi",
            "mandi_bundi",
            "mandi_keshoraipatan",
            "mandi_dei",
            "mandi_baran",
            "mandi_atru",
            "mandi_sikar",
            "mandi_bikaner",
            "mandi_nagpur",
            "mandi_kolhapur",
            "mandi_csn",
        } | set(EXPANDED_LIVE_ONLY_MANDI_IDS)

        existing_mc_pairs = {
            (row[0], row[1])
            for row in db.query(MandiCommodityModel.mandi_id, MandiCommodityModel.commodity_id).all()
        }
        new_mc = []
        for mandi in MANDIS:
            allowed_for_yard = yard_restricted_commodities.get(mandi["mandi_id"])
            for comm in COMMODITIES:
                if mandi["mandi_id"] in live_pilot_only_mandis and comm["commodity_id"] not in live_pilot_commodities:
                    continue
                if allowed_for_yard is not None and comm["commodity_id"] not in allowed_for_yard:
                    continue
                pair = (mandi["mandi_id"], comm["commodity_id"])
                if pair not in existing_mc_pairs:
                    existing_mc_pairs.add(pair)
                    new_mc.append(
                        MandiCommodityModel(
                            mandi_id=mandi["mandi_id"],
                            commodity_id=comm["commodity_id"],
                            active=True,
                            source_classification="REAL",
                        )
                    )
        if new_mc:
            db.add_all(new_mc)

        # 6. Seed Baseline Prices ONLY for legacy demo-compatible mandis (never overwrite REAL quotes)
        price_bases = {
            "onion": {"min": 2100.0, "modal": 2350.0, "max": 2550.0},
            "tomato": {"min": 1700.0, "modal": 1950.0, "max": 2200.0},
            "potato": {"min": 1400.0, "modal": 1600.0, "max": 1800.0},
            "wheat": {"min": 2350.0, "modal": 2480.0, "max": 2650.0},
            "soybean": {"min": 4400.0, "modal": 4650.0, "max": 4900.0},
            "mustard": {"min": 5200.0, "modal": 5450.0, "max": 5700.0},
            "cotton": {"min": 6800.0, "modal": 7100.0, "max": 7450.0},
        }
        existing_price_pairs = {
            (row[0], row[1])
            for row in db.query(MandiPriceModel.mandi_id, MandiPriceModel.commodity_id).all()
        }
        new_prices = []
        for mandi in MANDIS:
            if mandi["mandi_id"] in live_catalog_only_mandis:
                continue
            for comm_id, price_info in price_bases.items():
                pair = (mandi["mandi_id"], comm_id)
                if pair not in existing_price_pairs:
                    existing_price_pairs.add(pair)
                    offset = (hash(mandi["mandi_id"]) % 15) * 10
                    new_prices.append(
                        MandiPriceModel(
                            mandi_id=mandi["mandi_id"],
                            commodity_id=comm_id,
                            price_date="2026-08-21",
                            min_price=price_info["min"] + offset,
                            modal_price=price_info["modal"] + offset,
                            max_price=price_info["max"] + offset,
                            source_classification="SEEDED",
                            unit="INR/quintal",
                            source="SEEDED",
                            variety="",
                            grade="",
                        )
                    )
        if new_prices:
            db.add_all(new_prices)

        # 7. Seed Synthetic Buyers (Judge Proof demo requirement)
        existing_buyer_pairs = {
            (row[0], row[1])
            for row in db.query(BuyerModel.mandi_id, BuyerModel.commodity_id).all()
        }
        new_buyers = []
        for mandi in MANDIS:
            for comm in COMMODITIES:
                pair = (mandi["mandi_id"], comm["commodity_id"])
                if pair not in existing_buyer_pairs:
                    existing_buyer_pairs.add(pair)
                    num_buyers = 3 + (hash(mandi["mandi_id"] + comm["commodity_id"]) % 3)
                    for b_idx in range(num_buyers):
                        new_buyers.append(
                            BuyerModel(
                                buyer_type="Wholesale Trader" if b_idx % 2 == 0 else "Institutional Aggregator",
                                commodity_id=comm["commodity_id"],
                                mandi_id=mandi["mandi_id"],
                                active=True,
                                demand_level="HIGH" if b_idx == 0 else "MEDIUM",
                                offer_strength=65.0 + (b_idx * 8.0) % 30.0,
                                reliability_score=75.0 + (b_idx * 5.0) % 20.0,
                                data_classification="SYNTHETIC",
                            )
                        )
        if new_buyers:
            db.add_all(new_buyers)

        # 8. Seed Demo Weather Scenario for Deterministic Judge Verification
        existing_weather = db.query(WeatherEventModel).filter_by(event_id="demo_pune_rain_event").first()
        if not existing_weather:
            db.add(WeatherEventModel(
                event_id="demo_pune_rain_event",
                state_id="maharashtra",
                district_id="pune",
                latitude=18.52,
                longitude=73.85,
                event_type="HEAVY_RAIN_AND_WATERLOGGING",
                severity="HIGH",
                event_date="2026-08-21",
                classification="SEEDED",
                source_label="Deterministic seeded severe weather scenario for judge demo",
                active=True,
            ))

        db.commit()
    finally:
        db.close()
