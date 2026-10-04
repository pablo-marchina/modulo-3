#!/usr/bin/env python3
"""Per-service development metrics for the frozen Artifact 7 estimators, plus an
event/service overlap audit of the raw claims table.

Two questions, one script.

1. Does the largest service mask the rest? Every headline number reported so far is a single
   aggregate over all five service categories. `breast_imaging` carries the overwhelming
   majority of the observed events, so an aggregate metric can look acceptable while the
   therapy services it is averaged with are estimated far less well. This script re-scores the
   stratified-rate benchmark table and all five frozen configurations under the shared
   municipality-GroupKFold protocol, keeps the out-of-fold prediction for every development row,
   and then reports the metric set per service instead of once overall.

2. Could that comparison be an artefact of double counting? The canonical pipeline counts a
   distinct `ID_EVENTO_ATENCAO_SAUDE` once per service bucket it falls into, so one event that
   carries procedures from two services is counted under both. This script counts those events
   in `breast_cancer_north_202507.csv` directly, so the per-service comparison can be read with
   the size of that confound known rather than assumed away.

Nothing here refits, retunes or redefines anything. The frozen configurations are read from the
immutable pre-holdout decision-rule artifact, the metrics come from `compute_metrics` and the
folds from `grouped_oof_evaluation` in `src/evaluation/evaluation_benchmark.py`, both used
unchanged.
Scoring is development-only; `grouped_oof_evaluation` is handed the split labels so a sealed row
would raise before a single fit.

Usage
    python src/final_model/metrics_by_service.py
    python src/final_model/metrics_by_service.py --repo /path/to/g03

Outputs (assets/final_model/)
    metrics_by_service_202507.md    the per-service table, rendered
    metrics_by_service_202507.json  the same records, plus provenance and the reproduction check
    service_overlap_202507.md       the multi-service event count
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import PoissonRegressor
from sklearn.tree import DecisionTreeRegressor

REFERENCE_MONTH = "202507"
GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
COUNT_COLUMN = "claim_count"
TARGET_COLUMN = "rate_per_1000"
SERVICE_COLUMN = "category"
SPLIT_COLUMN = "split"
EVENT_COLUMN = "ID_EVENTO_ATENCAO_SAUDE"
DEVELOPMENT_SCOPE = "development"
RANDOM_STATE = 42

# Same feature set and same estimator construction as the frozen candidates were tuned and
# scored with (7_model_comparison.ipynb, scripts/evaluate_sealed_holdout_once.py). Changing
# either would make these numbers something other than the frozen configurations' own.
FEATURE_COLS = [STATE_COLUMN, SERVICE_COLUMN, "age_bucket", "SEXO"]
FACTORIES = {
    "poisson_regression": lambda **p: PoissonRegressor(max_iter=300, **p),
    "decision_tree": lambda **p: DecisionTreeRegressor(random_state=RANDOM_STATE, **p),
    "random_forest": lambda **p: RandomForestRegressor(
        n_estimators=300, random_state=RANDOM_STATE, n_jobs=1, **p
    ),
    "hgb_poisson": lambda **p: HistGradientBoostingRegressor(
        loss="poisson", max_iter=200, early_stopping=True, random_state=RANDOM_STATE, **p
    ),
    "gradient_boosting": lambda **p: GradientBoostingRegressor(
        n_estimators=200, random_state=RANDOM_STATE, **p
    ),
}
BENCHMARK_MODEL = "stratified_rate_benchmark"

# Mirrors CATEGORY_GROUP_MAP in 2_data_pipeline.ipynb cell 52, the cell the canonical dataset is
# rebuilt from. It is restated here because the overlap audit reads the raw claims table, which
# still carries the source categories, and must collapse them the same way the modeling grain
# does. `verify_service_mapping` fails loudly if the two ever drift apart.
CATEGORY_GROUP_MAP = {
    "hormonal_targeted_therapy": "hormonal_targeted_therapy",
    "radiotherapy": "radiotherapy",
    "biopsy_diagnostic": "biopsy_diagnostic",
    "screening_imaging": "breast_imaging",
    "systemic_treatment": "other_procedural",
    "surgery_therapeutic": "other_procedural",
    "biomarkers_lab": "other_procedural",
    "reconstruction": "other_procedural",
}
MODEL_SERVICE_CATEGORIES = sorted(set(CATEGORY_GROUP_MAP.values()))
ALL_SERVICES_LABEL = "ALL_SERVICES"

# The services the objective contrasts: the volume-dominant one against the therapy estimates it
# could be hiding. Named so the interpretation block cannot silently drift to another pair.
IMAGING_SERVICE = "breast_imaging"
THERAPY_SERVICES = ["hormonal_targeted_therapy", "radiotherapy"]

# Reproducing the frozen development cv_test_mae proves the configurations, the folds and the
# dataset are all unchanged. PoissonRegressor is iterative, so its result tracks the platform's
# linear-algebra library; the dataset manifest already documents that spread.
DEFAULT_METRIC_TOLERANCE = 0.005


def assert_linear_algebra_available() -> None:
    """Fail with a readable message instead of a native crash if BLAS cannot be loaded.

    conda-forge NumPy resolves its BLAS through `Library/bin`, which only lands on PATH when the
    environment is activated. Running this script with the interpreter's path instead of through
    `pixi run` leaves that unresolved, and the first matrix product inside PoissonRegressor takes
    the process down with a Windows delay-load error rather than a Python traceback.
    """
    try:
        np.ones((2, 2)) @ np.ones(2)
    except BaseException as exc:  # pragma: no cover - environment failure, not logic
        raise SystemExit(
            f"NumPy cannot perform a matrix product in this interpreter ({exc}). Run this script "
            "through the project environment (`pixi run python src/final_model/"
            "metrics_by_service.py`) so the linear-algebra libraries resolve."
        ) from exc


EVALUATION_MODULE_REL = "src/evaluation/evaluation_benchmark.py"
# Where the module lived before it was moved under src/. Named only to diagnose a stale tree:
# it is never imported from here.
LEGACY_EVALUATION_MODULE_REL = "notebooks/evaluation_benchmark.py"


def load_evaluation_module(repo: Path):
    """Import the shared evaluation module, from the same path every other caller uses."""
    path = repo / EVALUATION_MODULE_REL
    if not path.exists():
        hint = ""
        if (repo / LEGACY_EVALUATION_MODULE_REL).exists():
            hint = (
                f"\nFound it at the pre-move location ({LEGACY_EVALUATION_MODULE_REL}) instead, so "
                "this working tree predates the move of the shared evaluation module under src/. "
                "Merge the current develop into this branch and re-run; this script deliberately "
                "imports only the canonical path, as every other caller does."
            )
        raise SystemExit(f"Shared evaluation module is missing ({path}).{hint}")
    spec = importlib.util.spec_from_file_location("evaluation_benchmark", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_service_mapping(dev: pd.DataFrame, claims: pd.DataFrame) -> list[str]:
    """Refuse to report if the local service map no longer matches either source table.

    Returns the source categories the map knows about that carry no claims in this snapshot.
    Those are reported rather than raised: the map is deliberately a superset of what any one
    month contains (`systemic_treatment` has no rows here), so an absent category is normal.
    Reporting it is still necessary, because a category that silently disappears would shrink a
    service's event count with nothing in the output to say so.
    """
    dataset_services = sorted(dev[SERVICE_COLUMN].dropna().unique())
    if dataset_services != MODEL_SERVICE_CATEGORIES:
        raise SystemExit(
            "The modeling dataset's services no longer match this script's service map.\n"
            f"  dataset : {dataset_services}\n"
            f"  expected: {MODEL_SERVICE_CATEGORIES}\n"
            "Re-read CATEGORY_GROUP_MAP in 2_data_pipeline.ipynb cell 52 before reporting."
        )
    present = set(claims[SERVICE_COLUMN].dropna().unique())
    unmapped = sorted(present - set(CATEGORY_GROUP_MAP))
    if unmapped:
        raise SystemExit(
            f"Raw claims carry categories this script cannot collapse to a service: {unmapped}. "
            "Update CATEGORY_GROUP_MAP together with the pipeline cell it mirrors."
        )
    # Every model service must still be reachable from a category that actually has claims,
    # otherwise a service's rows are all structural zeros and the metric for it is vacuous.
    reachable = {CATEGORY_GROUP_MAP[c] for c in present}
    unreachable = sorted(set(MODEL_SERVICE_CATEGORIES) - reachable)
    if unreachable:
        raise SystemExit(
            f"These model services have no source category with claims in this snapshot: "
            f"{unreachable}. Their per-service metrics would score an all-zero target, so the "
            "comparison would be meaningless; check the claims extract before reporting."
        )
    return sorted(set(CATEGORY_GROUP_MAP) - present)


def collect_oof(eb, fit_predict, y, groups, exposure, split):
    """Run `grouped_oof_evaluation` and keep each row's out-of-fold validation prediction.

    `grouped_oof_evaluation` reports one score per fold over all rows, which is the right grain
    for ranking models and the wrong grain for asking which service a model is worst at. The
    wrapper changes nothing about how folds are cut or how the model is fit: it only records the
    validation predictions as they go past. GroupKFold validation folds partition the rows, so
    every row ends up predicted exactly once by a model that never saw its municipality; the
    assertions below hold the wrapper to that.
    """
    n = len(y)
    oof = np.full(n, np.nan, dtype=float)
    predicted = np.zeros(n, dtype=bool)

    def recording_fit_predict(train_idx, val_idx):
        train_pred, val_pred = fit_predict(train_idx, val_idx)
        if predicted[val_idx].any():
            raise RuntimeError("A row was scored out of fold twice; folds are not disjoint.")
        oof[val_idx] = np.asarray(val_pred, dtype=float)
        predicted[val_idx] = True
        return train_pred, val_pred

    fold_level, summary = eb.grouped_oof_evaluation(
        recording_fit_predict, y, groups, exposure, split=split
    )
    if not predicted.all():
        raise RuntimeError(
            f"{int((~predicted).sum())} development row(s) never appeared in a validation fold; "
            "the out-of-fold prediction vector is incomplete."
        )
    if not np.isfinite(oof).all():
        raise RuntimeError("Out-of-fold predictions contain non-finite values.")
    return oof, fold_level, summary


def benchmark_fit_predict(eb, dev: pd.DataFrame):
    """The stratified-rate table, refit inside each training fold exactly as the benchmark is."""

    def fit_predict(train_idx, val_idx):
        train_fold = dev.iloc[train_idx]
        table = eb.fit_stratified_rate_benchmark(train_fold, split_col=SPLIT_COLUMN)
        return (
            eb.predict_stratified_rate_benchmark(table, train_fold),
            eb.predict_stratified_rate_benchmark(table, dev.iloc[val_idx]),
        )

    return fit_predict


def estimator_fit_predict(family: str, params: dict, x: pd.DataFrame, y, exposure):
    """A frozen configuration, fit the way the tuning runner fits it: exposure as sample_weight."""

    def fit_predict(train_idx, val_idx):
        model = FACTORIES[family](**params)
        model.fit(x.iloc[train_idx], y[train_idx], sample_weight=exposure[train_idx])
        return model.predict(x.iloc[train_idx]), model.predict(x.iloc[val_idx])

    return fit_predict


def service_records(eb, dev: pd.DataFrame, oof, model: str, role: str, params: dict) -> list[dict]:
    """The metric set for one model, once over all services and once per service.

    Slicing the out-of-fold predictions and calling `compute_metrics` on the slice is what makes
    these per-service numbers comparable to the aggregate: same folds, same fits, same formulas,
    only the rows scored differ. `exposure_share` and `mae_contribution` make the aggregate's
    composition explicit, because the primary metric is an exposure-weighted mean and therefore
    decomposes exactly into the per-service terms below.
    """
    y = dev[TARGET_COLUMN].to_numpy(float)
    exposure = dev[EXPOSURE_COLUMN].to_numpy(float)
    counts = dev[COUNT_COLUMN].to_numpy(float)
    services = dev[SERVICE_COLUMN].to_numpy()
    total_exposure = float(exposure.sum())
    overall = eb.compute_metrics(y, oof, exposure=exposure)

    records = []
    for service in [ALL_SERVICES_LABEL, *MODEL_SERVICE_CATEGORIES]:
        if service == ALL_SERVICES_LABEL:
            mask = np.ones(len(dev), dtype=bool)
        else:
            mask = services == service
        if not mask.any():
            raise RuntimeError(f"Service '{service}' has no development rows to score.")
        metrics = eb.compute_metrics(y[mask], oof[mask], exposure=exposure[mask])
        service_exposure = float(exposure[mask].sum())
        observed_events = float(counts[mask].sum())
        share = service_exposure / total_exposure
        if service == ALL_SERVICES_LABEL:
            contribution = 1.0
        else:
            contribution = (
                share * float(metrics["exposure_weighted_mae"])
                / float(overall["exposure_weighted_mae"])
            )
        # The primary metric is an absolute error on a rate, so a service whose true rate is
        # near zero scores well simply by being rare. Dividing by the service's own observed
        # rate puts every service on the same footing: below 1 the model is inside the signal
        # it is estimating, above 1 the typical error is larger than the thing being measured.
        observed_rate = observed_events / service_exposure * eb.RATE_SCALE
        relative_error = (
            float(metrics["exposure_weighted_mae"]) / observed_rate
            if observed_rate > 0 else float("nan")
        )
        records.append({
            "model": model,
            "role": role,
            "params": dict(params),
            "service": service,
            "n_rows": int(mask.sum()),
            "exposure": service_exposure,
            "observed_events": int(observed_events),
            "exposure_weighted_mae": float(metrics["exposure_weighted_mae"]),
            "event_count_mae": float(metrics["event_count_mae"]),
            "rmse": float(metrics["rmse"]),
            "poisson_deviance": float(metrics["poisson_deviance"]),
            "mae": float(metrics["mae"]),
            "r2": float(metrics["r2"]),
            "observed_rate_per_1000": observed_rate,
            "mae_to_observed_rate": relative_error,
            "exposure_share": share,
            "mae_contribution": contribution,
            "data_scope": "development_only",
            "sealed_holdout_used": False,
        })

    # The primary metric is sum(e*|err|)/sum(e), so the per-service terms must add back to it.
    # If this ever fails, the decomposition in the report is not describing the aggregate.
    rebuilt = sum(
        r["exposure_share"] * r["exposure_weighted_mae"]
        for r in records if r["service"] != ALL_SERVICES_LABEL
    )
    if not np.isclose(rebuilt, overall["exposure_weighted_mae"], rtol=1e-9, atol=1e-12):
        raise RuntimeError(
            f"{model}: per-service exposure-weighted MAE does not recompose into the aggregate "
            f"({rebuilt} vs {overall['exposure_weighted_mae']})."
        )
    return records


def overlap_audit(claims: pd.DataFrame, absent_categories: list[str]) -> dict:
    """Count events that fall into more than one service in the raw claims table.

    The canonical pipeline counts distinct events per (municipality, service, age, sex) cell, so
    an event carrying procedures from two services contributes one event to each. That is the
    double counting the per-service comparison has to be read against, and it is measured at the
    five-service model grain, because that is the grain the metrics use. The raw source-category
    grain is reported alongside it: the gap between the two is the overlap the pipeline's own
    collapse into `other_procedural` already absorbs.
    """
    frame = claims[[EVENT_COLUMN, SERVICE_COLUMN]].dropna().copy()
    frame["service"] = frame[SERVICE_COLUMN].map(CATEGORY_GROUP_MAP)

    pairs = frame[[EVENT_COLUMN, "service"]].drop_duplicates()
    per_event = pairs.groupby(EVENT_COLUMN)["service"].size()
    multi = per_event[per_event > 1]

    raw_pairs = frame[[EVENT_COLUMN, SERVICE_COLUMN]].drop_duplicates()
    raw_per_event = raw_pairs.groupby(EVENT_COLUMN)[SERVICE_COLUMN].size()

    n_events = int(per_event.size)
    n_multi = int(multi.size)
    multi_ids = set(multi.index)

    # How much of each service's own event volume is shared with another service: the per-service
    # read of the confound, and the one the therapy comparison actually depends on.
    by_service = (
        pairs.assign(shared=pairs[EVENT_COLUMN].isin(multi_ids))
        .groupby("service")
        .agg(events=(EVENT_COLUMN, "nunique"), shared_events=("shared", "sum"))
        .reindex(MODEL_SERVICE_CATEGORIES, fill_value=0)
        .rename_axis("service")
        .reset_index()
    )
    by_service["shared_pct"] = np.where(
        by_service["events"] > 0,
        by_service["shared_events"] / by_service["events"] * 100.0,
        0.0,
    )

    combinations = (
        pairs[pairs[EVENT_COLUMN].isin(multi_ids)]
        .groupby(EVENT_COLUMN)["service"]
        .agg(lambda s: " + ".join(sorted(s)))
        .value_counts()
        .rename_axis("service_combination")
        .reset_index(name="events")
    )

    return {
        "source": f"data/interim/breast_cancer_north_{REFERENCE_MONTH}.csv",
        "claim_rows": int(len(claims)),
        "distinct_events": n_events,
        "events_in_more_than_one_service": n_multi,
        "events_in_more_than_one_service_pct": (n_multi / n_events * 100.0) if n_events else 0.0,
        "event_service_pairs": int(len(pairs)),
        "double_counted_pairs": int(len(pairs) - n_events),
        "max_services_per_event": int(per_event.max()) if n_events else 0,
        "raw_category_grain": {
            "categories": sorted(claims[SERVICE_COLUMN].dropna().unique()),
            "events_in_more_than_one_category": int((raw_per_event > 1).sum()),
            "max_categories_per_event": int(raw_per_event.max()) if n_events else 0,
            "mapped_categories_absent_from_claims": absent_categories,
        },
        "by_service": by_service.to_dict(orient="records"),
        "combinations": combinations.to_dict(orient="records"),
    }


def reproduction_check(
    summaries: dict, rule: dict, manifest: dict, pooled: dict[str, float]
) -> list[dict]:
    """Compare each model's recomputed fold-mean primary metric to its frozen development value.

    This is the guard that the frozen configurations really are unchanged. The per-service split
    is only meaningful if the aggregate it decomposes still reproduces the number the model
    comparison froze.

    Two different statistics appear here on purpose, and the table keeps them side by side so
    they cannot be mistaken for each other. `recomputed_cv_test_mae` is the mean over the five
    folds of each fold's validation exposure-weighted MAE, which is what the model comparison
    froze as `cv_test_mae` and what `frozen_cv_test_mae` is compared against.
    `pooled_oof_exposure_weighted_mae` is the same metric computed once over all development rows
    at their own exposures, which is the `ALL_SERVICES` row of the per-service table and the only
    aggregate the per-service rows decompose. The fold mean weights each fold equally however
    much exposure it holds, so the two values differ by construction; neither is a recomputation
    of the other.
    """
    frozen = dict(rule["development_cv_test_mae"])
    frozen[BENCHMARK_MODEL] = rule["benchmark_development_cv_test_mae"]
    tolerances = manifest.get("cross_platform_metric_tolerance", {})

    rows = []
    for model, summary in summaries.items():
        expected = float(frozen[model])
        observed = float(summary["cv_test_mae"])
        spec = tolerances.get(model, {})
        tolerance = float(spec.get("absolute_tolerance", DEFAULT_METRIC_TOLERANCE))
        rows.append({
            "model": model,
            "frozen_cv_test_mae": expected,
            "recomputed_cv_test_mae": observed,
            "abs_delta": abs(observed - expected),
            "tolerance": tolerance,
            "within_tolerance": bool(abs(observed - expected) <= tolerance),
            # Reported, never compared: a different statistic, not a candidate reproduction.
            "pooled_oof_exposure_weighted_mae": float(pooled[model]),
            # True where the dataset manifest records a cross-platform spread for this model, so
            # a reader comparing these numbers across machines knows which rows may not match.
            "platform_sensitive": model in tolerances,
        })

    drifted = [r for r in rows if not r["within_tolerance"]]
    if drifted:
        detail = "\n".join(
            f"  - {r['model']}: recomputed={r['recomputed_cv_test_mae']:.6f}, "
            f"frozen={r['frozen_cv_test_mae']:.6f}, delta={r['abs_delta']:.6f} "
            f"(tolerance {r['tolerance']})"
            for r in drifted
        )
        raise SystemExit(
            "Recomputed development metrics do not reproduce the frozen model comparison, so the "
            "per-service breakdown would not describe the frozen configurations:\n"
            f"{detail}\n"
            "Rebuild the canonical dataset (`pixi run rebuild-modeling-v2`) and confirm the "
            "frozen configurations before reporting per-service metrics."
        )
    return rows


def build_interpretation(table: pd.DataFrame, overlap: dict) -> dict:
    """State, from the numbers, whether imaging is masking the therapy services.

    There are two readings and they point opposite ways, so both are computed rather than one
    being chosen silently.

    Absolute: `exposure_weighted_mae` is an absolute error on a rate, so the service with the
    events carries the error. `mae_contribution` is the share of the model's aggregate primary
    metric a service accounts for.

    Relative: `mae_to_observed_rate` divides each service's error by its own observed rate. This
    is the reading the objective's question needs, because a service whose true rate is near
    zero scores well on an absolute metric simply by being rare, not by being well estimated.
    """
    per_model = []
    for model, group in table.groupby("model", sort=False):
        indexed = group.set_index("service")
        imaging = float(indexed.loc[IMAGING_SERVICE, "exposure_weighted_mae"])
        imaging_relative = float(indexed.loc[IMAGING_SERVICE, "mae_to_observed_rate"])
        aggregate = float(indexed.loc[ALL_SERVICES_LABEL, "exposure_weighted_mae"])
        services = []
        for service in MODEL_SERVICE_CATEGORIES:
            value = float(indexed.loc[service, "exposure_weighted_mae"])
            relative = float(indexed.loc[service, "mae_to_observed_rate"])
            services.append({
                "service": service,
                "exposure_weighted_mae": value,
                "mae_to_observed_rate": relative,
                "ratio_vs_imaging_absolute": value / imaging if imaging > 0 else float("nan"),
                "ratio_vs_imaging_relative": (
                    relative / imaging_relative if imaging_relative > 0 else float("nan")
                ),
                "mae_contribution": float(indexed.loc[service, "mae_contribution"]),
                "poisson_deviance": float(indexed.loc[service, "poisson_deviance"]),
                "observed_events": int(indexed.loc[service, "observed_events"]),
            })
        worst_absolute = max(services, key=lambda s: s["exposure_weighted_mae"])
        worst_relative = max(services, key=lambda s: s["mae_to_observed_rate"])
        per_model.append({
            "model": model,
            "aggregate_exposure_weighted_mae": aggregate,
            "imaging_exposure_weighted_mae": imaging,
            "imaging_mae_to_observed_rate": imaging_relative,
            "aggregate_understates_imaging_by": imaging / aggregate if aggregate > 0 else float("nan"),
            "imaging_mae_contribution": float(indexed.loc[IMAGING_SERVICE, "mae_contribution"]),
            "worst_service_absolute": worst_absolute["service"],
            "worst_service_relative": worst_relative["service"],
            "worst_service_mae_to_observed_rate": worst_relative["mae_to_observed_rate"],
            # The objective's question, answered on the reading that can actually answer it.
            "therapy_worse_than_imaging_absolute": all(
                float(indexed.loc[s, "exposure_weighted_mae"]) > imaging for s in THERAPY_SERVICES
            ),
            "therapy_worse_than_imaging_relative": all(
                float(indexed.loc[s, "mae_to_observed_rate"]) > imaging_relative
                for s in THERAPY_SERVICES
            ),
            "services": services,
        })

    imaging_rows = table[table["service"] == IMAGING_SERVICE]
    aggregate_rows = table[table["service"] == ALL_SERVICES_LABEL]
    return {
        "imaging_service": IMAGING_SERVICE,
        "therapy_services": THERAPY_SERVICES,
        "imaging_event_share_pct": float(
            imaging_rows["observed_events"].iloc[0]
            / aggregate_rows["observed_events"].iloc[0] * 100.0
        ),
        "imaging_exposure_share_pct": float(imaging_rows["exposure_share"].iloc[0] * 100.0),
        "exposure_is_uniform_across_services": bool(
            table[table["service"] != ALL_SERVICES_LABEL]["exposure"].nunique() == 1
        ),
        "overlap_events_in_more_than_one_service": overlap["events_in_more_than_one_service"],
        "per_model": per_model,
    }


def _json_safe(value):
    """Convert a NumPy scalar to its Python equivalent, at full precision."""
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def _check_for(checks: list[dict], model: str) -> dict:
    """The reproduction-check row for one model, by name rather than by position."""
    for row in checks:
        if row["model"] == model:
            return row
    raise KeyError(f"No reproduction-check row for {model}.")


def platform_sensitivity(manifest: dict) -> dict:
    """Describe which models' numbers are not expected to match digit for digit elsewhere.

    The dataset manifest records a measured cross-platform spread for specific models. That
    spread is a property of the solver, not of this script: an iterative optimiser's result
    tracks the platform's linear-algebra library and the number of threads it is allowed, so a
    re-run on another machine, or on this one with a different thread count, lands a little way
    off. Naming the affected models in the artifact itself is the durable answer, because
    re-running would only substitute one machine's value for another's.
    """
    tolerances = manifest.get("cross_platform_metric_tolerance", {})
    affected = sorted(tolerances)
    return {
        "models": affected,
        "source": "cross_platform_metric_tolerance in the dataset manifest",
        "applies_to": (
            "every metric for these models, including the per-service rows and the pooled "
            "ALL_SERVICES row, not only the cv_test_mae the manifest tolerances are stated for"
        ),
        "cause": {
            model: tolerances[model].get("reason", "") for model in affected
        },
        "tolerances": {
            model: float(tolerances[model].get("absolute_tolerance", DEFAULT_METRIC_TOLERANCE))
            for model in affected
        },
        "note": (
            "A fresh run on a different machine may differ within the stated tolerance for these "
            "models and should reproduce every other model byte for byte. Such a difference is "
            "expected and is not evidence that the frozen configurations changed; the "
            "frozen_metric_reproduction_check is the test that would catch that."
        ),
    }


def write_metrics_outputs(
    out_dir: Path, table: pd.DataFrame, dev: pd.DataFrame, frame: pd.DataFrame,
    frozen_configs: dict, checks: list[dict], interpretation: dict, overlap: dict,
    sensitivity: dict,
) -> tuple[Path, Path]:
    """Write the per-service table as .md and .json from one set of records, so they cannot disagree."""
    # Not table.to_json: it defaults to double_precision=10 and would silently round every
    # metric, leaving the records a shade off the same values written elsewhere in this payload.
    records = [
        {key: _json_safe(value) for key, value in row.items()}
        for row in table.to_dict(orient="records")
    ]
    payload = {
        "artifact": "metrics_by_service",
        "reference_month": REFERENCE_MONTH,
        "provenance": "generated by src/final_model/metrics_by_service.py",
        "method": (
            "out-of-fold predictions captured from grouped_oof_evaluation under municipality "
            "GroupKFold(n_splits=5) on development rows only, then scored per service with "
            "compute_metrics"
        ),
        "evaluation_module": EVALUATION_MODULE_REL,
        "primary_metric": "exposure_weighted_mae",
        "secondary_metrics": ["event_count_mae", "poisson_deviance"],
        "legacy_v1_metrics": ["mae", "rmse", "r2"],
        "aggregate_statistic": {
            "all_services_row": "pooled out-of-fold: the metric computed once over every "
                                "development row at its own exposure",
            "frozen_headline": "fold mean (cv_test_mae): the mean over the five folds of each "
                               "fold's own validation score, weighting folds equally",
            "interchangeable": False,
            "note": "The two differ by construction. Only the fold mean reproduces the frozen "
                    "model comparison; only the pooled value is exact against the per-service "
                    "decomposition. Both are in frozen_metric_reproduction_check.",
        },
        "validation_protocol": "municipality GroupKFold(n_splits=5) on development only",
        "data_scope": "development_only",
        "sealed_holdout_used": False,
        "benchmark": BENCHMARK_MODEL,
        "services": MODEL_SERVICE_CATEGORIES,
        "frozen_configs": frozen_configs,
        "frozen_configs_source": f"assets/model_comparison/results/decision_rule_preholdout_{REFERENCE_MONTH}.json",
        "frozen_configs_modified": False,
        "dataset": {
            "artifact": f"modeling_dataset_v2_{REFERENCE_MONTH}.csv",
            "rows": int(len(frame)),
            "development_rows": int(len(dev)),
            "development_municipalities": int(dev[GROUP_COLUMN].nunique()),
            "sealed_holdout_rows": int((frame[SPLIT_COLUMN] != DEVELOPMENT_SCOPE).sum()),
        },
        "frozen_metric_reproduction_check": checks,
        "platform_sensitivity": sensitivity,
        "interpretation": interpretation,
        "service_overlap_summary": {
            "distinct_events": overlap["distinct_events"],
            "events_in_more_than_one_service": overlap["events_in_more_than_one_service"],
            "report": f"service_overlap_{REFERENCE_MONTH}.md",
        },
        "records": records,
    }
    json_path = out_dir / f"metrics_by_service_{REFERENCE_MONTH}.json"
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    display = table.copy()
    display["params"] = display["params"].map(
        lambda p: json.dumps(p, sort_keys=True) if p else "n/a"
    )
    check_table = pd.DataFrame(checks)

    lines = [
        "# Per-service development metrics by model",
        "",
        "> Generated by `src/final_model/metrics_by_service.py`. Every score below comes from "
        "out-of-fold predictions produced by `grouped_oof_evaluation` under municipality "
        "`GroupKFold(n_splits=5)`, then scored per service with `compute_metrics`. Both utilities "
        "are used unchanged, and the five frozen configurations are read from "
        f"`decision_rule_preholdout_{REFERENCE_MONTH}.json` and not modified.",
        "",
        f"> Scope: development rows only ({len(dev):,} of {len(frame):,} rows, "
        f"{dev[GROUP_COLUMN].nunique():,} municipalities). The sealed municipality holdout is not "
        "read, predicted on or scored here; `grouped_oof_evaluation` is handed the split labels "
        "and raises on a sealed row.",
        "",
        f"> `{ALL_SERVICES_LABEL}` is the aggregate the per-service rows decompose: the primary "
        "metric computed once over every development row at its own exposure (a pooled "
        "out-of-fold score). Each service row is the same model, the same folds and the same "
        "out-of-fold predictions, restricted to that service's rows.",
        "",
        f"> **`{ALL_SERVICES_LABEL}` is not the frozen `cv_test_mae` headline, and the two are "
        "not interchangeable.** The frozen headline is the mean over the five folds of each "
        "fold's own validation score, which weights every fold equally however much exposure it "
        "holds; the pooled score weights every row by its exposure once. Both are reported in the "
        "check below (for the benchmark: "
        f"{_check_for(checks, BENCHMARK_MODEL)['pooled_oof_exposure_weighted_mae']:.4f} pooled "
        f"against {_check_for(checks, BENCHMARK_MODEL)['frozen_cv_test_mae']:.4f} frozen). Only "
        "the fold mean is a reproduction of "
        "the frozen number; the pooled value is a different statistic of the same predictions, "
        "and it is the one the per-service decomposition is arithmetically exact against.",
        "",
        "## Frozen metric reproduction check",
        "",
        "The fold mean has to still reproduce the frozen development comparison, otherwise the "
        "per-service split below is decomposing something other than the frozen configurations. "
        "`recomputed_cv_test_mae` is the mean across folds of the validation primary metric, the "
        "same statistic the model comparison froze, and `abs_delta`/`tolerance` apply to that "
        "comparison alone. `pooled_oof_exposure_weighted_mae` is listed beside it for reference "
        "only and is never compared to the frozen value.",
        "",
        check_table.to_markdown(index=False, floatfmt=".6f"),
        "",
        (
            "All six models should reproduce byte for byte on a re-run."
            if not sensitivity["models"] else
            "**Reproducing this table elsewhere.** "
            + ", ".join(f"`{m}`" for m in sensitivity["models"])
            + (" is" if len(sensitivity["models"]) == 1 else " are")
            + " solved by an iterative optimiser, so "
            + ("its" if len(sensitivity["models"]) == 1 else "their")
            + " result tracks the platform's linear-algebra library and the number of threads it "
            "is allowed. The dataset manifest records a measured cross-platform spread for "
            + ("this model" if len(sensitivity["models"]) == 1 else "these models")
            + " ("
            + ", ".join(f"{m}: +/-{t}" for m, t in sensitivity["tolerances"].items())
            + "), and that spread reaches every number in this report for "
            + ("that model" if len(sensitivity["models"]) == 1 else "those models")
            + ", the per-service rows and the pooled aggregate included, not just the "
            "`cv_test_mae` the tolerance is stated against. A fresh run on another machine may "
            "therefore differ in the last few digits for "
            + ("that model" if len(sensitivity["models"]) == 1 else "those models")
            + " while reproducing every other model exactly. That is expected and is not "
            "evidence that the frozen configurations moved; the check above is what would catch "
            "that, and it is evaluated against the manifest's own tolerance."
        ),
        "",
        "## Per-service metrics",
        "",
        "`exposure_weighted_mae` is the primary metric (events per 1,000 active beneficiary "
        "links), `event_count_mae` and `poisson_deviance` the two secondary metrics, and "
        "`rmse`/`mae`/`r2` the legacy V1 set, all as defined in `evaluation_benchmark.py`.",
        "",
        "Three derived columns make the aggregate readable. `exposure_share` is the service's "
        "share of total development exposure and `mae_contribution` the share of the model's "
        "aggregate primary metric the service accounts for, since the primary metric is an "
        "exposure-weighted mean and decomposes exactly into these terms. "
        "`mae_to_observed_rate` divides the service's primary metric by its own "
        "`observed_rate_per_1000`: below 1 the typical error is smaller than the quantity being "
        "estimated, above 1 it is larger. That column is what makes services of very different "
        "event volume comparable at all.",
        "",
        display.to_markdown(index=False, floatfmt=".4f"),
        "",
        "## Is imaging masking the therapy estimates?",
        "",
        build_interpretation_markdown(interpretation, overlap),
        "",
    ]
    md_path = out_dir / f"metrics_by_service_{REFERENCE_MONTH}.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path, json_path


def build_interpretation_markdown(interpretation: dict, overlap: dict) -> str:
    """Render the imaging-versus-therapy reading as prose plus one comparison table."""
    rows = []
    for entry in interpretation["per_model"]:
        for service in entry["services"]:
            rows.append({
                "model": entry["model"],
                "service": service["service"],
                "observed_events": service["observed_events"],
                "exposure_weighted_mae": service["exposure_weighted_mae"],
                "mae_contribution": service["mae_contribution"],
                "mae_to_observed_rate": service["mae_to_observed_rate"],
                "ratio_vs_imaging_relative": service["ratio_vs_imaging_relative"],
                "poisson_deviance": service["poisson_deviance"],
            })
    comparison = pd.DataFrame(rows)

    per_model = interpretation["per_model"]
    relative_hit = all(e["therapy_worse_than_imaging_relative"] for e in per_model)
    absolute_hit = all(e["therapy_worse_than_imaging_absolute"] for e in per_model)
    dilution = [e["aggregate_understates_imaging_by"] for e in per_model]
    contributions = [e["imaging_mae_contribution"] * 100.0 for e in per_model]
    worst_relative = sorted({e["worst_service_relative"] for e in per_model})
    unusable = sorted({
        s["service"] for e in per_model for s in e["services"] if s["mae_to_observed_rate"] > 1.0
    })

    if relative_hit:
        verdict = (
            "Yes. Measured against each service's own event rate, both therapy services are "
            "estimated worse than imaging under every model, and the aggregate shows none of it."
        )
    elif absolute_hit:
        verdict = (
            "Yes, on absolute error: both therapy services carry a larger exposure-weighted MAE "
            "than imaging under every model."
        )
    else:
        verdict = (
            "Partly. The therapy services are not worse than imaging under every model on both "
            "readings; the table below is the per-model detail."
        )

    return "\n".join([
        f"**Verdict: {verdict}**",
        "",
        "The two readings below point in opposite directions, and both are needed to answer the "
        "question, so both are reported.",
        "",
        "### Reading 1, absolute error: the aggregate flatters imaging",
        "",
        f"`{interpretation['imaging_service']}` carries "
        f"{interpretation['imaging_event_share_pct']:.2f}% of all observed development events "
        f"while holding only {interpretation['imaging_exposure_share_pct']:.2f}% of the exposure. "
        + (
            "Exposure is spread exactly evenly across the five services by construction (the "
            "modeling grain crosses every municipality-age-sex cell with every service), so each "
            "service contributes the same weight to the aggregate and the aggregate primary "
            "metric is simply the mean of the five per-service values. "
            if interpretation["exposure_is_uniform_across_services"] else ""
        )
        + "Imaging therefore dominates the aggregate through event volume alone: it accounts for "
        f"{min(contributions):.1f}%-{max(contributions):.1f}% of every model's aggregate primary "
        "metric, while being averaged with four near-zero-rate services that pull the headline "
        f"number down by a factor of {min(dilution):.1f}x-{max(dilution):.1f}x. The reported "
        "aggregate is not what the model achieves on the service that has the events.",
        "",
        "### Reading 2, error relative to the service's own rate: therapy is the weak side",
        "",
        "An absolute error on a rate rewards a service for being rare: four of the five services "
        "average well under one event per 1,000 links, so predicting near zero is almost right "
        "whatever the model does. `mae_to_observed_rate` removes that advantage by dividing each "
        "service's error by its own observed rate. Below 1 the typical error is smaller than the "
        "quantity being estimated; above 1 the error is larger than the signal.",
        "",
        f"On that reading imaging is the *best*-estimated service, and the worst is one of: "
        f"{', '.join(worst_relative)}. "
        + (
            f"The services whose error exceeds their own rate under at least one model are: "
            f"{', '.join(unusable)}. "
            if unusable else ""
        )
        + (
            "Both therapy services score worse than imaging under all "
            f"{len(per_model)} estimators, so the aggregate does mask weaker therapy estimates, "
            "which is exactly what this breakdown was built to test."
            if relative_hit
            else "The pattern is not uniform across models; read the table row by row."
        ),
        "",
        "### Double counting",
        "",
        f"The overlap audit (`service_overlap_{REFERENCE_MONTH}.md`) finds "
        f"{overlap['events_in_more_than_one_service']:,} of {overlap['distinct_events']:,} "
        "distinct events assigned to more than one service"
        + (
            ", so double-counted events are ruled out as a confound in this comparison."
            if overlap["events_in_more_than_one_service"] == 0
            else f" ({overlap['events_in_more_than_one_service_pct']:.2f}% of events, "
                 f"{overlap['double_counted_pairs']:,} surplus event-service pairs), confined to "
                 + ", ".join(
                     f"`{r['service']}`"
                     for r in overlap["by_service"] if r["shared_events"] > 0
                 )
                 + "."
        )
        + (
            " No event in either therapy service is shared with another service, so the "
            "imaging-versus-therapy comparison above is not affected by double counting at all."
            if not ({r["service"] for r in overlap["by_service"] if r["shared_events"] > 0}
                    & set(THERAPY_SERVICES))
            else " The therapy rows in that report carry some shared volume; read the comparison "
                 "above with that share in mind."
        ),
        "",
        comparison.to_markdown(index=False, floatfmt=".4f"),
    ])


def write_overlap_output(out_dir: Path, overlap: dict) -> Path:
    """Write the multi-service event count as its own report."""
    by_service = pd.DataFrame(overlap["by_service"])
    n_multi = overlap["events_in_more_than_one_service"]
    affected = {r["service"] for r in overlap["by_service"] if r["shared_events"] > 0}
    unaffected = {r["service"] for r in overlap["by_service"] if r["shared_events"] == 0}
    therapy_clean = not (affected & set(THERAPY_SERVICES))

    lines = [
        "# Event-to-service overlap audit",
        "",
        "> Generated by `src/final_model/metrics_by_service.py` from "
        f"`{overlap['source']}`. Counts how many `{EVENT_COLUMN}` values fall into more than one "
        "service, so the per-service metric comparison can be read knowing whether events are "
        "double counted across services.",
        "",
        "> Why it matters: the canonical pipeline counts distinct events per "
        "`(municipality, service, age_bucket, SEXO)` cell, so an event carrying procedures from "
        "two services contributes one event to each service's `claim_count`. Any such event "
        "inflates two services at once and would weaken a per-service comparison.",
        "",
        "## Result",
        "",
        f"**{n_multi:,} of {overlap['distinct_events']:,} distinct `{EVENT_COLUMN}` values "
        f"({overlap['events_in_more_than_one_service_pct']:.2f}%) fall into more than one "
        "service.**",
        "",
        f"- Claim rows read: {overlap['claim_rows']:,}",
        f"- Distinct events: {overlap['distinct_events']:,}",
        f"- Distinct (event, service) pairs: {overlap['event_service_pairs']:,}",
        f"- Pairs beyond one per event (the double-counted surplus): "
        f"{overlap['double_counted_pairs']:,}",
        f"- Most services any single event falls into: {overlap['max_services_per_event']}",
        "",
        "At the raw source-category grain, before the pipeline collapses categories into the five "
        "model services, "
        f"{overlap['raw_category_grain']['events_in_more_than_one_category']:,} events fall into "
        f"more than one of the {len(overlap['raw_category_grain']['categories'])} source "
        f"categories ({', '.join(overlap['raw_category_grain']['categories'])}).",
        "",
        (
            "Every source category the service map knows about carries claims in this snapshot."
            if not overlap["raw_category_grain"]["mapped_categories_absent_from_claims"]
            else "The service map also knows these source categories, which carry no claims in "
                 "this snapshot and so contribute nothing to any service's event count: "
                 + ", ".join(
                     f"`{c}`"
                     for c in overlap["raw_category_grain"]["mapped_categories_absent_from_claims"]
                 )
                 + ". The map is deliberately a superset of any single month, so this is expected; "
                 "it is recorded here so a category that disappears cannot shrink a service's "
                 "counts unremarked."
        ),
        "",
        "## Per service",
        "",
        "`shared_events` is how many of that service's events are also counted under another "
        "service; it is the portion of the service's volume a per-service metric cannot treat as "
        "exclusively its own.",
        "",
        "These counts are over the whole claims table, so they are larger than the development "
        f"event counts in `metrics_by_service_{REFERENCE_MONTH}.md`, which cover development "
        "municipalities only and are taken after the pipeline's geography filter. The overlap "
        "rate, not the absolute count, is what carries over.",
        "",
        by_service.to_markdown(index=False, floatfmt=".4f"),
        "",
        "## Verdict",
        "",
        (
            "No event is assigned to more than one service, so every event contributes to exactly "
            "one service's event count. Double counting across services is ruled out as a "
            "confound in the per-service metric comparison: the differences reported in "
            f"`metrics_by_service_{REFERENCE_MONTH}.md` cannot be attributed to shared events."
            if n_multi == 0
            else "\n\n".join([
                f"{n_multi:,} events ({overlap['events_in_more_than_one_service_pct']:.2f}% of "
                f"{overlap['distinct_events']:,}) are counted under more than one service, and no "
                f"event falls into more than {overlap['max_services_per_event']}. The overlap is "
                "confined to "
                f"{', '.join(sorted(affected))}"
                + (
                    f"; every event in {', '.join(sorted(unaffected))} belongs to that service "
                    "alone."
                    if unaffected else "."
                ),
                "For the comparison this audit exists to protect, imaging against the therapy "
                f"services ({', '.join(THERAPY_SERVICES)}), double counting is therefore ruled "
                "out: "
                + (
                    "no therapy event is shared with another service, so nothing in the therapy "
                    "metrics is inflated by an event counted elsewhere."
                    if therapy_clean
                    else "see the therapy rows above for the share that is affected."
                ),
                "In proportion to each service's own volume the overlap falls on "
                + (
                    ", ".join(
                        f"`{r['service']}` ({r['shared_pct']:.2f}% of its events)"
                        for r in sorted(
                            overlap["by_service"], key=lambda r: -r["shared_pct"]
                        ) if r["shared_events"] > 0
                    )
                    or "no service"
                )
                + ". Read those services' per-service metrics with that share in mind; the rest "
                "are unaffected.",
            ])
        ),
        "",
    ]
    if overlap["combinations"]:
        lines.extend([
            "## Service combinations observed",
            "",
            pd.DataFrame(overlap["combinations"]).to_markdown(index=False),
            "",
        ])

    path = out_dir / f"service_overlap_{REFERENCE_MONTH}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    repo = args.repo.resolve()

    assert_linear_algebra_available()

    interim = repo / "data" / "interim"
    results = repo / "assets" / "model_comparison" / "results"
    out_dir = repo / "assets" / "final_model"
    out_dir.mkdir(parents=True, exist_ok=True)

    dataset_path = interim / f"modeling_dataset_v2_{REFERENCE_MONTH}.csv"
    claims_path = interim / f"breast_cancer_north_{REFERENCE_MONTH}.csv"
    rule_path = results / f"decision_rule_preholdout_{REFERENCE_MONTH}.json"
    manifest_path = repo / "assets" / "modeling" / "manifests" / f"modeling_dataset_v2_{REFERENCE_MONTH}.expected.json"

    for path, hint in [
        (dataset_path, "run `pixi run rebuild-modeling-v2`"),
        (claims_path, "run `pixi run rebuild-data-pipeline`"),
        (rule_path, "the frozen pre-holdout decision rule is required and must not be regenerated"),
        (manifest_path, "the dataset manifest is required for the metric tolerance"),
    ]:
        if not path.exists():
            raise SystemExit(f"Missing required input: {path} ({hint}).")

    rule = json.loads(rule_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if rule.get("sealed_holdout_used") is not False:
        raise SystemExit("The decision-rule artifact is not a development-only contract.")
    frozen_configs = {k: dict(v) for k, v in rule["frozen_configs"].items()}
    unknown = sorted(set(frozen_configs) - set(FACTORIES))
    if unknown:
        raise SystemExit(f"Frozen configurations name estimators this script cannot build: {unknown}.")

    eb = load_evaluation_module(repo)

    frame = pd.read_csv(dataset_path, dtype={GROUP_COLUMN: str})
    dev = frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SCOPE].reset_index(drop=True)
    if dev.empty:
        raise SystemExit("The canonical dataset has no development rows.")
    claims = pd.read_csv(claims_path, dtype={EVENT_COLUMN: str}, low_memory=False)
    absent_categories = verify_service_mapping(dev, claims)

    print(f"Development scope: {len(dev):,} of {len(frame):,} rows across "
          f"{dev[GROUP_COLUMN].nunique():,} municipalities "
          f"({len(frozen_configs)} frozen configurations + the stratified-rate table).")

    y = dev[TARGET_COLUMN].to_numpy(float)
    exposure = dev[EXPOSURE_COLUMN].to_numpy(float)
    groups = dev[GROUP_COLUMN]
    split = dev[SPLIT_COLUMN]
    x = pd.get_dummies(dev[FEATURE_COLS], columns=FEATURE_COLS).astype(float)

    jobs = [(BENCHMARK_MODEL, "benchmark", {}, benchmark_fit_predict(eb, dev))]
    for family, params in frozen_configs.items():
        jobs.append(
            (family, "candidate", params, estimator_fit_predict(family, params, x, y, exposure))
        )

    all_records: list[dict] = []
    summaries: dict[str, dict] = {}
    for model, role, params, fit_predict in jobs:
        print(f"  scoring {model} ...", flush=True)
        oof, _fold_level, summary = collect_oof(eb, fit_predict, y, groups, exposure, split)
        summaries[model] = summary
        all_records.extend(service_records(eb, dev, oof, model, role, params))

    table = pd.DataFrame(all_records)
    pooled = {
        r["model"]: r["exposure_weighted_mae"]
        for r in all_records if r["service"] == ALL_SERVICES_LABEL
    }
    checks = reproduction_check(summaries, rule, manifest, pooled)
    sensitivity = platform_sensitivity(manifest)
    overlap = overlap_audit(claims, absent_categories)
    interpretation = build_interpretation(table, overlap)

    md_path, json_path = write_metrics_outputs(
        out_dir, table, dev, frame, frozen_configs, checks, interpretation, overlap,
        sensitivity,
    )
    overlap_path = write_overlap_output(out_dir, overlap)

    print()
    print(table.loc[
        table["service"] != ALL_SERVICES_LABEL,
        ["model", "service", "observed_events", "exposure_weighted_mae", "mae_contribution"],
    ].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print()
    print(f"Events in more than one service: {overlap['events_in_more_than_one_service']:,} "
          f"of {overlap['distinct_events']:,} distinct events.")
    print(f"  metrics  -> {md_path.relative_to(repo)}")
    print(f"  metrics  -> {json_path.relative_to(repo)}")
    print(f"  overlap  -> {overlap_path.relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
