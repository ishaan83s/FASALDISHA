"""
Chronological Real-History ML Audit & Backtest Gate for FasalDisha.

Addresses ML verification requirements strictly:
1. Never coerces unseen states, districts, mandis, or crops into trained encoder defaults.
2. Never fabricates lag/MA ratios (`0.98 * price`) or fake weather inputs.
3. Computes lag/moving-average features strictly from prior real dates (`t - 1`, `t - 3`, `t - 7`, `14d` MA).
4. Evaluates predicted prices chronologically against a Naive Persistence baseline (`y_hat = price_t`).
"""
from __future__ import annotations

import json
import math
import os
import sys
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ml_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(ml_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ml.forecast_engine import COMMODITY_MAPPINGS, _load_ml_model, inspect_ml_support


PROCESSED_SYNTHETIC_PATH = os.path.join(ml_dir, "data", "processed_mandi_data.csv")
DEFAULT_WEATHER = {
    # Must be provided by real weather observations when running real-history backtest;
    # never invented during normal-mode live forecasting.
}


@dataclass
class BacktestReport:
    dataset_label: str
    total_input_rows: int
    feature_complete_rows: int
    evaluated_rows: int
    skipped_unseen_entities: int
    skipped_missing_features: int
    unseen_reasons: List[str] = field(default_factory=list)
    model_mae: Optional[float] = None
    model_rmse: Optional[float] = None
    model_mape: Optional[float] = None
    naive_mae: Optional[float] = None
    naive_rmse: Optional[float] = None
    naive_mape: Optional[float] = None
    beats_naive_mae: bool = False
    certified: bool = False
    strict_non_overlapping_dates: bool = True
    train_date_range: Optional[str] = None
    test_date_range: Optional[str] = None
    blocker: Optional[str] = None


def build_chronological_feature_rows(
    price_rows: Sequence[Dict[str, Any]],
) -> Tuple[pd.DataFrame, int]:
    """
    Build lag/moving-average rows purely from historical spot price series without leakage.

    Each row in `price_rows` requires:
    `state_id`, `district_id`, `mandi_id`, `mandi_name` (opt), `commodity_id`, `price_date`, `modal_price`,
    and optional observed `temperature`, `rainfall`, `humidity`.
    Target is `target_next_day_price` (modal_price at chronological step `t + 1` in the same series).
    Returns `(feature_df, skipped_missing_features_count)`.
    """
    if not price_rows:
        return pd.DataFrame(), 0

    df = pd.DataFrame(list(price_rows)).copy()
    df["price_date"] = pd.to_datetime(df["price_date"])
    df = df.sort_values(
        by=["state_id", "district_id", "mandi_id", "commodity_id", "price_date"]
    ).reset_index(drop=True)

    group_cols = ["state_id", "district_id", "mandi_id", "commodity_id"]
    df["price_lag_1"] = df.groupby(group_cols)["modal_price"].shift(1)
    df["price_lag_3"] = df.groupby(group_cols)["modal_price"].shift(3)
    df["price_lag_7"] = df.groupby(group_cols)["modal_price"].shift(7)
    df["price_ma_7"] = df.groupby(group_cols)["modal_price"].transform(
        lambda s: s.shift(1).rolling(7).mean()
    )
    df["price_ma_14"] = df.groupby(group_cols)["modal_price"].transform(
        lambda s: s.shift(1).rolling(14).mean()
    )
    df["price_volatility_7"] = df.groupby(group_cols)["modal_price"].transform(
        lambda s: s.shift(1).rolling(7).std()
    )
    df["price_change_1d"] = df["modal_price"] - df["price_lag_1"]
    df["price_change_7d"] = df["modal_price"] - df["price_lag_7"]
    df["target_next_day_price"] = df.groupby(group_cols)["modal_price"].shift(-1)

    df["day_of_week"] = df["price_date"].dt.dayofweek
    df["month"] = df["price_date"].dt.month
    df["day_of_year"] = df["price_date"].dt.dayofyear

    if "temperature" not in df.columns:
        df["temperature"] = np.nan
    if "rainfall" not in df.columns:
        df["rainfall"] = np.nan
    if "humidity" not in df.columns:
        df["humidity"] = np.nan

    required_cols = [
        "price_lag_1",
        "price_lag_3",
        "price_lag_7",
        "price_ma_7",
        "price_ma_14",
        "price_volatility_7",
        "price_change_1d",
        "price_change_7d",
        "target_next_day_price",
        "temperature",
        "rainfall",
        "humidity",
    ]
    before_len = len(df)
    complete_df = df.dropna(subset=required_cols).reset_index(drop=True)
    skipped_missing = before_len - len(complete_df)

    if len(complete_df) == 0:
        return complete_df, skipped_missing

    complete_df["heavy_rain_flag"] = (complete_df["rainfall"] > 10.0).astype(int)
    complete_df["weather_severity"] = (
        complete_df["heavy_rain_flag"] * 2
        + (complete_df["temperature"] > 38.0).astype(int)
        + (complete_df["humidity"] > 85.0).astype(int)
    )
    return complete_df, skipped_missing


def evaluate_real_history_backtest(
    price_rows: Sequence[Dict[str, Any]],
    dataset_label: str = "real_history_series",
    min_evaluated_samples: int = 30,
) -> BacktestReport:
    """
    Chronologically evaluate `mandi_price_model.pkl` strictly without coercing unseen states,
    districts, mandis, or crops, and compare against a Naive Persistence baseline (`modal_price`).
    """
    model, encoders, features = _load_ml_model()
    if model is None or encoders is None or features is None:
        return BacktestReport(
            dataset_label=dataset_label,
            total_input_rows=len(price_rows),
            feature_complete_rows=0,
            evaluated_rows=0,
            skipped_unseen_entities=0,
            skipped_missing_features=len(price_rows),
            blocker="ML model artifacts could not be loaded.",
        )

    feature_df, skipped_missing = build_chronological_feature_rows(price_rows)
    if len(feature_df) == 0:
        return BacktestReport(
            dataset_label=dataset_label,
            total_input_rows=len(price_rows),
            feature_complete_rows=0,
            evaluated_rows=0,
            skipped_unseen_entities=0,
            skipped_missing_features=skipped_missing,
            blocker=(
                f"No rows with complete 14-day real lag history & observed weather "
                f"(input_rows={len(price_rows)}, need >=16 continuous days per mandi-commodity pair)."
            ),
        )

    encoded_rows: List[Dict[str, Any]] = []
    targets: List[float] = []
    naive_preds: List[float] = []
    skipped_unseen = 0
    unseen_reason_set: Dict[str, None] = {}

    for _, row in feature_df.iterrows():
        cid = str(row["commodity_id"]).lower().strip()
        comm_meta = COMMODITY_MAPPINGS.get(cid)
        support = inspect_ml_support(
            state_id=str(row["state_id"]),
            district_id=str(row["district_id"]),
            mandi_id=str(row["mandi_id"]),
            commodity_id=cid,
            mandi_name=str(row.get("mandi_name") or row["mandi_id"]),
        )
        if not support["supported"] or not comm_meta:
            skipped_unseen += 1
            for reason in support["missing_reasons"]:
                unseen_reason_set[reason] = None
            continue

        _, crop_cat, is_perishable = comm_meta
        enc_state = int(encoders["state"].transform([support["matched_state"]])[0])
        enc_dist = int(encoders["district"].transform([support["matched_district"]])[0])
        enc_mandi = int(encoders["mandi"].transform([support["matched_mandi"]])[0])
        enc_comm = int(encoders["commodity"].transform([support["matched_commodity"]])[0])
        cat_classes = encoders["crop_category"].classes_
        if crop_cat not in cat_classes:
            skipped_unseen += 1
            unseen_reason_set[f"Crop category '{crop_cat}' missing from encoder."] = None
            continue
        enc_cat = int(encoders["crop_category"].transform([crop_cat])[0])

        encoded_rows.append(
            {
                "state": enc_state,
                "district": enc_dist,
                "mandi": enc_mandi,
                "commodity": enc_comm,
                "crop_category": enc_cat,
                "is_perishable": is_perishable,
                "day_of_week": int(row["day_of_week"]),
                "month": int(row["month"]),
                "day_of_year": int(row["day_of_year"]),
                "price_lag_1": float(row["price_lag_1"]),
                "price_lag_3": float(row["price_lag_3"]),
                "price_lag_7": float(row["price_lag_7"]),
                "price_ma_7": float(row["price_ma_7"]),
                "price_ma_14": float(row["price_ma_14"]),
                "price_volatility_7": float(row["price_volatility_7"]),
                "price_change_1d": float(row["price_change_1d"]),
                "price_change_7d": float(row["price_change_7d"]),
                "temperature": float(row["temperature"]),
                "rainfall": float(row["rainfall"]),
                "humidity": float(row["humidity"]),
                "heavy_rain_flag": int(row["heavy_rain_flag"]),
                "weather_severity": int(row["weather_severity"]),
            }
        )
        targets.append(float(row["target_next_day_price"]))
        naive_preds.append(float(row["modal_price"]))

    if not encoded_rows:
        reasons = list(unseen_reason_set.keys())[:10]
        return BacktestReport(
            dataset_label=dataset_label,
            total_input_rows=len(price_rows),
            feature_complete_rows=len(feature_df),
            evaluated_rows=0,
            skipped_unseen_entities=skipped_unseen,
            skipped_missing_features=skipped_missing,
            unseen_reasons=reasons,
            blocker=(
                "All feature-complete rows failed strict encoder support checks without coercion."
            ),
        )

    X = pd.DataFrame(encoded_rows)[features]
    y_true = np.array(targets, dtype=float)
    y_model = np.array(model.predict(X), dtype=float)
    y_naive = np.array(naive_preds, dtype=float)

    model_mae = float(np.mean(np.abs(y_true - y_model)))
    model_rmse = float(math.sqrt(np.mean((y_true - y_model) ** 2)))
    model_mape = float(np.mean(np.abs((y_true - y_model) / np.maximum(y_true, 1.0))) * 100.0)

    naive_mae = float(np.mean(np.abs(y_true - y_naive)))
    naive_rmse = float(math.sqrt(np.mean((y_true - y_naive) ** 2)))
    naive_mape = float(np.mean(np.abs((y_true - y_naive) / np.maximum(y_true, 1.0))) * 100.0)

    beats_naive = model_mae < naive_mae
    reasons = list(unseen_reason_set.keys())[:10]
    certified = (
        len(encoded_rows) >= min_evaluated_samples
        and beats_naive
        and skipped_unseen == 0
    )

    blocker: Optional[str] = None
    if len(encoded_rows) < min_evaluated_samples:
        blocker = f"Only {len(encoded_rows)} evaluated rows (< minimum {min_evaluated_samples})."
    elif not beats_naive:
        blocker = (
            f"Model MAE ({model_mae:.2f}) does not beat naive persistence baseline ({naive_mae:.2f})."
        )
    elif skipped_unseen > 0:
        blocker = f"{skipped_unseen} rows skipped due to unseen encoder entities."

    return BacktestReport(
        dataset_label=dataset_label,
        total_input_rows=len(price_rows),
        feature_complete_rows=len(feature_df),
        evaluated_rows=len(encoded_rows),
        skipped_unseen_entities=skipped_unseen,
        skipped_missing_features=skipped_missing,
        unseen_reasons=reasons,
        model_mae=round(model_mae, 2),
        model_rmse=round(model_rmse, 2),
        model_mape=round(model_mape, 2),
        naive_mae=round(naive_mae, 2),
        naive_rmse=round(naive_rmse, 2),
        naive_mape=round(naive_mape, 2),
        beats_naive_mae=beats_naive,
        certified=certified,
        blocker=blocker,
    )


def audit_synthetic_holdout() -> Optional[BacktestReport]:
    """Chronological strict-date holdout check matching ml/src/train_model.py split against Naive Persistence."""
    if not os.path.exists(PROCESSED_SYNTHETIC_PATH):
        return None
    df = pd.read_csv(PROCESSED_SYNTHETIC_PATH)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(by=["state", "district", "mandi", "commodity", "date"]).reset_index(drop=True)
    df["target_next_day_price"] = df.groupby(
        ["state", "district", "mandi", "commodity"]
    )["modal_price"].shift(-1)
    df = df.dropna(subset=["target_next_day_price"]).reset_index(drop=True)

    # Reconstruct exact ml/src/train_model.py split (`df.sort_values("date").iloc[:int(len*0.8)]`)
    # and strictly keep ONLY dates strictly after `train_max_date` so boundary-day overlap is 0.
    df_by_date = df.sort_values("date").reset_index(drop=True)
    split_index = int(len(df_by_date) * 0.80)
    train_df = df_by_date.iloc[:split_index]
    train_min_date = train_df["date"].min().date()
    train_max_date = train_df["date"].max().date()
    test_df = df_by_date[df_by_date["date"].dt.date > train_max_date].copy()
    test_min_date = test_df["date"].min().date()
    test_max_date = test_df["date"].max().date()

    model, encoders, features = _load_ml_model()
    if model is None or encoders is None or features is None:
        return None

    encoded = test_df.copy()
    for col in ("state", "district", "mandi", "commodity", "crop_category"):
        encoded[col] = encoders[col].transform(encoded[col])

    X = encoded[features]
    y_true = encoded["target_next_day_price"].values.astype(float)
    y_model = model.predict(X).astype(float)
    y_naive = encoded["modal_price"].values.astype(float)

    model_mae = float(np.mean(np.abs(y_true - y_model)))
    model_rmse = float(math.sqrt(np.mean((y_true - y_model) ** 2)))
    model_mape = float(np.mean(np.abs((y_true - y_model) / np.maximum(y_true, 1.0))) * 100.0)
    naive_mae = float(np.mean(np.abs(y_true - y_naive)))
    naive_rmse = float(math.sqrt(np.mean((y_true - y_naive) ** 2)))
    naive_mape = float(np.mean(np.abs((y_true - y_naive) / np.maximum(y_true, 1.0))) * 100.0)

    return BacktestReport(
        dataset_label="synthetic_mandi_data_strict_after_train_max_date",
        total_input_rows=len(df_by_date),
        feature_complete_rows=len(test_df),
        evaluated_rows=len(test_df),
        skipped_unseen_entities=0,
        skipped_missing_features=0,
        model_mae=round(model_mae, 2),
        model_rmse=round(model_rmse, 2),
        model_mape=round(model_mape, 2),
        naive_mae=round(naive_mae, 2),
        naive_rmse=round(naive_rmse, 2),
        naive_mape=round(naive_mape, 2),
        beats_naive_mae=model_mae < naive_mae,
        certified=False,
        strict_non_overlapping_dates=train_max_date < test_min_date,
        train_date_range=f"{train_min_date.isoformat()} to {train_max_date.isoformat()}",
        test_date_range=f"{test_min_date.isoformat()} to {test_max_date.isoformat()}",
        blocker=(
            "Dates do not overlap train_df, but both train and holdout come from synthetic 2025 "
            "sine-wave data (`ml/src/download_data.py`), not real AGMARKNET history; cannot certify normal-mode timing advice."
        ),
    )


if __name__ == "__main__":
    summary = {
        "encoder_check_pune_apmc": inspect_ml_support(
            "maharashtra", "pune", "mandi_pune_gultekdi", "onion", "APMC Pune (Gultekdi)"
        ),
        "encoder_check_indore_soybean": inspect_ml_support(
            "madhya_pradesh", "indore", "mandi_indore_apmc", "soybean", "APMC Indore"
        ),
        "encoder_check_kota_mustard": inspect_ml_support(
            "rajasthan", "kota", "mandi_kota_bhamashah", "mustard", "APMC Kota (Bhamashah)"
        ),
        "synthetic_holdout_audit": asdict(audit_synthetic_holdout()) if audit_synthetic_holdout() else None,
    }
    print(json.dumps(summary, indent=2))
