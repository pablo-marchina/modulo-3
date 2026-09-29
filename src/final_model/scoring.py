"""One scoring path for the Artifact 8 final model: notebook, pipeline and dashboard all call this.

`fit_rate_table` fits the stratified rate table (the Artifact 7 benchmark, exposure-weighted mean
`rate_per_1000` per state x service x age bucket x sex stratum) and `predict` scores rows with it,
returning the nine columns of the scoring contract.

The target is a claims-based utilization proxy, never patients:
    predicted_expected_events = predicted_rate_per_1000 / 1000 * exposure
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# evaluation_benchmark.py lives in src/evaluation/; add it to sys.path the way notebook 7 does.
_EVALUATION_DIR = str(Path(__file__).resolve().parents[1] / "evaluation")
if _EVALUATION_DIR not in sys.path:
    sys.path.insert(0, _EVALUATION_DIR)
import evaluation_benchmark as eb  # noqa: E402

STRATUM_KEYS = list(eb.BENCHMARK_STRATUM_KEYS)
EXPOSURE_COLUMN = eb.EXPOSURE_COLUMN
TARGET_COLUMN = "rate_per_1000"
RATE_SCALE = eb.RATE_SCALE

EVIDENCE_TYPES = ("OBSERVED", "OBSERVED_DERIVED", "MODEL_PREDICTED", "POST_STRATIFIED", "SCENARIO_ALLOCATED")
PREDICTION_ORIGINS = ("OOF_DEVELOPMENT", "SEALED_HOLDOUT", "OUT_OF_TIME", "OPERATIONAL")

# fallback_level values: the row's stratum was seen in training, or the table's mean rate was used.
FALLBACK_STRATUM = "stratum"
FALLBACK_TABLE_MEAN = "table_mean"

CONTRACT_COLUMNS = [
    "predicted_rate_per_1000",
    "predicted_expected_events",
    "training_support_n",
    "training_support_exposure",
    "fallback_level",
    "out_of_support_flag",
    "evidence_type",
    "prediction_origin",
    "model_version",
]


@dataclass(frozen=True)
class RateTable:
    """A fitted stratified rate table and the training support behind each stratum."""

    rates: pd.Series  # benchmark_rate per stratum, indexed by STRATUM_KEYS
    support: pd.DataFrame  # n_rows and exposure per stratum, same index
    fallback_rate: float  # ART 7 fallback: unweighted mean of the table's stratum rates
    model_version: str


def fit_rate_table(df: pd.DataFrame, model_version: str = "rate_table") -> RateTable:
    """Fit the rate table on `df`. Raises if `df` carries any sealed_holdout row."""
    split_col = eb.SPLIT_COLUMN if eb.SPLIT_COLUMN in df.columns else None
    rates = eb.fit_stratified_rate_benchmark(df, stratum_keys=STRATUM_KEYS, split_col=split_col)
    support = (
        df.groupby(STRATUM_KEYS, observed=True)
        .agg(n_rows=(EXPOSURE_COLUMN, "size"), exposure=(EXPOSURE_COLUMN, "sum"))
        .reindex(rates.index)
    )
    return RateTable(rates=rates, support=support, fallback_rate=float(rates.mean()), model_version=model_version)


def predict(df: pd.DataFrame, model: RateTable, prediction_origin: str, evidence_type: str = "MODEL_PREDICTED") -> pd.DataFrame:
    """Score `df` with `model`; returns the contract columns, indexed like `df`."""
    if prediction_origin not in PREDICTION_ORIGINS:
        raise ValueError(f"prediction_origin must be one of {PREDICTION_ORIGINS}, got {prediction_origin!r}")
    if evidence_type not in EVIDENCE_TYPES:
        raise ValueError(f"evidence_type must be one of {EVIDENCE_TYPES}, got {evidence_type!r}")
    missing = [c for c in [*STRATUM_KEYS, EXPOSURE_COLUMN] if c not in df.columns]
    if missing:
        raise KeyError(f"predict: missing columns {missing}")

    keys = pd.MultiIndex.from_frame(df[STRATUM_KEYS])
    looked_up = model.rates.reindex(keys).to_numpy()
    unseen = np.isnan(looked_up)
    rate = np.where(unseen, model.fallback_rate, looked_up)
    support = model.support.reindex(keys)

    return pd.DataFrame(
        {
            "predicted_rate_per_1000": rate,
            "predicted_expected_events": rate / RATE_SCALE * df[EXPOSURE_COLUMN].to_numpy(dtype=float),
            "training_support_n": support["n_rows"].fillna(0).to_numpy(dtype=int),
            "training_support_exposure": support["exposure"].fillna(0.0).to_numpy(dtype=float),
            "fallback_level": np.where(unseen, FALLBACK_TABLE_MEAN, FALLBACK_STRATUM),
            "out_of_support_flag": unseen,
            "evidence_type": evidence_type,
            "prediction_origin": prediction_origin,
            "model_version": model.model_version,
        },
        index=df.index,
    )[CONTRACT_COLUMNS]
