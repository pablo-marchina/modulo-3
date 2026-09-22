"""Shared V2 evaluation module (#145).

The single scoring path every ART-7 candidate and the stratified-rate benchmark import from,
instead of each reimplementing metrics independently. Scale and floor match the grouped
hyperparameter-tuning framework (#140, `7_model_comparison.ipynb`'s "Hyperparameter-tuning
interface" section) exactly, so a model scored here and a model scored there agree by
construction: values are assumed to already be on the `rate_per_1000` scale
(`claim_count / QT_BENEFICIARIO_ATIVO * 1000`) unless `rate_scale` says otherwise.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    mean_absolute_error,
    mean_poisson_deviance,
    mean_squared_error,
    r2_score,
)
from sklearn.model_selection import GroupKFold
from scipy.stats import spearmanr

GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
SPLIT_COLUMN = "split"
RATE_SCALE = 1000.0  # matches V2_TARGET_COLUMN = "rate_per_1000" in the tuning framework
POISSON_FLOOR = 1e-9  # matches the tuning framework's safe_mean_poisson_deviance

METRIC_HIERARCHY = {
    "primary": ["exposure_weighted_mae"],
    "secondary": ["event_count_mae", "poisson_deviance"],
    "diagnostic": ["calibration_table", "rank_correlation"],
    "legacy_v1": ["mae", "rmse", "r2"],
}

# Deliberately coarser than the full municipality modeling grain (CD_MUNICIPIO_BENEFICIARIO x
# category x age_bucket x SEXO): a per-municipality lookup could not resolve a municipality a
# GroupKFold fold held out, defeating the point of a benchmark every fold must be scoreable
# against.
BENCHMARK_STRATUM_KEYS = [STATE_COLUMN, "category", "age_bucket", "SEXO"]


def exposure_weighted_mae(y_true, y_pred, exposure):
    """Primary metric. Same formula as the tuning framework's own definition."""
    return mean_absolute_error(
        np.asarray(y_true, dtype=float), np.asarray(y_pred, dtype=float),
        sample_weight=np.asarray(exposure, dtype=float),
    )


def event_count_mae(rate_true, rate_pred, exposure, rate_scale=RATE_SCALE):
    """Secondary metric: MAE on the reconstructed claim-count scale.

    Unweighted, since the weighting already happened when counts were converted to rates.
    """
    count_true = np.asarray(rate_true, dtype=float) * np.asarray(exposure, dtype=float) / rate_scale
    count_pred = np.asarray(rate_pred, dtype=float) * np.asarray(exposure, dtype=float) / rate_scale
    return mean_absolute_error(count_true, count_pred)


def safe_mean_poisson_deviance(rate_true, rate_pred, floor=POISSON_FLOOR):
    """Secondary metric. mean_poisson_deviance requires strictly positive predictions; a
    candidate without a Poisson-family loss (Decision Tree, Random Forest, classical Gradient
    Boosting) can predict at or below zero on a rate target, so predictions are floored for
    this metric only. The raw predictions the primary metric scores are never modified."""
    y_pred_safe = np.clip(np.asarray(rate_pred, dtype=float), floor, None)
    return mean_poisson_deviance(np.asarray(rate_true, dtype=float), y_pred_safe)


