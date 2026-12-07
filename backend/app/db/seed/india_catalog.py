"""
Data-driven India State, District, and Verified AGMARKNET Mandi Catalog.

Design principles:
1. Never invent reporting mandis or pretend every Indian city/state is mapped or reports to AGMARKNET.
2. Separate states/districts with verified AGMARKNET market mappings & coordinates
   (`VERIFIED_MANDI_CATALOG`) from states/UTs not yet mapped in our catalog (`NOT_MAPPED_IN_CATALOG`).
3. Preserve exact legacy/showcase IDs for Maharashtra, Gujarat, and Rajasthan.
4. Keep newly mapped nationwide hubs strictly live-data-only (no seeded prices).
"""
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, List, Optional, Tuple


COVERAGE_VERIFIED = "VERIFIED_MANDI_CATALOG"
COVERAGE_UNMAPPED = "NOT_MAPPED_IN_CATALOG"


@dataclass(frozen=True)
class StateCatalogEntry:
    state_id: str
    state_name: str
    agmarknet_name: str
    verified_mandi_coverage: bool
    coverage_note: str


# Official 28 States + 8 Union Territories of India.
# Only states with verified APMC mappings and coordinates in DISTRICTS/MANDIS
# carry verified_mandi_coverage=True.
INDIA_STATES_CATALOG: List[StateCatalogEntry] = [
    # Verified states (legacy 3-state showcase first, followed by major expanded agricultural belts)
    StateCatalogEntry(
        state_id="maharashtra",
        state_name="Maharashtra",
        agmarknet_name="Maharashtra",
        verified_mandi_coverage=True,
        coverage_note="Verified APMC catalog (Pune, Nashik, Ahmednagar, Solapur, Nagpur, Kolhapur, Chhatrapati Sambhajinagar).",
    ),
    StateCatalogEntry(
        state_id="gujarat",
        state_name="Gujarat",
        agmarknet_name="Gujarat",
        verified_mandi_coverage=True,
        coverage_note="Verified APMC catalog (Ahmedabad, Mehsana, Rajkot, Surat, Vadodara, Junagadh).",
    ),
    StateCatalogEntry(
        state_id="rajasthan",
        state_name="Rajasthan",
        agmarknet_name="Rajasthan",
        verified_mandi_coverage=True,
        coverage_note="Verified APMC catalog (Kota, Bundi, Baran, Jaipur, Alwar, Jodhpur, Sikar, Bikaner).",
    ),
    StateCatalogEntry(
        state_id="madhya_pradesh",
        state_name="Madhya Pradesh",
        agmarknet_name="Madhya Pradesh",
        verified_mandi_coverage=True,
        coverage_note="Verified Malwa APMC catalog (Indore, Ujjain, Badnagar, Dewas). Live quotes depend on daily AGMARKNET arrivals.",
    ),
    StateCatalogEntry(
        state_id="punjab",
        state_name="Punjab",
        agmarknet_name="Punjab",
        verified_mandi_coverage=True,
        coverage_note="Verified Ludhiana belt APMC catalog (Ludhiana, Khanna, Jagraon, Samrala). Live quotes depend on daily AGMARKNET arrivals.",
    ),
    StateCatalogEntry(
        state_id="haryana",
        state_name="Haryana",
        agmarknet_name="Haryana",
        verified_mandi_coverage=True,
        coverage_note="Verified Haryana APMC catalog (Karnal, Gharaunda, Sirsa). Live quotes depend on daily AGMARKNET arrivals.",
    ),
    StateCatalogEntry(
        state_id="uttar_pradesh",
        state_name="Uttar Pradesh",
        agmarknet_name="Uttar Pradesh",
        verified_mandi_coverage=True,
        coverage_note="Verified Uttar Pradesh APMC catalog (Agra, Khairagarh, Kanpur Grain, Lucknow). Live quotes depend on daily AGMARKNET arrivals.",
    ),
    StateCatalogEntry(
        state_id="karnataka",
        state_name="Karnataka",
        agmarknet_name="Karnataka",
        verified_mandi_coverage=True,
        coverage_note="Verified Karnataka APMC catalog (Bengaluru Yeshwanthpur, Hubballi Amaragol, Belagavi, Gadag, Kolar).",
    ),
    StateCatalogEntry(
        state_id="telangana",
        state_name="Telangana",
        agmarknet_name="Telangana",
        verified_mandi_coverage=True,
        coverage_note="Verified Telangana APMC catalog (Warangal Enumamula, Khammam).",
    ),
    StateCatalogEntry(
        state_id="andhra_pradesh",
        state_name="Andhra Pradesh",
        agmarknet_name="Andhra Pradesh",
        verified_mandi_coverage=True,
        coverage_note="Verified Andhra Pradesh APMC catalog (Kurnool, Guntur).",
    ),
    # Unmapped States & Union Territories — explicitly marked NOT_MAPPED_IN_CATALOG
    # (upstream AGMARKNET may still report here, but FasalDisha has not added verified mandi mappings/coordinates yet)
    StateCatalogEntry("andaman_and_nicobar_islands", "Andaman and Nicobar Islands", "Andaman and Nicobar", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("arunachal_pradesh", "Arunachal Pradesh", "Arunachal Pradesh", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("assam", "Assam", "Assam", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("bihar", "Bihar", "Bihar", False, "Not yet mapped in FasalDisha catalog (upstream AGMARKNET reporting in Bihar is also sparse since APMC repeal)."),
    StateCatalogEntry("chandigarh", "Chandigarh", "Chandigarh", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("chhattisgarh", "Chhattisgarh", "Chattisgarh", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("dadra_nagar_haveli_daman_diu", "Dadra and Nagar Haveli and Daman and Diu", "Dadra and Nagar Haveli", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("delhi", "Delhi", "NCT of Delhi", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("goa", "Goa", "Goa", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("himachal_pradesh", "Himachal Pradesh", "Himachal Pradesh", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("jammu_and_kashmir", "Jammu and Kashmir", "Jammu and Kashmir", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("jharkhand", "Jharkhand", "Jharkhand", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("kerala", "Kerala", "Kerala", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("ladakh", "Ladakh", "Ladakh", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("lakshadweep", "Lakshadweep", "Lakshadweep", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("manipur", "Manipur", "Manipur", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("meghalaya", "Meghalaya", "Meghalaya", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("mizoram", "Mizoram", "Mizoram", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("nagaland", "Nagaland", "Nagaland", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("odisha", "Odisha", "Odisha", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("puducherry", "Puducherry", "Pondicherry", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("sikkim", "Sikkim", "Sikkim", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("tamil_nadu", "Tamil Nadu", "Tamil Nadu", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("tripura", "Tripura", "Tripura", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("uttarakhand", "Uttarakhand", "Uttrakhand", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
    StateCatalogEntry("west_bengal", "West Bengal", "West Bengal", False, "Not yet mapped in FasalDisha catalog; verified mandi names and coordinates have not been added."),
]

STATE_CATALOG_BY_ID: Dict[str, StateCatalogEntry] = {
    entry.state_id: entry for entry in INDIA_STATES_CATALOG
}

EXPANDED_VERIFIED_DISTRICTS: List[Dict[str, Any]] = [
    # Madhya Pradesh
    {"district_id": "indore", "state_id": "madhya_pradesh", "district_name": "Indore", "latitude": 22.7196, "longitude": 75.8577, "active": True},
    {"district_id": "ujjain", "state_id": "madhya_pradesh", "district_name": "Ujjain", "latitude": 23.1824, "longitude": 75.7764, "active": True},
    {"district_id": "dewas", "state_id": "madhya_pradesh", "district_name": "Dewas", "latitude": 22.9659, "longitude": 76.0553, "active": True},
    # Punjab
    {"district_id": "ludhiana", "state_id": "punjab", "district_name": "Ludhiana", "latitude": 30.9090, "longitude": 75.8516, "active": True},
    # Haryana
    {"district_id": "karnal", "state_id": "haryana", "district_name": "Karnal", "latitude": 29.6920, "longitude": 76.9845, "active": True},
    {"district_id": "sirsa", "state_id": "haryana", "district_name": "Sirsa", "latitude": 29.5349, "longitude": 75.0290, "active": True},
    # Uttar Pradesh
    {"district_id": "agra", "state_id": "uttar_pradesh", "district_name": "Agra", "latitude": 27.1833, "longitude": 78.0167, "active": True},
    {"district_id": "kanpur", "state_id": "uttar_pradesh", "district_name": "Kanpur", "latitude": 26.4652, "longitude": 80.3498, "active": True},
    {"district_id": "lucknow", "state_id": "uttar_pradesh", "district_name": "Lucknow", "latitude": 26.8467, "longitude": 80.9462, "active": True},
    # Karnataka
    {"district_id": "bengaluru", "state_id": "karnataka", "district_name": "Bengaluru", "latitude": 13.0285, "longitude": 77.5462, "active": True},
    {"district_id": "dharwad", "state_id": "karnataka", "district_name": "Dharwad", "latitude": 15.4589, "longitude": 75.0078, "active": True},
    {"district_id": "belagavi", "state_id": "karnataka", "district_name": "Belagavi", "latitude": 15.8521, "longitude": 74.5045, "active": True},
    {"district_id": "gadag", "state_id": "karnataka", "district_name": "Gadag", "latitude": 15.4288, "longitude": 75.6313, "active": True},
    {"district_id": "kolar", "state_id": "karnataka", "district_name": "Kolar", "latitude": 13.1377, "longitude": 78.1300, "active": True},
    # Telangana
    {"district_id": "warangal", "state_id": "telangana", "district_name": "Warangal", "latitude": 17.9784, "longitude": 79.6002, "active": True},
    {"district_id": "khammam", "state_id": "telangana", "district_name": "Khammam", "latitude": 17.2473, "longitude": 80.1514, "active": True},
    # Andhra Pradesh
    {"district_id": "kurnool", "state_id": "andhra_pradesh", "district_name": "Kurnool", "latitude": 15.8281, "longitude": 78.0373, "active": True},
    {"district_id": "guntur", "state_id": "andhra_pradesh", "district_name": "Guntur", "latitude": 16.3067, "longitude": 80.4365, "active": True},
]

EXPANDED_VERIFIED_MANDIS: List[Dict[str, Any]] = [
    # Madhya Pradesh (Malwa cluster)
    {"mandi_id": "mandi_indore_apmc", "mandi_name": "APMC Indore", "state_id": "madhya_pradesh", "district_id": "indore", "latitude": 22.7196, "longitude": 75.8577, "active": True},
    {"mandi_id": "mandi_ujjain_apmc", "mandi_name": "APMC Ujjain", "state_id": "madhya_pradesh", "district_id": "ujjain", "latitude": 23.1824, "longitude": 75.7764, "active": True},
    {"mandi_id": "mandi_badnagar", "mandi_name": "APMC Badnagar", "state_id": "madhya_pradesh", "district_id": "ujjain", "latitude": 23.0519, "longitude": 75.3778, "active": True},
    {"mandi_id": "mandi_dewas_apmc", "mandi_name": "APMC Dewas", "state_id": "madhya_pradesh", "district_id": "dewas", "latitude": 22.9659, "longitude": 76.0553, "active": True},
    # Punjab (Ludhiana grain/vegetable belt)
    {"mandi_id": "mandi_ludhiana", "mandi_name": "APMC Ludhiana", "state_id": "punjab", "district_id": "ludhiana", "latitude": 30.9090, "longitude": 75.8516, "active": True},
    {"mandi_id": "mandi_khanna", "mandi_name": "APMC Khanna", "state_id": "punjab", "district_id": "ludhiana", "latitude": 30.7055, "longitude": 76.2220, "active": True},
    {"mandi_id": "mandi_jagraon", "mandi_name": "APMC Jagraon", "state_id": "punjab", "district_id": "ludhiana", "latitude": 30.7878, "longitude": 75.4739, "active": True},
    {"mandi_id": "mandi_samrala", "mandi_name": "APMC Samrala", "state_id": "punjab", "district_id": "ludhiana", "latitude": 30.8369, "longitude": 76.1914, "active": True},
    # Haryana
    {"mandi_id": "mandi_karnal", "mandi_name": "New Grain Market, Karnal (APMC)", "state_id": "haryana", "district_id": "karnal", "latitude": 29.6920, "longitude": 76.9845, "active": True},
    {"mandi_id": "mandi_gharaunda", "mandi_name": "APMC Gharaunda", "state_id": "haryana", "district_id": "karnal", "latitude": 29.5398, "longitude": 76.9653, "active": True},
    {"mandi_id": "mandi_sirsa", "mandi_name": "APMC Sirsa", "state_id": "haryana", "district_id": "sirsa", "latitude": 29.5349, "longitude": 75.0290, "active": True},
    # Uttar Pradesh
    {"mandi_id": "mandi_agra", "mandi_name": "APMC Agra", "state_id": "uttar_pradesh", "district_id": "agra", "latitude": 27.1833, "longitude": 78.0167, "active": True},
    {"mandi_id": "mandi_khairagarh_agra", "mandi_name": "APMC Khairagarh (Agra)", "state_id": "uttar_pradesh", "district_id": "agra", "latitude": 26.9330, "longitude": 77.8170, "active": True},
    {"mandi_id": "mandi_kanpur_grain", "mandi_name": "APMC Kanpur (Grain)", "state_id": "uttar_pradesh", "district_id": "kanpur", "latitude": 26.4652, "longitude": 80.3498, "active": True},
    {"mandi_id": "mandi_lucknow", "mandi_name": "APMC Lucknow", "state_id": "uttar_pradesh", "district_id": "lucknow", "latitude": 26.8467, "longitude": 80.9462, "active": True},
    # Karnataka
    {"mandi_id": "mandi_yeshwanthpur", "mandi_name": "RMC Yard Yeshwanthpur (Bengaluru)", "state_id": "karnataka", "district_id": "bengaluru", "latitude": 13.0285, "longitude": 77.5462, "active": True},
    {"mandi_id": "mandi_hubli_amaragol", "mandi_name": "APMC Hubballi (Amaragol)", "state_id": "karnataka", "district_id": "dharwad", "latitude": 15.4006, "longitude": 75.0837, "active": True},
    {"mandi_id": "mandi_belgaum", "mandi_name": "APMC Belagavi (Belgaum)", "state_id": "karnataka", "district_id": "belagavi", "latitude": 15.8521, "longitude": 74.5045, "active": True},
    {"mandi_id": "mandi_gadag", "mandi_name": "APMC Gadag", "state_id": "karnataka", "district_id": "gadag", "latitude": 15.4288, "longitude": 75.6313, "active": True},
    {"mandi_id": "mandi_kolar", "mandi_name": "APMC Kolar", "state_id": "karnataka", "district_id": "kolar", "latitude": 13.1377, "longitude": 78.1300, "active": True},
    # Telangana
    {"mandi_id": "mandi_warangal", "mandi_name": "APMC Warangal (Enumamula)", "state_id": "telangana", "district_id": "warangal", "latitude": 17.9784, "longitude": 79.6002, "active": True},
    {"mandi_id": "mandi_khammam", "mandi_name": "APMC Khammam", "state_id": "telangana", "district_id": "khammam", "latitude": 17.2473, "longitude": 80.1514, "active": True},
    # Andhra Pradesh
    {"mandi_id": "mandi_kurnool", "mandi_name": "APMC Kurnool", "state_id": "andhra_pradesh", "district_id": "kurnool", "latitude": 15.8281, "longitude": 78.0373, "active": True},
    {"mandi_id": "mandi_guntur", "mandi_name": "APMC Guntur", "state_id": "andhra_pradesh", "district_id": "guntur", "latitude": 16.3067, "longitude": 80.4365, "active": True},
]

EXPANDED_LIVE_ONLY_MANDI_IDS: FrozenSet[str] = frozenset(
    m["mandi_id"] for m in EXPANDED_VERIFIED_MANDIS
)

# Verified (state_filter, district_filter, market_name) aliases -> mandi_id for exact AGMARKNET mapping.
EXPANDED_VERIFIED_MARKET_MAPPINGS: List[Tuple[str, str, str, str]] = [
    # Madhya Pradesh
    ("madhya pradesh", "indore", "indore", "mandi_indore_apmc"),
    ("madhya pradesh", "indore", "indore(f&v)", "mandi_indore_apmc"),
    ("madhya pradesh", "indore", "indore apmc", "mandi_indore_apmc"),
    ("madhya pradesh", "ujjain", "ujjain", "mandi_ujjain_apmc"),
    ("madhya pradesh", "ujjain", "ujjain(f&v)", "mandi_ujjain_apmc"),
    ("madhya pradesh", "ujjain", "ujjain apmc", "mandi_ujjain_apmc"),
    ("madhya pradesh", "ujjain", "badnagar", "mandi_badnagar"),
    ("madhya pradesh", "ujjain", "badnagar apmc", "mandi_badnagar"),
    ("madhya pradesh", "dewas", "dewas", "mandi_dewas_apmc"),
    ("madhya pradesh", "dewas", "dewas(f&v)", "mandi_dewas_apmc"),
    ("madhya pradesh", "dewas", "dewas apmc", "mandi_dewas_apmc"),
    # Punjab
    ("punjab", "ludhiana", "ludhiana", "mandi_ludhiana"),
    ("punjab", "ludhiana", "ludhiana apmc", "mandi_ludhiana"),
    ("punjab", "ludhiana", "khanna", "mandi_khanna"),
    ("punjab", "ludhiana", "khanna apmc", "mandi_khanna"),
    ("punjab", "ludhiana", "jagraon", "mandi_jagraon"),
    ("punjab", "ludhiana", "jagraon apmc", "mandi_jagraon"),
    ("punjab", "ludhiana", "samrala", "mandi_samrala"),
    ("punjab", "ludhiana", "samrala apmc", "mandi_samrala"),
    # Haryana
    ("haryana", "karnal", "karnal", "mandi_karnal"),
    ("haryana", "karnal", "new grain market, karnal", "mandi_karnal"),
    ("haryana", "karnal", "gharaunda", "mandi_gharaunda"),
    ("haryana", "sirsa", "sirsa", "mandi_sirsa"),
    # Uttar Pradesh
    ("uttar pradesh", "agra", "agra", "mandi_agra"),
    ("uttar pradesh", "agra", "khairagarh", "mandi_khairagarh_agra"),
    ("uttar pradesh", "agra", "kheragarh", "mandi_khairagarh_agra"),
    ("uttar pradesh", "kanpur", "kanpur(grain)", "mandi_kanpur_grain"),
    ("uttar pradesh", "kanpur", "kanpur", "mandi_kanpur_grain"),
    ("uttar pradesh", "lucknow", "lucknow", "mandi_lucknow"),
    # Karnataka (handle both Bengaluru/Bangalore and Belagavi/Belgaum district labels)
    ("karnataka", "bangalore", "bangalore", "mandi_yeshwanthpur"),
    ("karnataka", "bangalore", "binny mill(f&v), bangalore", "mandi_yeshwanthpur"),
    ("karnataka", "bangalore", "yeshwanthpur", "mandi_yeshwanthpur"),
    ("karnataka", "bengaluru", "bangalore", "mandi_yeshwanthpur"),
    ("karnataka", "bengaluru", "yeshwanthpur", "mandi_yeshwanthpur"),
    ("karnataka", "dharwad", "hubli(amaragol)", "mandi_hubli_amaragol"),
    ("karnataka", "dharwad", "hubballi", "mandi_hubli_amaragol"),
    ("karnataka", "dharwad", "hubli", "mandi_hubli_amaragol"),
    ("karnataka", "belgaum", "belgaum", "mandi_belgaum"),
    ("karnataka", "belagavi", "belgaum", "mandi_belgaum"),
    ("karnataka", "belagavi", "belagavi", "mandi_belgaum"),
    ("karnataka", "gadag", "gadag", "mandi_gadag"),
    ("karnataka", "kolar", "kolar", "mandi_kolar"),
    # Telangana
    ("telangana", "warangal", "warangal", "mandi_warangal"),
    ("telangana", "warangal", "warangal(enumamula)", "mandi_warangal"),
    ("telangana", "khammam", "khammam", "mandi_khammam"),
    # Andhra Pradesh
    ("andhra pradesh", "kurnool", "kurnool", "mandi_kurnool"),
    ("andhra pradesh", "guntur", "guntur", "mandi_guntur"),
]


def get_state_catalog_entry(state_id: str) -> Optional[StateCatalogEntry]:
    return STATE_CATALOG_BY_ID.get((state_id or "").lower().strip())
