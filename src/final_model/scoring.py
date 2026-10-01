"""One scoring path for the Artifact 8 final model: notebook, pipeline and dashboard all call this.

`fit_rate_table` fits the stratified rate table (the Artifact 7 benchmark, exposure-weighted mean
`rate_per_1000` per state x service x age bucket x sex stratum) and `predict` scores rows with it,
returning the nine columns of the scoring contract.

Input contract: `fit_rate_table` needs the four stratum keys, `rate_per_1000` (the target the
Artifact 7 benchmark fits; `claim_count` is not used) and `QT_BENEFICIARIO_ATIVO`; `predict` needs the
four stratum keys and `QT_BENEFICIARIO_ATIVO`.

The target is a claims-based utilization proxy, never patients:
    predicted_expected_events = predicted_rate_per_1000 / 1000 * exposure

Fallback (kept exactly as in Artifact 7): a row whose stratum was not seen in training gets the
unweighted mean of the table's stratum rates, `fallback_level = "table_mean"`, and
`out_of_support_flag = True`. Known limitation: that mean treats a tiny stratum and a huge one alike;
changing it would need its own pre-registered decision, so it is not changed here.

A row with zero exposure keeps its stratum's rate and gets `predicted_expected_events = 0`, and is also
flagged `out_of_support_flag = True`, because there is no denominator behind it. Exposure that is missing,
infinite or negative raises. Every predicted rate and expected event count must be finite and
non-negative; a violation raises, and nothing is ever clipped.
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

# fallback_level values, defined here: the row's stratum was seen in training, or the table's mean
# rate was used. The dashboard and any other consumer align to these strings, not the other way round.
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
    fallback_rate: float  # ART 7 fallback: unweighted mean of the table's stratum rates; predict checks it
    model_version: str
    operational: bool  # True: fit on all rows including sealed ones (dashboard/prediction base only)


def fit_rate_table(df: pd.DataFrame, model_version: str, operational: bool = False) -> RateTable:
    """Fit the rate table on `df`.

    Selection mode (default) fails closed: `df` must carry the `split` column and no
    `sealed_holdout` row, otherwise it raises. `operational=True` is for the operational model and
    the dashboard only: it fits on every row, sealed municipalities included, and the result is
    marked `operational` so its metrics can never be mistaken for independent evidence.
    `model_version` has no default; the caller names the version (for example "202507").
    """
    split_col = None if operational else eb.SPLIT_COLUMN
    rates = eb.fit_stratified_rate_benchmark(df, stratum_keys=STRATUM_KEYS, split_col=split_col)
    support = (
        df.groupby(STRATUM_KEYS, observed=True)
        .agg(n_rows=(EXPOSURE_COLUMN, "size"), exposure=(EXPOSURE_COLUMN, "sum"))
        .reindex(rates.index)
    )
    return RateTable(
        rates=rates,
        support=support,
        fallback_rate=float(rates.mean()),
        model_version=model_version,
        operational=operational,
    )


def _assert_valid(name: str, values) -> None:
    """Raise if any value is non-finite or negative. Predictions are never clipped."""
    values = np.asarray(values, dtype=float)
    bad = ~np.isfinite(values) | (values < 0)
    if bad.any():
        raise ValueError(f"{name}: {int(bad.sum())} value(s) are non-finite or negative; refusing to score")


def predict(df: pd.DataFrame, model: RateTable, prediction_origin: str, evidence_type: str = "MODEL_PREDICTED") -> pd.DataFrame:
    """Score `df` with `model`; returns the contract columns, indexed like `df`."""
    if prediction_origin not in PREDICTION_ORIGINS:
        raise ValueError(f"prediction_origin must be one of {PREDICTION_ORIGINS}, got {prediction_origin!r}")
    if evidence_type not in EVIDENCE_TYPES:
        raise ValueError(f"evidence_type must be one of {EVIDENCE_TYPES}, got {evidence_type!r}")
    missing = [c for c in [*STRATUM_KEYS, EXPOSURE_COLUMN] if c not in df.columns]
    if missing:
        raise KeyError(f"predict: missing columns {missing}")

    exposure = df[EXPOSURE_COLUMN].to_numpy(dtype=float)
    _assert_valid(EXPOSURE_COLUMN, exposure)

    keys = pd.MultiIndex.from_frame(df[STRATUM_KEYS]) if len(STRATUM_KEYS) > 1 else df[STRATUM_KEYS[0]]
    # The rate (and the ART 7 table-mean fallback) comes from the benchmark itself, not a copy.
    rate = eb.predict_stratified_rate_benchmark(model.rates, df, stratum_keys=STRATUM_KEYS)
    unseen = ~keys.isin(model.rates.index)
    if unseen.any() and not np.allclose(rate[unseen], model.fallback_rate):
        raise ValueError("unseen strata did not get the table mean recorded at fit time; the benchmark fallback changed")
    support = model.support.reindex(keys)
    events = rate / RATE_SCALE * exposure
    _assert_valid("predicted_rate_per_1000", rate)
    _assert_valid("predicted_expected_events", events)

    return pd.DataFrame(
        {
            "predicted_rate_per_1000": rate,
            "predicted_expected_events": events,
            "training_support_n": support["n_rows"].fillna(0).to_numpy(dtype=int),
            "training_support_exposure": support["exposure"].fillna(0.0).to_numpy(dtype=float),
            "fallback_level": np.where(unseen, FALLBACK_TABLE_MEAN, FALLBACK_STRATUM),
            "out_of_support_flag": unseen | (exposure == 0),
            "evidence_type": evidence_type,
            "prediction_origin": prediction_origin,
            "model_version": model.model_version,
        },
        index=df.index,
    )[CONTRACT_COLUMNS]
