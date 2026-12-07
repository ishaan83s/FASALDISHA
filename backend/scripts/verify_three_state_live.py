"""
Isolated Three-State Live Verification & Audit Capture Tool (Maharashtra, Gujarat, Rajasthan).

Safety & Isolation Rules:
- Uses ONLY an isolated temporary SQLite database (default `/tmp/fasaldisha_three_state_live.db`).
  NEVER touches `backend/fasal_disha.db` or any production database.
- Accepts `AGMARKNET_RELAY_TOKEN` via hidden terminal prompt (`getpass.getpass`) when `--prompt-token`
  is supplied so no secrets ever enter shell history, CLI flags, files, or logs.
- Preserves exact upstream report dates, excludes non-quintal / unmatched / stale anomalies, and
  emits sanitized audit JSON for showcase verification (normal mode `demoMode=false`).
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

backend_dir = Path(__file__).resolve().parents[1]
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import session as db_session_module
from app.db.models import MandiPriceModel
from app.db.seed import seed_data as seed_data_module
from app.schemas.analysis import AnalysisRequest
from app.services import agmarknet_service as ag_mod
from app.services.agmarknet_service import AgmarknetClient, AgmarknetRefreshService
from app.services.analysis_service import AnalysisService


THREE_STATE_CANDIDATE_SCENARIOS: List[Dict[str, Any]] = [
    {
        "label": "Maharashtra — Pune Onion (Normal Mode)",
        "state_id": "maharashtra",
        "district_id": "pune",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "commodity_id": "onion",
        "quantity_quintals": 20.0,
        "radius_km": 100.0,
        "transport_rate": 2.5,
        "other_cost": 0.0,
    },
    {
        "label": "Gujarat — Ahmedabad Cotton (Normal Mode)",
        "state_id": "gujarat",
        "district_id": "ahmedabad",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "commodity_id": "cotton",
        "quantity_quintals": 30.0,
        "radius_km": 100.0,
        "transport_rate": 3.0,
        "other_cost": 25.0,
    },
    {
        "label": "Gujarat — Rajkot Cotton (Saurashtra Reporting Hub)",
        "state_id": "gujarat",
        "district_id": "rajkot",
        "latitude": 22.3039,
        "longitude": 70.8022,
        "commodity_id": "cotton",
        "quantity_quintals": 30.0,
        "radius_km": 100.0,
        "transport_rate": 3.0,
        "other_cost": 25.0,
    },
    {
        "label": "Rajasthan — Kota Wheat (Normal Mode)",
        "state_id": "rajasthan",
        "district_id": "kota",
        "latitude": 25.1800,
        "longitude": 75.8300,
        "commodity_id": "wheat",
        "quantity_quintals": 50.0,
        "radius_km": 100.0,
        "transport_rate": 2.5,
        "other_cost": 0.0,
    },
]


def _sanitize_endpoint_url(raw_url: str) -> str:
    parsed = urlparse(raw_url or "")
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    return "<unconfigured>"


def run_isolated_three_state_verification(
    db_path: str,
    relay_url: str,
    relay_token: str,
    capture_json_path: Optional[str] = None,
) -> Dict[str, Any]:
    db_file = Path(db_path)
    if db_file.exists():
        db_file.unlink()

    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    # Isolate ORM session factories onto temp DB without altering workspace default DB
    db_session_module.engine = engine
    db_session_module.SessionLocal = SessionLocal
    seed_data_module.SessionLocal = SessionLocal
    ag_mod.SessionLocal = SessionLocal
    ag_mod.settings.AGMARKNET_RELAY_URL = relay_url
    ag_mod.settings.AGMARKNET_RELAY_TOKEN = relay_token

    seed_data_module.seed_database()

    refresh_outcomes: List[Dict[str, Any]] = []
    if capture_json_path:
        with open(capture_json_path, "r", encoding="utf-8") as f:
            captured_rows = json.load(f)
        if not isinstance(captured_rows, list):
            raise ValueError("Captured JSON file must contain a top-level list of AGMARKNET records.")
        with SessionLocal() as db:
            from datetime import datetime, timezone

            fetched_at = datetime.now(timezone.utc)
            quotes, skip_reasons, unmapped = AgmarknetRefreshService.validate_and_normalize_records(
                raw_records=captured_rows,
                target_commodity_ids=("onion", "tomato", "cotton", "wheat", "mustard", "soybean", "potato"),
                fetched_at=fetched_at,
            )
            for q in quotes:
                db.add(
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
                        unit_provenance=q.unit_provenance,
                        source=q.source,
                        fetched_at=q.fetched_at,
                    )
                )
            db.commit()
            refresh_outcomes.append(
                {
                    "mode": "LOCAL_CAPTURED_FILE_IMPORT",
                    "sourceFile": Path(capture_json_path).name,
                    "fetchedAt": fetched_at.isoformat(),
                    "recordsRead": len(captured_rows),
                    "quotesStored": len(quotes),
                    "skipReasons": skip_reasons,
                    "unmappedMarkets": unmapped,
                }
            )
    else:
        ag_client = AgmarknetClient(api_key="")
        captured_by_state_crop: Dict[tuple, List[Dict[str, Any]]] = {}
        orig_fetch = ag_client.fetch_spot_records

        def _recording_fetch(*args, **kwargs):
            batch = orig_fetch(*args, **kwargs)
            key = (str(kwargs.get("state") or (args[1] if len(args) > 1 else "")), str(kwargs.get("commodity_name") or (args[0] if args else "")))
            safe_fields = (
                "state", "district", "market", "commodity", "variety", "grade",
                "arrival_date", "min_price", "modal_price", "max_price", "unit", "price_unit",
            )
            bucket = captured_by_state_crop.setdefault(key, [])
            if len(bucket) < 30:
                for rec in batch.records:
                    if isinstance(rec, dict) and len(bucket) < 30:
                        bucket.append({k: rec.get(k) for k in safe_fields if k in rec})
            return batch

        ag_client.fetch_spot_records = _recording_fetch  # type: ignore[method-assign]

        with SessionLocal() as db:
            for st_id, comms in (
                ("maharashtra", ("onion", "tomato")),
                ("gujarat", ("cotton", "onion")),
                ("rajasthan", ("wheat", "mustard")),
            ):
                out = AgmarknetRefreshService.refresh_spot_prices(
                    db=db,
                    states=(st_id,),
                    commodities=comms,
                    client=ag_client,
                )
                state_filter = ag_mod.STATE_FILTER_NAMES.get(st_id, st_id)
                sampled_raw = []
                for c_id in comms:
                    c_filter = ag_mod.COMMODITY_FILTER_NAMES.get(c_id, c_id)
                    sampled_raw.extend(captured_by_state_crop.get((state_filter, c_filter), []))
                refresh_outcomes.append(
                    {
                        "mode": "LIVE_AUTHENTICATED_RELAY",
                        "state": st_id,
                        "commodities": list(comms),
                        "status": out.status,
                        "resultClassification": out.result_classification,
                        "recordsFetched": out.records_fetched,
                        "quotesStored": out.quotes_stored,
                        "skipReasons": out.skip_reasons,
                        "unmappedMarkets": out.unmapped_markets,
                        "sampledRawRecords": sampled_raw[:40],
                        "finishedAt": out.finished_at,
                    }
                )

    scenario_reports: List[Dict[str, Any]] = []
    with SessionLocal() as db:
        for sc in THREE_STATE_CANDIDATE_SCENARIOS:
            req = AnalysisRequest(
                state_id=sc["state_id"],
                district_id=sc["district_id"],
                latitude=sc["latitude"],
                longitude=sc["longitude"],
                commodity_id=sc["commodity_id"],
                quantity_quintals=sc["quantity_quintals"],
                radius_km=sc["radius_km"],
                transport_rate_per_quintal_per_km=sc["transport_rate"],
                other_cost_per_quintal=sc["other_cost"],
                demo_mode=False,
            )
            res = AnalysisService.run_analysis(req, db)
            live_dec = res.live_market_decision
            scenario_reports.append(
                {
                    "label": sc["label"],
                    "requestedState": sc["state_id"],
                    "requestedDistrict": sc["district_id"],
                    "requestedCommodity": sc["commodity_id"],
                    "searchStatus": res.search.search_status,
                    "weatherStatus": res.weather.status,
                    "weatherClassification": res.weather.classification.value,
                    "liveComparisonAvailable": res.live_price_comparison.comparison_available if res.live_price_comparison else False,
                    "comparableGroups": [
                        {
                            "groupKey": g.group_key,
                            "reportedDateWindow": g.reported_date_window,
                            "unit": g.unit,
                            "markets": [
                                {
                                    "mandiName": q.mandi_name,
                                    "providerMarketName": q.provider_market_name,
                                    "variety": q.variety,
                                    "grade": q.grade,
                                    "minPrice": q.min_price,
                                    "modalPrice": q.modal_price,
                                    "maxPrice": q.max_price,
                                    "reportedDate": q.reported_date,
                                    "unitBasis": q.unit_basis,
                                }
                                for q in g.quotes
                            ],
                        }
                        for g in (res.live_price_comparison.comparable_groups if res.live_price_comparison else [])
                    ],
                    "decisionSupported": bool(live_dec and live_dec.decision_supported),
                    "bestMarket": live_dec.best_market.mandi_name if (live_dec and live_dec.best_market) else None,
                    "estimatedNetProceeds": live_dec.best_market.estimated_net_proceeds if (live_dec and live_dec.best_market) else None,
                    "unitBasis": live_dec.unit_basis if live_dec else None,
                    "timingAdviceSupported": live_dec.timing_advice.supported if live_dec else False,
                    "humanReadableReason": res.decision.human_readable_reason,
                }
            )

    engine.dispose()
    return {
        "sourceEndpoint": _sanitize_endpoint_url(relay_url) if not capture_json_path else "LOCAL_CAPTURED_FILE",
        "tempDatabase": str(db_file),
        "refreshOutcomes": refresh_outcomes,
        "scenarioReports": scenario_reports,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Isolated 3-state Normal-Mode live verification runner")
    parser.add_argument("--db", default="/tmp/fasaldisha_three_state_live.db", help="Isolated temp SQLite path")
    parser.add_argument("--relay-url", default=os.environ.get("AGMARKNET_RELAY_URL", ""), help="Authenticated relay HTTPS URL")
    parser.add_argument("--prompt-token", action="store_true", help="Prompt interactively for relay bearer token using hidden input")
    parser.add_argument("--import-captured-json", default="", help="Optional path to captured real AGMARKNET records JSON array")
    args = parser.parse_args()

    token = os.environ.get("AGMARKNET_RELAY_TOKEN", "")
    if args.prompt_token and not args.import_captured_json:
        token = getpass.getpass("AGMARKNET_RELAY_TOKEN (hidden input, not stored): ").strip()

    report = run_isolated_three_state_verification(
        db_path=args.db,
        relay_url=args.relay_url,
        relay_token=token,
        capture_json_path=args.import_captured_json or None,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
