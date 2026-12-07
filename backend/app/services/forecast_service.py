"""
Forecast Service: Consumes ML Boundary via ForecastOutput Contract.
SSOT Reference: 02_DATA_AND_ML_SSOT.md, 05_API_CONTRACT.md
"""
import os
import sys
from typing import Optional
from sqlalchemy.orm import Session

from app.db.models import MandiPriceModel
from app.schemas.analysis import TimingAdviceStatus
from app.schemas.forecast import ForecastOutput

# Ensure project root is in sys.path for direct ml package resolution
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../"))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ml.forecast_engine import get_forecast as ml_get_forecast, inspect_ml_support

MIN_REAL_HISTORY_DAYS_FOR_LAGS = 15
# Current ML artifacts (ml/models/mandi_price_model.pkl) were trained on synthetic 2025 sine-wave data
# and have not passed chronological backtesting against real AGMARKNET history.
REAL_DATA_FORECAST_MODEL_CERTIFIED = False


class ForecastService:
    @staticmethod
    def evaluate_real_history_timing_gate(
        mandi_id: Optional[str],
        commodity_id: str,
        db: Optional[Session],
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
        mandi_name: Optional[str] = None,
    ) -> TimingAdviceStatus:
        """
        Programmatic reliability gate for 7-day hold-vs-sell timing advice in normal mode.
        Requires:
        1. Encoder/model support WITHOUT coercing unseen states, districts, mandis, or crops.
        2. >= 15 distinct authentic (`REAL`/`CACHED_REAL`) historical price dates for lag/MA construction.
        3. A forecast model certified via chronological backtest on real historical data.
        """
        real_days = 0
        if db is not None and mandi_id:
            rows = (
                db.query(MandiPriceModel.price_date)
                .filter(
                    MandiPriceModel.mandi_id == mandi_id,
                    MandiPriceModel.commodity_id == commodity_id.lower().strip(),
                    MandiPriceModel.source_classification.in_(("REAL", "CACHED_REAL")),
                    MandiPriceModel.source != "SEEDED",
                    MandiPriceModel.fetched_at.isnot(None),
                )
                .distinct()
                .all()
            )
            real_days = len(rows)

        encoder_support = (
            inspect_ml_support(
                state_id=state_id,
                district_id=district_id,
                mandi_id=mandi_id,
                commodity_id=commodity_id,
                mandi_name=mandi_name,
            )
            if (state_id or mandi_id)
            else {"supported": False, "missing_reasons": []}
        )

        encoder_note = (
            f" Model encoder limits: {'; '.join(encoder_support['missing_reasons'][:2])}"
            if encoder_support.get("missing_reasons")
            else ""
        )

        if real_days < MIN_REAL_HISTORY_DAYS_FOR_LAGS:
            return TimingAdviceStatus(
                supported=False,
                status="UNAVAILABLE",
                basis="Current comparable spot quotes only; sell-now vs wait timing advice is withheld.",
                blocker=(
                    f"Insufficient real price history ({real_days}/{MIN_REAL_HISTORY_DAYS_FOR_LAGS} distinct "
                    "authentic reporting days cached for lag features); existing ML artifacts were trained on "
                    f"synthetic 2025 data without real-history validation.{encoder_note}"
                ),
            )

        if not encoder_support.get("supported", False):
            return TimingAdviceStatus(
                supported=False,
                status="UNAVAILABLE",
                basis="Current comparable spot quotes only; sell-now vs wait timing advice is withheld.",
                blocker=(
                    f"{real_days} real reporting days cached, but model encoder does not cover this market/commodity "
                    f"without unsupported coercion.{encoder_note}"
                ),
            )

        if not REAL_DATA_FORECAST_MODEL_CERTIFIED:
            return TimingAdviceStatus(
                supported=False,
                status="UNAVAILABLE",
                basis="Current comparable spot quotes only; sell-now vs wait timing advice is withheld.",
                blocker=(
                    f"{real_days} real reporting days cached, but existing ML artifacts were trained on "
                    "synthetic 2025 sine-wave data and have not passed chronological backtest certification."
                ),
            )

        return TimingAdviceStatus(
            supported=True,
            status="SUPPORTED",
            basis=f"Validated on {real_days} authentic reporting days.",
            blocker=None,
        )

    @staticmethod
    def get_forecast(
        commodity_id: str,
        mandi_id: Optional[str] = None,
        as_of_date: Optional[str] = None,
        current_price_override: Optional[float] = None,
        state_id: Optional[str] = None,
        district_id: Optional[str] = None,
    ) -> ForecastOutput:
        """
        Retrieves crop price forecast from ML module or contract-compliant precomputed fallback.
        The backend consumes ForecastOutput without depending on internal ML algorithms.
        """
        return ml_get_forecast(
            commodity_id=commodity_id,
            mandi_id=mandi_id,
            as_of_date=as_of_date,
            current_price_override=current_price_override,
            state_id=state_id,
            district_id=district_id,
        )
