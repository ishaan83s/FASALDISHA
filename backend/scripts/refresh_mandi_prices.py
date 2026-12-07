"""
Independent CLI command to refresh Pune Onion & Tomato spot prices from AGMARKNET / data.gov.in.

Run from the `backend` directory so `app` and default `./fasal_disha.db` resolve identically
to the FastAPI web service (`uvicorn app.main:app`):

    cd backend
    python -m scripts.refresh_mandi_prices --commodities onion tomato

Exit codes:
    0 -> Refresh completed (`IMPORTED_QUOTES` or `ZERO_USABLE_QUOTES`).
    1 -> Missing/invalid feed configuration (`SKIPPED_MISSING_CONFIG`) or upstream/DB error (`FAILED`).
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
import sys

# Ensure backend directory is importable when executed directly or via `-m`
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.seed.seed_data import seed_database
from app.db.session import SessionLocal, engine, init_db
from app.services.agmarknet_service import (
    AgmarknetRefreshService,
    SUPPORTED_COMMODITIES,
    SUPPORTED_STATES,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Refresh live spot quotes across supported states & commodities from AGMARKNET (data.gov.in)."
    )
    parser.add_argument(
        "--states",
        nargs="+",
        default=list(SUPPORTED_STATES),
        choices=list(SUPPORTED_STATES),
        help="Target states to refresh (default: maharashtra gujarat rajasthan).",
    )
    parser.add_argument(
        "--district",
        default=None,
        help="Optional single district filter (e.g., Pune).",
    )
    parser.add_argument(
        "--commodities",
        nargs="+",
        default=list(SUPPORTED_COMMODITIES),
        choices=list(SUPPORTED_COMMODITIES),
        help="Target commodities to refresh (default: all 7 catalog crops).",
    )
    args = parser.parse_args(argv)

    init_db()
    seed_database()

    db = SessionLocal()
    try:
        outcome = AgmarknetRefreshService.refresh_spot_prices(
            db=db,
            states=args.states,
            commodities=args.commodities,
            district=args.district,
        )
    finally:
        db.close()

    payload = asdict(outcome)
    payload["database_dialect"] = engine.dialect.name
    print(json.dumps(payload, indent=2))
    return 0 if outcome.status == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