def compute_metrics(y_true, y_pred, exposure=None, rate_scale=RATE_SCALE):
    """Return MAE, RMSE, and R² (always, V1-compatible signature when exposure is omitted).

    Passing `exposure` also returns the V2 set: exposure-weighted MAE (primary), event-count
    MAE and Poisson deviance (both secondary, see METRIC_HIERARCHY). `y_true`/`y_pred` are
    assumed to already be on the `rate_scale` rate convention (default 1000, matching
    `V2_TARGET_COLUMN`); pass `rate_scale=1` for a raw per-link rate instead.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    if not np.isfinite(y_true).all() or not np.isfinite(y_pred).all():
        raise ValueError(
            "compute_metrics received non-finite values (NaN/Inf) in y_true or y_pred; "
            "filter or fix those rows before scoring instead of silently averaging over them."
        )
    result = {
        "mae": mean_absolute_error(y_true, y_pred),
        "rmse": mean_squared_error(y_true, y_pred) ** 0.5,
        "r2": r2_score(y_true, y_pred),
    }
    if exposure is None:
        return result

    exposure = np.asarray(exposure, dtype=float)
    if exposure.shape != y_true.shape:
        raise ValueError(
            f"exposure shape {exposure.shape} does not match y_true/y_pred shape {y_true.shape}."
        )
    if not np.isfinite(exposure).all():
        raise ValueError("compute_metrics received non-finite values in exposure.")
    if (exposure <= 0).any():
        raise ValueError(
            "exposure must be strictly positive (QT_BENEFICIARIO_ATIVO is a beneficiary-link "
            "denominator; every valid V2 row has positive exposure by construction)."
        )

    result["exposure_weighted_mae"] = exposure_weighted_mae(y_true, y_pred, exposure)
    result["event_count_mae"] = event_count_mae(y_true, y_pred, exposure, rate_scale=rate_scale)
    result["poisson_deviance"] = safe_mean_poisson_deviance(y_true, y_pred)
    return result


def fit_stratified_rate_benchmark(
    train_df,
    stratum_keys=BENCHMARK_STRATUM_KEYS,
    rate_col="rate_per_1000",
    exposure_col=EXPOSURE_COLUMN,
    split_col=SPLIT_COLUMN,
):
    """Exposure-weighted mean rate per stratum. Aggregation only, no fitting.

    Enforces the holdout boundary itself: raises if any row in `train_df` is `sealed_holdout`,
    rather than only documenting that the caller must filter first. Pass `split_col=None` only
    for a frame that genuinely carries no split label (e.g. a synthetic validation frame).
    """
    if split_col is not None:
        if split_col not in train_df.columns:
            raise KeyError(
                f"'{split_col}' not found; pass split_col=None only for frames that genuinely "
                "have no split label (e.g. synthetic data)."
            )
        leaked = int((train_df[split_col] == "sealed_holdout").sum())
        if leaked:
            raise ValueError(
                f"fit_stratified_rate_benchmark received {leaked} sealed_holdout row(s); "
                "filter to development-only rows before fitting."
            )

    missing = [c for c in [*stratum_keys, rate_col, exposure_col] if c not in train_df.columns]
    if missing:
        raise KeyError(f"fit_stratified_rate_benchmark: missing columns {missing}")

    weighted = train_df.assign(_num=train_df[exposure_col] * train_df[rate_col])
    grouped = weighted.groupby(stratum_keys, observed=True).agg(
        _num=("_num", "sum"), _den=(exposure_col, "sum")
    )
    table = (grouped["_num"] / grouped["_den"]).rename("benchmark_rate")
    if not np.isfinite(table).all():
        raise ValueError(
            "stratified-rate benchmark produced non-finite rates; check for zero-exposure "
            "strata in train_df before fitting."
        )
    return table


def predict_stratified_rate_benchmark(lookup_table, df, stratum_keys=BENCHMARK_STRATUM_KEYS):
    """Look up the benchmark rate for each row of `df`.

    A row whose stratum was never seen in the training fold that produced `lookup_table` falls
    back to that table's own unweighted mean rather than raising -- unseen combinations are
    expected under GroupKFold, and a benchmark that cannot score them is not useful as a floor.
    """
    missing = [c for c in stratum_keys if c not in df.columns]
    if missing:
        raise KeyError(f"predict_stratified_rate_benchmark: missing columns {missing}")
    keys = (
        pd.MultiIndex.from_frame(df[stratum_keys])
        if len(stratum_keys) > 1
        else df[stratum_keys[0]]
    )
    preds = lookup_table.reindex(keys).to_numpy()
    n_fallback = int(np.isnan(preds).sum())
    if n_fallback:
        fallback = float(lookup_table.mean())
        preds = np.where(np.isnan(preds), fallback, preds)
    return preds


def run_grouped_benchmark(
    df,
    group_col=GROUP_COLUMN,
    rate_col="rate_per_1000",
    exposure_col=EXPOSURE_COLUMN,
    split_col=SPLIT_COLUMN,
    stratum_keys=BENCHMARK_STRATUM_KEYS,
    n_splits=5,
):
    """Score the stratified-rate benchmark under the same municipality-GroupKFold protocol the
    tuning framework uses for every ML candidate, so "beat the floor" compares like for like.

    `df` must already be development-only. Returns (fold_level, summary): fold_level has one
    row per fold with the full compute_metrics() output plus train-side scores; summary matches
    the tuning framework's own row shape (model, cv_train_mae, cv_test_mae, cv_mae_std) so the
    benchmark's result can sit directly alongside the candidates' own summary table.
    """
    groups = df[group_col].to_numpy()
    n_groups = pd.Series(groups).nunique()
    if n_groups < n_splits:
        raise ValueError(
            f"Only {n_groups} municipalities available; need >= {n_splits} for "
            f"GroupKFold(n_splits={n_splits})."
        )

    gkf = GroupKFold(n_splits=n_splits)
    fold_rows = []
    for fold_idx, (train_idx, val_idx) in enumerate(gkf.split(df, groups=groups)):
        overlap = set(groups[train_idx]) & set(groups[val_idx])
        if overlap:
            raise ValueError(
                f"fold {fold_idx}: {len(overlap)} municipality(ies) appear on both sides of "
                f"the GroupKFold split: {sorted(overlap)[:5]}"
            )
        train_fold = df.iloc[train_idx]
        val_fold = df.iloc[val_idx]

        table = fit_stratified_rate_benchmark(
            train_fold, stratum_keys=stratum_keys, rate_col=rate_col,
            exposure_col=exposure_col, split_col=split_col,
        )
        train_preds = predict_stratified_rate_benchmark(table, train_fold, stratum_keys=stratum_keys)
        val_preds = predict_stratified_rate_benchmark(table, val_fold, stratum_keys=stratum_keys)

        train_metrics = compute_metrics(
            train_fold[rate_col], train_preds, exposure=train_fold[exposure_col]
        )
        val_metrics = compute_metrics(
            val_fold[rate_col], val_preds, exposure=val_fold[exposure_col]
        )
        fold_rows.append({
            "fold": fold_idx,
            "train_mae": train_metrics["exposure_weighted_mae"],
            "val_mae": val_metrics["exposure_weighted_mae"],
        })

    fold_level = pd.DataFrame(fold_rows)
    summary = {
        "model": "stratified_rate_benchmark",
        "cv_train_mae": fold_level["train_mae"].mean(),
        "cv_test_mae": fold_level["val_mae"].mean(),
        "cv_mae_std": fold_level["val_mae"].std(ddof=0),
    }
    return fold_level, summary


def calibration_table(y_true, y_pred, exposure, n_buckets=10):
    """Exposure-weighted predicted vs. observed rate by predicted-rate decile."""
    df = pd.DataFrame({"y_true": y_true, "y_pred": y_pred, "exposure": exposure})
    # duplicates="drop" silently returns fewer than n_buckets when y_pred has too few distinct
    # values for the requested quantile cuts -- report what was actually achieved.
    df["bucket"] = pd.qcut(df["y_pred"], q=n_buckets, duplicates="drop")
    n_actual = df["bucket"].nunique()
    if n_actual < n_buckets:
        print(f"    calibration_table: requested {n_buckets} buckets, y_pred only supports {n_actual} distinct cuts")
    rows = []
    for bucket, group in df.groupby("bucket", observed=True):
        rows.append({
            "bucket": str(bucket),
            "n_rows": len(group),
            "total_exposure": group["exposure"].sum(),
            "mean_predicted_rate": np.average(group["y_pred"], weights=group["exposure"]),
            "mean_observed_rate": np.average(group["y_true"], weights=group["exposure"]),
        })
    table = pd.DataFrame(rows)
    # This domain is genuinely zero-inflated: a bucket can legitimately have
    # mean_observed_rate == 0. Mark those buckets NaN instead of a silent inf.
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = table["mean_predicted_rate"] / table["mean_observed_rate"]
    table["calibration_ratio"] = ratio.where(table["mean_observed_rate"] > 0)
    return table


def rank_correlation_by_group(y_true, y_pred, exposure, group_ids):
    """Spearman rank correlation of predicted vs. observed event counts, aggregated by group.

    Scores whether the model correctly ranks *which* group (municipality, by convention) has
    the highest demand, not the raw rate error -- the business question this project answers.
    """
    df = pd.DataFrame({
        "group": group_ids,
        "true_count": np.asarray(y_true) * np.asarray(exposure),
        "pred_count": np.asarray(y_pred) * np.asarray(exposure),
    })
    agg = df.groupby("group", observed=True)[["true_count", "pred_count"]].sum()
    if len(agg) < 2:
        raise ValueError("rank_correlation_by_group needs at least 2 groups to rank.")
    correlation, p_value = spearmanr(agg["true_count"], agg["pred_count"])
    return {"spearman_r": correlation, "p_value": p_value, "n_groups": len(agg)}


def flag_small_count_strata(df, count_col="QT_BENEFICIARIOS_ATIVOS", threshold=100):
    """Flag strata whose count column is below threshold or missing (V1 rubric caveat).

    Default column name matches the V1 `beneficiary_links` dataset; pass the V2 column name
    (`QT_BENEFICIARIO_ATIVO`, singular) explicitly when calling this against a V2 frame.
    """
    if count_col not in df.columns:
        raise KeyError(
            f"'{count_col}' not found; flag_small_count_strata must be called against the "
            "pre-encoding table that still carries the count column."
        )
    return df[count_col].isna() | df[count_col].lt(threshold)
