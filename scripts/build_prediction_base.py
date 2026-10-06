#!/usr/bin/env python3
"""Build the MVP prediction base: one row per period, municipality, service, age and sex.

This is the first MVP deliverable. It consolidates evidence that already exists -- the frozen
Artifact 7 model, its out-of-fold development evaluation and the one-shot sealed municipality
holdout -- into the single table the partner works from. Nothing here refits, retunes or redefines
anything: the frozen model is the stratified rate table that `assets/model_comparison/results/
sealed_holdout_lock_202507.json` records as the recommended estimator, and it is scored through
`src/final_model/scoring.py`, the one scoring path the notebook, the dashboard and this script share.

Why `prediction_origin` is the column that makes the table trustworthy
---------------------------------------------------------------------
The table mixes two populations whose predictions are not equally independent, and a reader must
never have to guess which is which:

- a **development** row is scored **out of fold** (`OOF_DEVELOPMENT`): the rate table that predicted
  it was fit on the other municipality-grouped folds, so no development row is predicted by a table
  that saw its own municipality;
- a **sealed-holdout** row is scored by a table fit on the development municipalities only
  (`SEALED_HOLDOUT`), reproducing exactly what the one-shot holdout evaluation did.

The dispersion range follows the same discipline: a development row's range is rebuilt from its own
fold's training municipalities, and a sealed row's range comes from the development-fit draws. Point
and range therefore both come from data that excluded the row being described.

What is asserted
----------------
Every invariant below runs on every build and the script exits non-zero if one fails:

1.  grain -- exactly one row per (period, municipality, state, service, age, sex);
2.  coverage -- every dataset row appears once, with no null `prediction_origin`;
3.  origin truthfulness -- `OOF_DEVELOPMENT` on every development row, `SEALED_HOLDOUT` on every
    sealed row, and nothing else;
4.  holdout boundary -- no sealed municipality reached any fitted table, and no municipality sat on
    both sides of a fold;
5.  the scoring contract -- `predicted_expected_events == predicted_rate_per_1000 / 1000 * exposure`,
    every prediction finite and non-negative, zero exposure giving zero expected events, and the
    `fallback_level` / `out_of_support_flag` pair agreeing;
6.  the gap definition -- `utilization_benchmark_gap == observed - predicted`;
7.  dispersion -- `low <= high` on every row, no missing bound, and a declared status;
8.  frozen evidence -- three independent ties to artifacts this script only ever reads. The
    out-of-fold fold-mean primary metric reproduces `benchmark_development_cv_test_mae` from the
    pre-holdout decision rule; the sealed metrics reproduce every value pinned in the
    sealed-holdout lock, and a pinned metric that cannot be recomputed at all fails on its own
    rather than being skipped; and the out-of-fold dispersion coverage reproduces the committed
    uncertainty artifact, at its frozen seed and draw count. Together these are what prove the
    frozen model, the sealed-holdout definition and the dispersion ranges are unchanged -- on the
    July 2025 data all three reproduce to the last bit;
9.  the deliverable -- the CSV and the XLSX data sheet carry the same values, read back off disk,
    and the column-dictionary sheet describes every column exactly once.

Outputs (`outputs/`, Git-ignored by the repository's `*.csv` / `*.xlsx` data-protection rules)
    prediction_base_202507.csv     the table
    prediction_base_202507.xlsx    the same table, plus the `column_dictionary` sheet
    prediction_base_202507.json    the committed-size run report: counts, metrics, invariants

Usage
    pixi run build-prediction-base
    python scripts/build_prediction_base.py --repo /path/to/g03
    python scripts/build_prediction_base.py --selfcheck   # synthetic, reads no project data
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
# `scoring` puts src/evaluation on sys.path itself, exactly as notebook 7 and the other scripts do.
for _path in (
    REPO_ROOT / "src" / "final_model",
    REPO_ROOT / "src" / "reporting",
):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import config  # noqa: E402  (pre-registration: fit month and the shared column names)
import scoring  # noqa: E402  (the single scoring path)
import uncertainty as unc  # noqa: E402  (municipality-level dispersion ranges)
import xlsx_writer  # noqa: E402  (stdlib XLSX; see its docstring for why not openpyxl)
from evaluation_benchmark import (  # noqa: E402  (sys.path set up by the scoring import)
    BENCHMARK_STRATUM_KEYS,
    EXPOSURE_COLUMN,
    GROUP_COLUMN,
    N_SPLITS,
    SPLIT_COLUMN,
    STATE_COLUMN,
    compute_metrics,
    grouped_oof_evaluation,
)

# `config`, `scoring` and `uncertainty` are generic top-level names, reached by putting their
# directories on sys.path the way notebook 7 and the other scripts do. A different `config.py`
# earlier on sys.path would shadow the pre-registration and this script would run happily against
# the wrong fit month, so every module is pinned to the file it must have come from. Checked at
# import time, before any constant below is read from one of them.
_EXPECTED_MODULE_FILES = {
    "config": REPO_ROOT / "src" / "final_model" / "config.py",
    "scoring": REPO_ROOT / "src" / "final_model" / "scoring.py",
    "uncertainty": REPO_ROOT / "src" / "final_model" / "uncertainty.py",
    "xlsx_writer": REPO_ROOT / "src" / "reporting" / "xlsx_writer.py",
    "evaluation_benchmark": REPO_ROOT / "src" / "evaluation" / "evaluation_benchmark.py",
}


def _assert_module_provenance() -> None:
    """Fail loudly if any of the flat module names resolved to a file outside this repository."""
    shadowed = {}
    for name, expected in _EXPECTED_MODULE_FILES.items():
        module = sys.modules.get(name)
        imported = getattr(module, "__file__", None) if module is not None else None
        resolved = Path(imported).resolve() if imported else None
        if resolved != expected.resolve():
            shadowed[name] = {"expected": str(expected), "imported": str(resolved)}
    if shadowed:
        raise SystemExit(
            "A module was shadowed by another file of the same name on sys.path, so this run would "
            f"use the wrong definitions: {shadowed}"
        )


_assert_module_provenance()

REFERENCE_MONTH = config.FIT_MONTH
PERIOD = f"{REFERENCE_MONTH[:4]}-{REFERENCE_MONTH[4:]}"
TARGET_COLUMN = config.TARGET_COLUMN
COUNT_COLUMN = "claim_count"
DEVELOPMENT_SPLIT = "development"
SEALED_SPLIT = "sealed_holdout"

# The frozen model. `sealed_holdout_lock_202507.json` records the stratified rate table as the
# recommended estimator, and `assert_frozen_model` re-reads that rather than trusting this constant.
MODEL_ID = "stratified_rate_benchmark"
# The same version string the dashboard loader stamps (`dashboard/backend/load_neon.py`), so a row
# here and a row there can be matched on (model_id, model_version).
MODEL_VERSION = REFERENCE_MONTH

DEVELOPMENT_ORIGIN = "OOF_DEVELOPMENT"
SEALED_ORIGIN = "SEALED_HOLDOUT"
OBSERVED_EVIDENCE = "OBSERVED"
PREDICTED_EVIDENCE = "MODEL_PREDICTED"

# Inputs, all relative to --repo.
DATASET_REL = Path(f"data/interim/modeling_dataset_v2_{REFERENCE_MONTH}.csv")
SEGMENT_LABELS_REL = Path(f"assets/final_model/municipality_segment_labels_{REFERENCE_MONTH}.json")
DECISION_RULE_REL = Path(f"assets/model_comparison/results/decision_rule_preholdout_{REFERENCE_MONTH}.json")
SEALED_LOCK_REL = Path(f"assets/model_comparison/results/sealed_holdout_lock_{REFERENCE_MONTH}.json")
UNCERTAINTY_REL = Path(f"assets/final_model/uncertainty_{REFERENCE_MONTH}.json")
# Optional: supplies the municipality name. Absent in a bare checkout, and the build goes on without
# it rather than failing, because the code is the key and the name is a convenience.
EXPOSURE_NAMES_REL = Path(f"data/interim/beneficiary_exposure_north_{REFERENCE_MONTH}.csv")

# Outputs, all relative to --repo. The two deliverables are row-level, so they land in `outputs/`
# and the repository's `*.csv` / `*.xlsx` data-protection rules keep them out of Git. The run report
# carries no row-level data, so it goes where the project's other committed evidence lives.
CSV_REL = Path(f"outputs/prediction_base_{REFERENCE_MONTH}.csv")
XLSX_REL = Path(f"outputs/prediction_base_{REFERENCE_MONTH}.xlsx")
REPORT_REL = Path(f"assets/final_model/prediction_base_{REFERENCE_MONTH}.json")

DATA_SHEET = "prediction_base"
DICTIONARY_SHEET = "column_dictionary"

# The rate table is an exposure-weighted groupby, not an iterative solver, so its metrics are
# reproducible to the last bit on every platform the project builds on. The only model the dataset
# manifest records a cross-platform spread for is `poisson_regression`, which is not scored here.
# The tolerance is therefore numerical slack, not a model-reproduction allowance.
METRIC_TOLERANCE = 1e-9
# `predicted_expected_events` is a product of two floats; the identity is checked at float precision.
IDENTITY_ATOL = 1e-9
IDENTITY_RTOL = 1e-12

# The deliverable's column order. `BASE_COLUMNS` is also what the column dictionary must describe,
# one entry per column, which `assert_dictionary_describes_every_column` enforces in both directions.
BASE_COLUMNS = [
    "period",
    "reference_month",
    "municipality_code",
    "municipality_name",
    "state",
    "service",
    "age_bucket",
    "sex",
    "exposure_active_beneficiaries",
    "observed_claim_count",
    "observed_rate_per_1000",
    "predicted_rate_per_1000",
    "predicted_expected_events",
    "dispersion_low_rate_per_1000",
    "dispersion_high_rate_per_1000",
    "dispersion_status",
    "dispersion_covers_observed",
    "utilization_benchmark_gap",
    "utilization_benchmark_gap_events",
    "prediction_origin",
    "split",
    "oof_fold",
    "training_support_n",
    "training_support_exposure",
    "fallback_level",
    "out_of_support_flag",
    "segment_label",
    "observed_evidence_type",
    "predicted_evidence_type",
    "model_id",
    "model_version",
]

# The grain the partner filters on, and the key the uniqueness invariant uses.
GRAIN_COLUMNS = ["period", "municipality_code", "state", "service", "age_bucket", "sex"]


# --- inputs ------------------------------------------------------------------------------------
def load_dataset(repo: Path) -> pd.DataFrame:
    """Read the canonical V2 table, keeping the municipality code as text.

    The code is read as `str` so a leading zero survives; pandas would otherwise turn it into an
    integer and silently change the key the segment labels join on.
    """
    path = repo / DATASET_REL
    if not path.exists():
        raise SystemExit(
            f"Canonical dataset is missing ({DATASET_REL}); run `pixi run rebuild-modeling-v2`."
        )
    frame = pd.read_csv(path, dtype={GROUP_COLUMN: str})
    required = [
        GROUP_COLUMN, STATE_COLUMN, "category", "age_bucket", "SEXO",
        EXPOSURE_COLUMN, COUNT_COLUMN, TARGET_COLUMN, SPLIT_COLUMN,
    ]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise SystemExit(f"{DATASET_REL} is missing column(s) {missing}")
    unexpected = sorted(set(frame[SPLIT_COLUMN].unique()) - {DEVELOPMENT_SPLIT, SEALED_SPLIT})
    if unexpected:
        raise SystemExit(f"{DATASET_REL} carries unexpected split label(s) {unexpected}")
    return frame.reset_index(drop=True)


def load_segment_labels(repo: Path) -> pd.Series:
    """Municipality -> segment label, from the committed segmentation artifact.

    The labels are read, never recomputed: the segmentation (#178) is a frozen descriptive artifact,
    and re-deriving it here would risk two different S1/S2/S3 meanings in the same project.
    """
    path = repo / SEGMENT_LABELS_REL
    if not path.exists():
        raise SystemExit(
            f"Segment labels are missing ({SEGMENT_LABELS_REL}); run `pixi run segment-municipalities`."
        )
    records = json.loads(path.read_text(encoding="utf-8"))
    labels = pd.DataFrame(records)
    for column in (GROUP_COLUMN, "segment_label"):
        if column not in labels.columns:
            raise SystemExit(f"{SEGMENT_LABELS_REL} has no '{column}' column")
    labels[GROUP_COLUMN] = labels[GROUP_COLUMN].astype(str)
    if labels[GROUP_COLUMN].duplicated().any():
        raise SystemExit(f"{SEGMENT_LABELS_REL} labels a municipality more than once")
    return labels.set_index(GROUP_COLUMN)["segment_label"]


def load_municipality_names(repo: Path) -> pd.Series:
    """Municipality -> name, or an empty mapping when the git-ignored exposure table is absent.

    Municipality names are public geography (the confidentiality rule is about provider names, which
    this script never reads), and the dashboard loader maps them from the same file.
    """
    path = repo / EXPOSURE_NAMES_REL
    if not path.exists():
        return pd.Series(dtype=object)
    names = pd.read_csv(path, usecols=["CD_MUNICIPIO", "NM_MUNICIPIO"], dtype={"CD_MUNICIPIO": str})
    return (
        names.dropna().drop_duplicates("CD_MUNICIPIO").set_index("CD_MUNICIPIO")["NM_MUNICIPIO"]
    )


def load_frozen_evidence(repo: Path) -> dict:
    """The frozen numbers this build must reproduce, read from the immutable Artifact 7 files."""
    rule_path = repo / DECISION_RULE_REL
    lock_path = repo / SEALED_LOCK_REL
    uncertainty_path = repo / UNCERTAINTY_REL
    for path, task in (
        (rule_path, "reproduce-art7"),
        (lock_path, "evaluate-sealed-holdout"),
        (uncertainty_path, "uncertainty-202507"),
    ):
        if not path.exists():
            raise SystemExit(
                f"Frozen evidence is missing ({path.relative_to(repo)}); "
                f"it is produced by `pixi run {task}` and must exist before the prediction base."
            )
    rule = json.loads(rule_path.read_text(encoding="utf-8"))
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    uncertainty = json.loads(uncertainty_path.read_text(encoding="utf-8"))

    recommended = lock.get("holdout_decision", {}).get("recommended_estimator")
    if recommended != MODEL_ID:
        raise SystemExit(
            f"The sealed-holdout lock recommends {recommended!r}, but this script scores "
            f"{MODEL_ID!r}. The prediction base must carry the frozen model; it does not choose one."
        )
    if MODEL_ID not in lock.get("sealed_metrics", {}):
        raise SystemExit(f"{SEALED_LOCK_REL} pins no sealed metrics for {MODEL_ID!r}")

    return {
        "development_cv_test_mae": float(rule["benchmark_development_cv_test_mae"]),
        "sealed_metrics": {k: float(v) for k, v in lock["sealed_metrics"][MODEL_ID].items()},
        "sealed_n_rows": int(lock["n_rows"]),
        "sealed_n_municipalities": int(lock["n_municipalities"]),
        "primary_metric": str(rule["primary_metric"]),
        # The committed out-of-fold coverage of the same dispersion ranges. Reproducing it proves the
        # ranges attached here are the ones the uncertainty artifact already reports, rather than a
        # second, differently built band wearing the same column names.
        "oof_row_coverage": float(uncertainty["coverage"]["overall"]["row_coverage"]),
        "uncertainty_seed": int(uncertainty["seed"]),
        "uncertainty_n_draws": int(uncertainty["n_draws"]),
        "decision_rule_artifact": DECISION_RULE_REL.name,
        "sealed_lock_artifact": SEALED_LOCK_REL.name,
        "uncertainty_artifact": UNCERTAINTY_REL.name,
    }


# --- scoring ------------------------------------------------------------------------------------
def score_development_out_of_fold(development: pd.DataFrame):
    """Score every development row out of fold, with a range built from its own fold's training set.

    The folds come from `grouped_oof_evaluation`, so this build inherits that function's own guards
    (it raises on a sealed row before a single fit, and on a municipality that lands on both sides of
    a fold) instead of re-implementing them. Inside each fold the training municipalities produce
    three things and nothing else sees the held-out rows: the rate table that predicts them, the 200
    resampled tables behind their dispersion range, and the fold's own metric.

    Returns `(scored, folds, fold_level, summary)`, where `scored` carries the nine scoring-contract
    columns plus the three dispersion columns, indexed like `development`.
    """
    development = development.reset_index(drop=True)
    # Support is a property of how many municipalities feed a stratum, not of which fold held a row
    # out, so it is measured once over the whole development set -- as `oof_dispersion_coverage` does.
    support = unc.stratum_support(development, BENCHMARK_STRATUM_KEYS, GROUP_COLUMN)

    pieces: list[pd.DataFrame] = []
    folds = pd.Series(pd.NA, index=development.index, dtype="Int64")
    state = {"fold": 0}

    def fit_predict(train_idx, val_idx):
        fold = state["fold"]
        state["fold"] += 1
        train = development.iloc[train_idx]
        validation = development.iloc[val_idx]

        model = scoring.fit_rate_table(train, model_version=MODEL_VERSION)
        train_scored = scoring.predict(train, model, prediction_origin=DEVELOPMENT_ORIGIN)
        val_scored = scoring.predict(validation, model, prediction_origin=DEVELOPMENT_ORIGIN)

        dispersion = unc.per_stratum_dispersion_range(
            train, stratum_keys=BENCHMARK_STRATUM_KEYS, group_col=GROUP_COLUMN
        )
        ranged = unc.attach_dispersion_range(
            validation, dispersion, stratum_keys=BENCHMARK_STRATUM_KEYS, support=support
        )

        piece = val_scored.copy()
        for column in (unc.LOW_COLUMN, unc.HIGH_COLUMN, unc.STATUS_COLUMN):
            piece[column] = ranged[column].to_numpy()
        pieces.append(piece)
        folds.iloc[val_idx] = fold

        return (
            train_scored["predicted_rate_per_1000"].to_numpy(),
            val_scored["predicted_rate_per_1000"].to_numpy(),
        )

    fold_level, summary = grouped_oof_evaluation(
        fit_predict,
        development[TARGET_COLUMN],
        development[GROUP_COLUMN],
        development[EXPOSURE_COLUMN],
        n_splits=N_SPLITS,
        split=development[SPLIT_COLUMN],
    )

    scored = pd.concat(pieces).sort_index()
    if not scored.index.equals(development.index):
        raise AssertionError(
            "the out-of-fold pieces do not reconstruct the development rows exactly once; "
            "GroupKFold validation folds must partition the rows"
        )
    if folds.isna().any():
        raise AssertionError(
            f"{int(folds.isna().sum())} development row(s) never appeared in a validation fold"
        )
    return scored, folds, fold_level, summary


def score_sealed(development: pd.DataFrame, sealed: pd.DataFrame):
    """Score the sealed rows with a table fit on the development municipalities only.

    This reproduces the one-shot holdout evaluation's own recipe; it does not re-open the decision.
    Nothing is written to the lock, the lock is only read, and `assert_frozen_evidence` checks these
    rows against every metric it pins -- so a drift in the data or the recipe fails the build instead
    of quietly producing a different sealed column.
    """
    sealed = sealed.reset_index(drop=True)
    model = scoring.fit_rate_table(development, model_version=MODEL_VERSION)
    scored = scoring.predict(sealed, model, prediction_origin=SEALED_ORIGIN)

    dispersion = unc.per_stratum_dispersion_range(
        development, stratum_keys=BENCHMARK_STRATUM_KEYS, group_col=GROUP_COLUMN
    )
    support = unc.stratum_support(development, BENCHMARK_STRATUM_KEYS, GROUP_COLUMN)
    ranged = unc.attach_dispersion_range(
        sealed, dispersion, stratum_keys=BENCHMARK_STRATUM_KEYS, support=support
    )
    scored = scored.copy()
    for column in (unc.LOW_COLUMN, unc.HIGH_COLUMN, unc.STATUS_COLUMN):
        scored[column] = ranged[column].to_numpy()
    return scored, model


# --- assembly -----------------------------------------------------------------------------------
def _as_counts(name: str, values: np.ndarray) -> np.ndarray:
    """Return `values` as int64, raising rather than truncating if any is not a whole number.

    Used for the columns the dictionary types as counts (exposure, claim count, training-support
    exposure). All three are sums of whole things in the source data, so a fractional value means
    something upstream changed and should stop the build, not be silently rounded into the
    partner's table.
    """
    bad = ~np.isfinite(values) | (values != np.floor(values))
    if bad.any():
        first = int(np.flatnonzero(bad)[0])
        raise ValueError(
            f"{name}: {int(bad.sum())} value(s) are not whole numbers (first at row {first}: "
            f"{values[first]!r}); refusing to write a count column that would need rounding"
        )
    return values.astype(np.int64)


def build_base(
    frame: pd.DataFrame,
    segments: pd.Series,
    names: pd.Series,
    development_scored: pd.DataFrame,
    development_folds: pd.Series,
    sealed_scored: pd.DataFrame,
) -> pd.DataFrame:
    """Assemble the deliverable, recombining the two scored populations by their original position.

    Sealed rows are interleaved with development rows in the canonical table, not appended, so the
    pieces are put back by position. Doing it by a fresh `RangeIndex` would scramble the join.
    """
    development_mask = frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT
    development_positions = frame.index[development_mask]
    sealed_positions = frame.index[~development_mask]

    development_scored = development_scored.set_axis(development_positions)
    development_folds = development_folds.set_axis(development_positions)
    sealed_scored = sealed_scored.set_axis(sealed_positions)
    scored = pd.concat([development_scored, sealed_scored]).sort_index()
    if not scored.index.equals(frame.index):
        raise AssertionError("the scored pieces do not cover the canonical rows exactly once")

    folds = pd.Series(pd.NA, index=frame.index, dtype="Int64")
    folds.loc[development_positions] = development_folds

    # Rates and expected events are genuinely fractional, so they stay float. Exposure, the claim
    # count and the training-support exposure are counts of whole things, and the column dictionary
    # types them as counts, so they are emitted as integers rather than rendering "4.0" for four
    # claims. `_as_counts` refuses to truncate: a value that is not already whole is a data problem
    # and raises instead of being quietly rounded. The float copies below are only for arithmetic.
    exposure = frame[EXPOSURE_COLUMN].to_numpy(dtype=float)
    observed_rate = frame[TARGET_COLUMN].to_numpy(dtype=float)
    predicted_rate = scored["predicted_rate_per_1000"].to_numpy(dtype=float)
    observed_count = frame[COUNT_COLUMN].to_numpy(dtype=float)
    predicted_events = scored["predicted_expected_events"].to_numpy(dtype=float)

    base = pd.DataFrame({
        "period": PERIOD,
        "reference_month": REFERENCE_MONTH,
        "municipality_code": frame[GROUP_COLUMN].to_numpy(),
        "municipality_name": frame[GROUP_COLUMN].map(names).to_numpy() if len(names) else None,
        "state": frame[STATE_COLUMN].to_numpy(),
        "service": frame["category"].to_numpy(),
        "age_bucket": frame["age_bucket"].to_numpy(),
        "sex": frame["SEXO"].to_numpy(),
        "exposure_active_beneficiaries": _as_counts(EXPOSURE_COLUMN, exposure),
        "observed_claim_count": _as_counts(COUNT_COLUMN, observed_count),
        "observed_rate_per_1000": observed_rate,
        "predicted_rate_per_1000": predicted_rate,
        "predicted_expected_events": predicted_events,
        "dispersion_low_rate_per_1000": scored[unc.LOW_COLUMN].to_numpy(dtype=float),
        "dispersion_high_rate_per_1000": scored[unc.HIGH_COLUMN].to_numpy(dtype=float),
        "dispersion_status": scored[unc.STATUS_COLUMN].to_numpy(),
        # The honest reading of the range: did the band that never saw this row contain what the row
        # actually did? Reported per row so a user can filter on it instead of trusting an average.
        "dispersion_covers_observed": (
            (observed_rate >= scored[unc.LOW_COLUMN].to_numpy(dtype=float))
            & (observed_rate <= scored[unc.HIGH_COLUMN].to_numpy(dtype=float))
        ),
        # Observed minus predicted, the same sign convention the segmentation profile uses.
        "utilization_benchmark_gap": observed_rate - predicted_rate,
        "utilization_benchmark_gap_events": observed_count - predicted_events,
        "prediction_origin": scored["prediction_origin"].to_numpy(),
        "split": frame[SPLIT_COLUMN].to_numpy(),
        # Passed as a Series so the nullable Int64 dtype survives: sealed rows carry no fold, and a
        # plain numpy array would turn the whole column into floats and print "3.0" for fold 3.
        "oof_fold": folds,
        "training_support_n": scored["training_support_n"].to_numpy(),
        "training_support_exposure": _as_counts(
            "training_support_exposure",
            scored["training_support_exposure"].to_numpy(dtype=float),
        ),
        "fallback_level": scored["fallback_level"].to_numpy(),
        "out_of_support_flag": scored["out_of_support_flag"].to_numpy(),
        "segment_label": frame[GROUP_COLUMN].map(segments).to_numpy(),
        "observed_evidence_type": OBSERVED_EVIDENCE,
        "predicted_evidence_type": scored["evidence_type"].to_numpy(),
        "model_id": MODEL_ID,
        "model_version": scored["model_version"].to_numpy(),
    }, index=frame.index)
    return base[BASE_COLUMNS]


# --- column dictionary ---------------------------------------------------------------------------
def column_dictionary() -> pd.DataFrame:
    """One row per column of the deliverable: what it means, its unit, and where it came from.

    This is the `column_dictionary` sheet of the XLSX. It is written here rather than in a separate
    document so a column cannot be added to the table without a reader being told what it is:
    `assert_dictionary_describes_every_column` compares the two sets in both directions.
    """
    rows = [
        ("period", "text", "ISO year-month the row describes.",
         f"Derived from the fit month {REFERENCE_MONTH} in src/final_model/config.py."),
        ("reference_month", "text (YYYYMM)", "The same period as the project's machine key.",
         "src/final_model/config.py: FIT_MONTH."),
        ("municipality_code", "text (IBGE code)", "Municipality of the beneficiary.",
         "Dataset column CD_MUNICIPIO_BENEFICIARIO, kept as text so leading zeros survive."),
        ("municipality_name", "text", "Municipality name, blank when the name table is absent.",
         f"{EXPOSURE_NAMES_REL.name} (NM_MUNICIPIO); public geography, convenience only."),
        ("state", "text (UF)", "State of the beneficiary; one of the seven North Region states.",
         "Dataset column SG_UF_BENEFICIARIO. Also a model stratum key."),
        ("service", "text", "One of the five modeled breast-cancer service categories.",
         "Dataset column category. Also a model stratum key."),
        ("age_bucket", "text", "Age band; 'Unknown' is a preserved 'age unavailable' signal, not a band.",
         "Dataset column age_bucket. Also a model stratum key."),
        ("sex", "text", "Beneficiary sex as ANS records it.",
         "Dataset column SEXO. Also a model stratum key."),
        ("exposure_active_beneficiaries", "count", "Active beneficiaries behind the row: the denominator of every rate.",
         "Dataset column QT_BENEFICIARIO_ATIVO."),
        ("observed_claim_count", "count", "Claims observed in the period. A claims-based utilization proxy, never patients.",
         "Dataset column claim_count. OBSERVED evidence."),
        ("observed_rate_per_1000", "claims per 1,000 beneficiaries", "Observed utilization rate for the row.",
         "Dataset column rate_per_1000. OBSERVED evidence."),
        ("predicted_rate_per_1000", "claims per 1,000 beneficiaries", "Rate the frozen model predicts for the row.",
         "src/final_model/scoring.py predict(); exposure-weighted mean rate of the row's stratum."),
        ("predicted_expected_events", "claims", "Expected claims: predicted_rate_per_1000 / 1000 * exposure.",
         "src/final_model/scoring.py predict(); the identity is asserted on every build."),
        ("dispersion_low_rate_per_1000", "claims per 1,000 beneficiaries",
         "5th percentile of the rate across 200 municipality resamples. A dispersion range, NOT a confidence interval.",
         "src/final_model/uncertainty.py, seed 42, 200 draws."),
        ("dispersion_high_rate_per_1000", "claims per 1,000 beneficiaries",
         "95th percentile of the same draws. A dispersion range, NOT a confidence interval.",
         "src/final_model/uncertainty.py, seed 42, 200 draws."),
        ("dispersion_status", "text",
         "stratum = well-supported range; insufficient_support = too few municipalities to read as evidence; "
         "overall_fallback = no draw produced the stratum, so the overall-mean range is shown.",
         "src/final_model/uncertainty.py; support threshold is 3 municipalities."),
        ("dispersion_covers_observed", "boolean", "True when observed_rate_per_1000 falls inside the range.",
         "Computed here from the observed rate and the two bounds."),
        ("utilization_benchmark_gap", "claims per 1,000 beneficiaries",
         "observed_rate_per_1000 - predicted_rate_per_1000. Positive = the row used more than the model expects "
         "for its stratum. It is a gap against the model's expectation, NOT a measure of unmet demand.",
         "Computed here; same sign convention as the segmentation profile's gap_<service>."),
        ("utilization_benchmark_gap_events", "claims",
         "observed_claim_count - predicted_expected_events: the same gap on the volume scale.",
         "Computed here."),
        ("prediction_origin", "text",
         "How independent the prediction is. OOF_DEVELOPMENT = scored out of fold by a table that never saw this "
         "municipality. SEALED_HOLDOUT = scored by a table fit on development municipalities only. Never blank.",
         "src/final_model/scoring.py PREDICTION_ORIGINS."),
        ("split", "text", "development or sealed_holdout: which population the row belongs to.",
         "Dataset column split, carried from the locked municipality split manifest."),
        ("oof_fold", "integer or blank",
         "Municipality-grouped fold that held this row out. Blank on sealed rows, which are not part of the folds.",
         "evaluation_benchmark.grouped_oof_evaluation, 5 folds."),
        ("training_support_n", "count", "Rows behind the stratum in the table that predicted this row.",
         "src/final_model/scoring.py predict(). Support flag."),
        ("training_support_exposure", "count", "Exposure behind that stratum in the same table.",
         "src/final_model/scoring.py predict(). Support flag."),
        ("fallback_level", "text",
         "stratum = the row's stratum was present in training; table_mean = it was not, so the table's mean rate was used.",
         "src/final_model/scoring.py predict(). Support flag."),
        ("out_of_support_flag", "boolean",
         "True when the stratum was unseen in training or the exposure is zero: read the prediction with care.",
         "src/final_model/scoring.py predict(). Support flag."),
        ("segment_label", "text", "Descriptive municipality segment (S1/S2/S3) from the frozen KMeans segmentation.",
         f"{SEGMENT_LABELS_REL.name}; read, never recomputed. Descriptive, not a predictor."),
        ("observed_evidence_type", "text", "Always OBSERVED: the observed count and rate are measurements.",
         "src/final_model/scoring.py EVIDENCE_TYPES."),
        ("predicted_evidence_type", "text", "Always MODEL_PREDICTED: the predicted columns come from the model.",
         "src/final_model/scoring.py EVIDENCE_TYPES."),
        ("model_id", "text", "The frozen estimator: the stratified rate table recommended by the sealed holdout.",
         f"{SEALED_LOCK_REL.name}: holdout_decision.recommended_estimator."),
        ("model_version", "text", "Version of the frozen model: the month its recipe was fixed on.",
         "src/final_model/config.py FIT_MONTH; matches the dashboard loader's MODEL_VERSION."),
    ]
    return pd.DataFrame(rows, columns=["column", "type_or_unit", "meaning", "source"])


# --- invariants ----------------------------------------------------------------------------------
class InvariantError(AssertionError):
    """A scoring invariant was violated; the build must not produce a deliverable."""


def _check(results: list[dict], name: str, ok: bool, detail: str) -> None:
    results.append({"invariant": name, "passed": bool(ok), "detail": detail})
    if not ok:
        raise InvariantError(f"{name}: {detail}")


def assert_grain(base: pd.DataFrame, results: list[dict]) -> None:
    """Exactly one row per period x municipality x state x service x age x sex, and no key missing."""
    duplicated = int(base.duplicated(subset=GRAIN_COLUMNS).sum())
    _check(results, "grain_is_unique", duplicated == 0,
           f"{duplicated} duplicate row(s) on {GRAIN_COLUMNS}")
    blank = {column: int(base[column].isna().sum()) for column in GRAIN_COLUMNS}
    offenders = {k: v for k, v in blank.items() if v}
    _check(results, "grain_keys_are_present", not offenders,
           f"missing grain key(s): {offenders}" if offenders else f"{len(base):,} rows keyed")


def assert_prediction_origin(base: pd.DataFrame, results: list[dict]) -> None:
    """Out-of-fold on every development row, sealed on every sealed row, nothing blank, nothing else."""
    missing = int(base["prediction_origin"].isna().sum())
    _check(results, "prediction_origin_is_never_blank", missing == 0,
           f"{missing} row(s) carry no prediction_origin")

    expected = base["split"].map({DEVELOPMENT_SPLIT: DEVELOPMENT_ORIGIN, SEALED_SPLIT: SEALED_ORIGIN})
    wrong = int((base["prediction_origin"] != expected).sum())
    counts = base.groupby("split")["prediction_origin"].agg(lambda s: sorted(set(s))).to_dict()
    _check(results, "prediction_origin_matches_split", wrong == 0,
           f"{wrong} row(s) disagree with their split; observed {counts}")

    unknown = sorted(set(base["prediction_origin"]) - set(scoring.PREDICTION_ORIGINS))
    _check(results, "prediction_origin_is_a_declared_value", not unknown,
           f"undeclared origin(s) {unknown}" if unknown else f"{counts}")


def assert_scoring_contract(base: pd.DataFrame, results: list[dict]) -> None:
    """The invariants `src/final_model/scoring.py` states, re-checked on the assembled table."""
    exposure = base["exposure_active_beneficiaries"].to_numpy(dtype=float)
    rate = base["predicted_rate_per_1000"].to_numpy(dtype=float)
    events = base["predicted_expected_events"].to_numpy(dtype=float)

    expected = rate / scoring.RATE_SCALE * exposure
    close = np.isclose(events, expected, atol=IDENTITY_ATOL, rtol=IDENTITY_RTOL)
    _check(results, "expected_events_follow_the_formula", bool(close.all()),
           f"{int((~close).sum())} row(s) break predicted_rate/1000 * exposure"
           if not close.all() else "predicted_rate_per_1000 / 1000 * exposure on every row")

    for name, values in (("predicted_rate_per_1000", rate), ("predicted_expected_events", events)):
        bad = ~np.isfinite(values) | (values < 0)
        _check(results, f"{name}_is_finite_and_non_negative", not bad.any(),
               f"{int(bad.sum())} value(s) are non-finite or negative"
               if bad.any() else f"min {values.min():.6f}, max {values.max():.6f}")

    zero = exposure == 0
    zero_ok = bool((events[zero] == 0).all()) if zero.any() else True
    _check(results, "zero_exposure_expects_zero_events", zero_ok,
           f"{int(zero.sum()):,} zero-exposure row(s), all with zero expected events"
           if zero_ok else "a zero-exposure row carries non-zero expected events")

    flagged = base["out_of_support_flag"].to_numpy(dtype=bool)
    should_flag = (base["fallback_level"] == scoring.FALLBACK_TABLE_MEAN).to_numpy() | zero
    _check(results, "out_of_support_flag_agrees_with_fallback_and_exposure",
           bool((flagged == should_flag).all()),
           f"{int((flagged != should_flag).sum())} row(s) disagree"
           if (flagged != should_flag).any() else f"{int(flagged.sum()):,} flagged row(s)")

    levels = sorted(set(base["fallback_level"]) - {scoring.FALLBACK_STRATUM, scoring.FALLBACK_TABLE_MEAN})
    _check(results, "fallback_level_is_a_declared_value", not levels,
           f"undeclared fallback level(s) {levels}" if levels else
           str(base["fallback_level"].value_counts().to_dict()))


def assert_gap_definition(base: pd.DataFrame, results: list[dict]) -> None:
    """The gap columns are exactly observed minus predicted, on both scales."""
    for column, observed, predicted in (
        ("utilization_benchmark_gap", "observed_rate_per_1000", "predicted_rate_per_1000"),
        ("utilization_benchmark_gap_events", "observed_claim_count", "predicted_expected_events"),
    ):
        expected = base[observed].to_numpy(dtype=float) - base[predicted].to_numpy(dtype=float)
        close = np.isclose(base[column].to_numpy(dtype=float), expected,
                           atol=IDENTITY_ATOL, rtol=IDENTITY_RTOL)
        _check(results, f"{column}_is_observed_minus_predicted", bool(close.all()),
               f"{int((~close).sum())} row(s) disagree" if not close.all()
               else f"{observed} - {predicted} on every row")


def assert_dispersion(base: pd.DataFrame, results: list[dict]) -> None:
    """Every row carries an ordered, present range and a declared status."""
    low = base["dispersion_low_rate_per_1000"].to_numpy(dtype=float)
    high = base["dispersion_high_rate_per_1000"].to_numpy(dtype=float)
    present = np.isfinite(low) & np.isfinite(high)
    _check(results, "dispersion_bounds_are_present", bool(present.all()),
           f"{int((~present).sum())} row(s) have a missing bound"
           if not present.all() else f"{len(base):,} rows bounded")
    ordered = low <= high
    _check(results, "dispersion_low_does_not_exceed_high", bool(ordered.all()),
           f"{int((~ordered).sum())} row(s) have low > high" if not ordered.all()
           else f"widths {float((high - low).min()):.4f} to {float((high - low).max()):.4f}")

    declared = {unc.STRATUM_LEVEL, unc.OVERALL_FALLBACK, unc.INSUFFICIENT_SUPPORT}
    unknown = sorted(set(base["dispersion_status"]) - declared)
    _check(results, "dispersion_status_is_a_declared_value", not unknown,
           f"undeclared status(es) {unknown}" if unknown
           else str(base["dispersion_status"].value_counts().to_dict()))


def assert_holdout_boundary(
    frame: pd.DataFrame, base: pd.DataFrame, sealed_model, results: list[dict]
) -> None:
    """No sealed municipality fed a fitted table, and the two populations do not overlap."""
    development = set(frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT, GROUP_COLUMN])
    sealed = set(frame.loc[frame[SPLIT_COLUMN] == SEALED_SPLIT, GROUP_COLUMN])
    leak = development & sealed
    _check(results, "development_and_sealed_municipalities_are_disjoint", not leak,
           f"{len(leak)} municipality(ies) on both sides" if leak
           else f"{len(development)} development, {len(sealed)} sealed")

    # The sealed-row table is fit on development rows only, which `fit_rate_table` itself refuses to
    # violate. Re-checking its support here proves the frozen boundary from the fitted object.
    fitted_rows = int(sealed_model.support["n_rows"].sum())
    development_rows = int((frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT).sum())
    _check(results, "sealed_table_was_fit_on_development_rows_only",
           fitted_rows == development_rows,
           f"the sealed table was fit on {fitted_rows:,} rows, development has {development_rows:,}")

    sealed_rows = base.loc[base["split"] == SEALED_SPLIT]
    _check(results, "sealed_rows_are_not_in_any_fold", bool(sealed_rows["oof_fold"].isna().all()),
           f"{int(sealed_rows['oof_fold'].notna().sum())} sealed row(s) carry a fold"
           if sealed_rows["oof_fold"].notna().any() else f"{len(sealed_rows):,} sealed rows, no fold")


def assert_row_coverage(frame: pd.DataFrame, base: pd.DataFrame, results: list[dict]) -> None:
    """The deliverable has one row for each canonical row: nothing dropped, nothing invented."""
    _check(results, "every_canonical_row_is_present", len(base) == len(frame),
           f"base has {len(base):,} rows, dataset has {len(frame):,}")
    counts = base["split"].value_counts().to_dict()
    expected = frame[SPLIT_COLUMN].value_counts().to_dict()
    _check(results, "split_counts_are_preserved", counts == expected,
           f"base {counts} vs dataset {expected}")
    missing = int(base["segment_label"].isna().sum())
    _check(results, "every_row_has_a_segment", missing == 0,
           f"{missing} row(s) have no segment label"
           if missing else str(base["segment_label"].value_counts().to_dict()))


def assert_frozen_evidence(
    base: pd.DataFrame, fold_level: pd.DataFrame, frozen: dict, results: list[dict]
) -> None:
    """The out-of-fold and sealed numbers reproduce the frozen Artifact 7 evidence.

    This is the invariant that proves the frozen model and the sealed-holdout definition are
    unchanged. Two different statistics are involved and neither is a recomputation of the other:
    `cv_test_mae` is the mean over the five folds of each fold's own validation metric, which is what
    the model comparison froze, while the sealed metrics are computed once over all sealed rows.
    """
    recomputed = float(fold_level["val_mae"].mean())
    expected = frozen["development_cv_test_mae"]
    delta = abs(recomputed - expected)
    _check(results, "out_of_fold_metric_reproduces_the_frozen_development_value",
           delta <= METRIC_TOLERANCE,
           f"fold-mean exposure-weighted MAE {recomputed:.16f} vs frozen {expected:.16f} "
           f"(delta {delta:.2e}, tolerance {METRIC_TOLERANCE:g})")

    sealed = base.loc[base["split"] == SEALED_SPLIT]
    metrics = compute_metrics(
        sealed["observed_rate_per_1000"].to_numpy(dtype=float),
        sealed["predicted_rate_per_1000"].to_numpy(dtype=float),
        exposure=sealed["exposure_active_beneficiaries"].to_numpy(dtype=float),
    )
    # Every metric the lock pins must actually be recomputable. A pinned name that `compute_metrics`
    # does not produce -- because it was renamed, or dropped from the metric set -- would otherwise
    # be skipped while the check below still claimed that all of them matched, which would let the
    # frozen evidence drift unverified. So the unrecomputable ones are collected and failed on their
    # own, before anything is said about agreement.
    drifted = {}
    unrecomputable = {}
    compared = []
    for locked_name, locked_value in frozen["sealed_metrics"].items():
        metric = locked_name.removeprefix("sealed_")
        if metric not in metrics:
            unrecomputable[locked_name] = sorted(metrics)
            continue
        compared.append(metric)
        gap = abs(float(metrics[metric]) - locked_value)
        if gap > METRIC_TOLERANCE:
            drifted[metric] = {"recomputed": float(metrics[metric]), "locked": locked_value, "delta": gap}

    pinned = len(frozen["sealed_metrics"])
    _check(results, "every_pinned_sealed_metric_can_be_recomputed", not unrecomputable,
           f"{len(unrecomputable)} of {pinned} metric(s) pinned in "
           f"{frozen['sealed_lock_artifact']} are not produced by compute_metrics, so they cannot "
           f"be verified: {unrecomputable}" if unrecomputable
           else f"all {pinned} pinned metric(s) are produced by compute_metrics")

    _check(results, "sealed_metrics_reproduce_the_sealed_holdout_lock", not drifted,
           f"drift against {frozen['sealed_lock_artifact']}: {drifted}" if drifted
           else f"all {len(compared)} of {pinned} pinned metric(s) match within "
                f"{METRIC_TOLERANCE:g} ({', '.join(sorted(compared))})")

    # The dispersion draws must also be the frozen ones: same seed, same draw count, and the same
    # out-of-fold coverage the uncertainty artifact committed.
    _check(results, "dispersion_draws_use_the_frozen_seed_and_count",
           unc.SEED == frozen["uncertainty_seed"] and unc.N_DRAWS == frozen["uncertainty_n_draws"],
           f"seed {unc.SEED} / {unc.N_DRAWS} draws vs frozen "
           f"{frozen['uncertainty_seed']} / {frozen['uncertainty_n_draws']}")

    development = base.loc[base["split"] == DEVELOPMENT_SPLIT]
    coverage = float(development["dispersion_covers_observed"].mean())
    coverage_delta = abs(coverage - frozen["oof_row_coverage"])
    _check(results, "out_of_fold_coverage_reproduces_the_uncertainty_artifact",
           coverage_delta <= METRIC_TOLERANCE,
           f"out-of-fold row coverage {coverage:.16f} vs frozen {frozen['oof_row_coverage']:.16f} "
           f"(delta {coverage_delta:.2e}, from {frozen['uncertainty_artifact']})")

    _check(results, "sealed_population_matches_the_lock",
           len(sealed) == frozen["sealed_n_rows"]
           and sealed["municipality_code"].nunique() == frozen["sealed_n_municipalities"],
           f"{len(sealed):,} rows / {sealed['municipality_code'].nunique()} municipalities vs "
           f"locked {frozen['sealed_n_rows']:,} / {frozen['sealed_n_municipalities']}")


def assert_dictionary_describes_every_column(
    base: pd.DataFrame, dictionary: pd.DataFrame, results: list[dict]
) -> None:
    """The dictionary covers every column of the table, once, and describes nothing that is absent."""
    described = list(dictionary["column"])
    duplicated = sorted({name for name in described if described.count(name) > 1})
    _check(results, "dictionary_describes_each_column_once", not duplicated,
           f"described more than once: {duplicated}" if duplicated else f"{len(described)} entries")

    undocumented = [column for column in base.columns if column not in set(described)]
    _check(results, "dictionary_covers_every_column", not undocumented,
           f"undocumented column(s): {undocumented}" if undocumented
           else f"all {len(base.columns)} columns documented")

    phantom = [name for name in described if name not in set(base.columns)]
    _check(results, "dictionary_describes_no_absent_column", not phantom,
           f"described but not in the table: {phantom}" if phantom else "no phantom entries")

    blank = [
        column for column in ("type_or_unit", "meaning", "source")
        if dictionary[column].astype(str).str.strip().eq("").any()
    ]
    _check(results, "dictionary_entries_are_filled_in", not blank,
           f"blank value(s) in {blank}" if blank else "every entry has a type, meaning and source")


def assert_outputs_agree(
    csv_path: Path, xlsx_path: Path, base: pd.DataFrame, results: list[dict]
) -> None:
    """Re-read both files and check each one carries the table that was built.

    Both files are compared against `base`, not merely against each other: two files written from
    the same frame would agree even if the writers had corrupted them in the same way, so agreeing
    with each other is the weaker statement. Checking each against the in-memory table gives the
    CSV/XLSX agreement for free and catches a writer that loses a value.

    The XLSX is parsed back out of its own XML rather than trusted, so this is a statement about the
    bytes on disk. Everything is compared as text, which is the only representation the two formats
    share: the CSV has nothing else, and `_csv_text` renders an XLSX cell the way pandas would.
    """
    expected = pd.DataFrame(
        [[_csv_text(value) for value in row]
         for row in base.to_numpy(dtype=object, na_value=None)],
        columns=list(base.columns),
    )

    reread = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    _check(results, "csv_has_the_expected_shape", list(reread.columns) == list(base.columns)
           and len(reread) == len(base),
           f"csv is {reread.shape} with columns {list(reread.columns)[:4]}..., "
           f"expected {base.shape}")

    headers, rows = xlsx_writer.read_sheet(xlsx_path, DATA_SHEET)
    _check(results, "xlsx_data_sheet_has_the_expected_shape",
           headers == list(base.columns) and len(rows) == len(base),
           f"xlsx sheet is {len(rows)}x{len(headers)}, expected {base.shape}")

    sheet_names = xlsx_writer.sheet_names(xlsx_path)
    _check(results, "xlsx_carries_the_column_dictionary_sheet", DICTIONARY_SHEET in sheet_names,
           f"sheets are {sheet_names}")

    written = pd.DataFrame(
        [[_csv_text(value) for value in row] for row in rows], columns=headers
    )
    for label, actual in (("csv", reread), ("xlsx", written)):
        mismatches = []
        for column in base.columns:
            differing = actual[column].to_numpy() != expected[column].to_numpy()
            if differing.any():
                first = int(np.flatnonzero(differing)[0])
                mismatches.append({
                    "column": column,
                    "n_differing": int(differing.sum()),
                    "first_row": first,
                    "in_file": actual[column].iloc[first],
                    "in_table": expected[column].iloc[first],
                })
        _check(results, f"{label}_matches_the_table_that_was_built", not mismatches,
               f"{len(mismatches)} column(s) differ: {mismatches[:3]}" if mismatches
               else f"{len(base):,} rows x {len(base.columns)} columns match")

    # Implied by the two checks above, and asserted in its own right because it is the acceptance
    # criterion a reader of this script will look for.
    differing_columns = [
        column for column in base.columns
        if (reread[column].to_numpy() != written[column].to_numpy()).any()
    ]
    _check(results, "csv_and_xlsx_carry_the_same_data", not differing_columns,
           f"column(s) differ between the files: {differing_columns[:5]}" if differing_columns
           else f"{len(base):,} rows x {len(base.columns)} columns identical in both files")


def _csv_text(value) -> str:
    """Render a cell the way `DataFrame.to_csv` renders it, so the two files can be compared.

    `repr` is what pandas writes for a float, including the trailing `.0` on an integral one, so a
    float column must keep it: normalising 340.0 to "340" here would make the comparison pass
    against a CSV that says something else.
    """
    if value is None:
        return ""
    # bool before int, as in the writer: `True` is an `int` and would render as "1".
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, float):
        return "" if value != value else repr(value)
    return str(value)


def run_invariants(
    frame: pd.DataFrame,
    base: pd.DataFrame,
    dictionary: pd.DataFrame,
    sealed_model,
    fold_level: pd.DataFrame | None = None,
    frozen: dict | None = None,
) -> list[dict]:
    """Every invariant, in order. Raises `InvariantError` on the first violation."""
    results: list[dict] = []
    assert_row_coverage(frame, base, results)
    assert_grain(base, results)
    assert_prediction_origin(base, results)
    assert_holdout_boundary(frame, base, sealed_model, results)
    assert_scoring_contract(base, results)
    assert_gap_definition(base, results)
    assert_dispersion(base, results)
    assert_dictionary_describes_every_column(base, dictionary, results)
    if fold_level is not None and frozen is not None:
        assert_frozen_evidence(base, fold_level, frozen, results)
    return results


# --- outputs -------------------------------------------------------------------------------------
def write_outputs(repo: Path, base: pd.DataFrame, dictionary: pd.DataFrame):
    """Write the CSV and the two-sheet XLSX, and return their paths."""
    csv_path = repo / CSV_REL
    xlsx_path = repo / XLSX_REL
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    base.to_csv(csv_path, index=False)
    xlsx_writer.write_workbook(xlsx_path, {DATA_SHEET: base, DICTIONARY_SHEET: dictionary})
    return csv_path, xlsx_path


def _discard_outputs(*paths: Path) -> None:
    """Remove the deliverables this run wrote, used only when a file-level invariant fails.

    Scoped deliberately to the paths the caller just created in this run: the point is that a table
    which failed its own checks must not be left where a reader would trust it.
    """
    for path in paths:
        try:
            path.unlink(missing_ok=True)
        except OSError as error:  # pragma: no cover - the original failure matters more
            print(f"  warning: could not remove {path} after a failed check ({error})")


def write_report(
    repo: Path, base: pd.DataFrame, fold_level: pd.DataFrame, summary: dict,
    frozen: dict, results: list[dict],
) -> Path:
    """A small machine-readable run report: no row-level data, so it is safe to commit."""
    sealed = base.loc[base["split"] == SEALED_SPLIT]
    development = base.loc[base["split"] == DEVELOPMENT_SPLIT]
    report = {
        "artifact": "prediction_base",
        "reference_month": REFERENCE_MONTH,
        "period": PERIOD,
        "model": {"model_id": MODEL_ID, "model_version": MODEL_VERSION,
                  "source": frozen["sealed_lock_artifact"], "refit_or_retuned": False,
                  "read_only_inputs": [frozen["decision_rule_artifact"],
                                       frozen["sealed_lock_artifact"],
                                       frozen["uncertainty_artifact"]]},
        "grain": GRAIN_COLUMNS,
        "rows": {
            "total": int(len(base)),
            "development_out_of_fold": int(len(development)),
            "sealed_holdout": int(len(sealed)),
            "municipalities": int(base["municipality_code"].nunique()),
        },
        "prediction_origin": base["prediction_origin"].value_counts().to_dict(),
        "support": {
            "out_of_support_rows": int(base["out_of_support_flag"].sum()),
            "fallback_level": base["fallback_level"].value_counts().to_dict(),
            "dispersion_status": base["dispersion_status"].value_counts().to_dict(),
        },
        "dispersion_covers_observed_share": {
            DEVELOPMENT_ORIGIN: float(development["dispersion_covers_observed"].mean()),
            SEALED_ORIGIN: float(sealed["dispersion_covers_observed"].mean()),
        },
        "metrics": {
            "primary_metric": frozen["primary_metric"],
            "development_fold_mean": float(fold_level["val_mae"].mean()),
            "development_fold_mean_frozen": frozen["development_cv_test_mae"],
            "development_cv_mae_std": float(summary["cv_mae_std"]),
            # Recomputed here from the sealed rows of this build, not copied from the lock: the
            # invariant above is what establishes that the two agree.
            "sealed_recomputed": {
                name: float(value)
                for name, value in compute_metrics(
                    sealed["observed_rate_per_1000"].to_numpy(dtype=float),
                    sealed["predicted_rate_per_1000"].to_numpy(dtype=float),
                    exposure=sealed["exposure_active_beneficiaries"].to_numpy(dtype=float),
                ).items()
            },
            "sealed_locked": {
                name.removeprefix("sealed_"): value
                for name, value in frozen["sealed_metrics"].items()
            },
        },
        "uncertainty": {"seed": unc.SEED, "n_draws": unc.N_DRAWS,
                        "percentiles": [unc.LOWER_PERCENTILE, unc.UPPER_PERCENTILE],
                        "label": unc.DISPERSION_LABEL,
                        "oof_row_coverage": float(development["dispersion_covers_observed"].mean()),
                        "oof_row_coverage_frozen": frozen["oof_row_coverage"],
                        "source": frozen["uncertainty_artifact"]},
        "invariants": results,
        "outputs": {"csv": CSV_REL.as_posix(), "xlsx": XLSX_REL.as_posix(),
                    "sheets": [DATA_SHEET, DICTIONARY_SHEET]},
        "not_claimed": [
            "patients: the target is a claims-based utilization proxy",
            "unmet demand: utilization_benchmark_gap is a gap against the model's expectation",
            "a confidence interval: the bounds are a municipality-resampling dispersion range",
        ],
    }
    path = repo / REPORT_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return path


# --- selfcheck -----------------------------------------------------------------------------------
def _synthetic_frame() -> pd.DataFrame:
    """A small development + sealed table shaped like the canonical one. Reads no project data."""
    strata = pd.MultiIndex.from_product(
        [["AC", "AM"], ["breast_imaging", "radiotherapy"], ["<40", "40-49"], ["Feminino", "Masculino"]],
        names=BENCHMARK_STRATUM_KEYS,
    ).to_frame(index=False)
    rng = np.random.default_rng(0)
    frames = []
    # Enough municipalities for GroupKFold(5) on the development side, plus a sealed pair.
    for index in range(12):
        split = SEALED_SPLIT if index >= 10 else DEVELOPMENT_SPLIT
        piece = strata.assign(**{GROUP_COLUMN: f"{index:06d}", SPLIT_COLUMN: split})
        piece[EXPOSURE_COLUMN] = rng.integers(0, 400, len(piece)).astype(float)
        piece[TARGET_COLUMN] = rng.gamma(2.0, 2.0, len(piece))
        piece[COUNT_COLUMN] = (piece[TARGET_COLUMN] / 1000 * piece[EXPOSURE_COLUMN]).round()
        frames.append(piece)
    return pd.concat(frames, ignore_index=True)


def _selfcheck() -> int:
    """Build a prediction base from synthetic data and run every data-independent invariant.

    The two frozen-evidence invariants are left out, because there is no frozen evidence for
    synthetic data; everything structural -- grain, origins, the scoring contract, the gap identity,
    the dispersion range, the dictionary and the CSV/XLSX agreement -- runs exactly as it does on a
    real build, writing to a temporary directory.
    """
    import tempfile

    frame = _synthetic_frame()
    development = frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT].reset_index(drop=True)
    sealed = frame.loc[frame[SPLIT_COLUMN] == SEALED_SPLIT].reset_index(drop=True)

    # 12 draws keeps the selfcheck quick; the range's shape is what is under test, not its precision.
    draws = 12
    original = unc.N_DRAWS
    try:
        unc.N_DRAWS = draws
        development_scored, folds, _, _ = score_development_out_of_fold(development)
        sealed_scored, sealed_model = score_sealed(development, sealed)
    finally:
        unc.N_DRAWS = original

    segments = pd.Series(
        {code: "S1" for code in frame[GROUP_COLUMN].unique()}, name="segment_label"
    )
    base = build_base(
        frame, segments, pd.Series(dtype=object), development_scored, folds, sealed_scored
    )
    dictionary = column_dictionary()

    with tempfile.TemporaryDirectory() as directory:
        repo = Path(directory)
        results = run_invariants(frame, base, dictionary, sealed_model)
        csv_path, xlsx_path = write_outputs(repo, base, dictionary)
        assert_outputs_agree(csv_path, xlsx_path, base, results)

    print(f"build_prediction_base selfcheck: {len(results)} invariant(s) passed on "
          f"{len(base)} synthetic rows ({draws} dispersion draws)")
    for result in results:
        print(f"  PASS  {result['invariant']}")
    return 0


# --- entry point ---------------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=REPO_ROOT, help="repository root")
    parser.add_argument("--selfcheck", action="store_true",
                        help="run the invariants against synthetic data; reads no project data")
    args = parser.parse_args()
    if args.selfcheck:
        return _selfcheck()

    repo = args.repo.resolve()
    frame = load_dataset(repo)
    segments = load_segment_labels(repo)
    names = load_municipality_names(repo)
    frozen = load_frozen_evidence(repo)

    development = frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT].reset_index(drop=True)
    sealed = frame.loc[frame[SPLIT_COLUMN] == SEALED_SPLIT].reset_index(drop=True)
    if development.empty or sealed.empty:
        raise SystemExit("the development/sealed split looks broken; both populations must be present")

    print(f"Prediction base for {PERIOD} -- frozen model {MODEL_ID} v{MODEL_VERSION}")
    print(f"  development : {len(development):,} rows / "
          f"{development[GROUP_COLUMN].nunique()} municipalities -> {DEVELOPMENT_ORIGIN}")
    print(f"  sealed      : {len(sealed):,} rows / "
          f"{sealed[GROUP_COLUMN].nunique()} municipalities -> {SEALED_ORIGIN}")
    print(f"  dispersion  : {unc.N_DRAWS} draws, seed {unc.SEED}, "
          f"{unc.LOWER_PERCENTILE:g}/{unc.UPPER_PERCENTILE:g} percentiles")

    development_scored, folds, fold_level, summary = score_development_out_of_fold(development)
    sealed_scored, sealed_model = score_sealed(development, sealed)

    base = build_base(frame, segments, names, development_scored, folds, sealed_scored)
    dictionary = column_dictionary()

    # Everything that can be checked in memory is checked before anything is written, so a violated
    # invariant leaves no file behind at all. The two file-level invariants necessarily run after the
    # write, and `_discard_outputs` removes what this run just produced if either of them fails:
    # a table that failed its own checks must not be sitting in `outputs/` for someone to pick up.
    results = run_invariants(frame, base, dictionary, sealed_model, fold_level, frozen)
    csv_path, xlsx_path = write_outputs(repo, base, dictionary)
    try:
        assert_outputs_agree(csv_path, xlsx_path, base, results)
    except BaseException:
        _discard_outputs(csv_path, xlsx_path)
        raise
    report_path = write_report(repo, base, fold_level, summary, frozen, results)

    print()
    print(f"Scoring invariants ({len(results)} checked, all passed):")
    for result in results:
        print(f"  PASS  {result['invariant']}: {result['detail']}")
    print()
    print(f"  csv    -> {csv_path.relative_to(repo)} ({len(base):,} rows x {len(base.columns)} columns)")
    print(f"  xlsx   -> {xlsx_path.relative_to(repo)} "
          f"(sheets: {DATA_SHEET}, {DICTIONARY_SHEET})")
    print(f"  report -> {report_path.relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
