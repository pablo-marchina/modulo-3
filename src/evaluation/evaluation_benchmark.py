"""Shared V2 evaluation module.

The single scoring path every ART-7 candidate and the stratified-rate benchmark import from,
instead of each reimplementing metrics independently. Scale and floor match the grouped
hyperparameter-tuning framework (#140, `7_model_comparison.ipynb`'s "Hyperparameter-tuning
interface" section) exactly, so a model scored here and a model scored there agree by
construction: values are assumed to already be on the `rate_per_1000` scale
(`claim_count / QT_BENEFICIARIO_ATIVO * 1000`) unless `rate_scale` says otherwise.

Metric contract (frozen before the sealed-holdout evaluation, so no formula below may change).
For row i, c_i is `claim_count`, e_i is `QT_BENEFICIARIO_ATIVO` and r_i = 1000 * c_i / e_i is
`rate_per_1000`, the target, in events per 1,000 active beneficiary links in the reference month.
A prediction r_hat_i is on the same scale and c_hat_i = r_hat_i * e_i / 1000.

- Primary, decides: exposure-weighted MAE = sum_i e_i |r_i - r_hat_i| / sum_i e_i, in events per
  1,000 links. Since e_i |r_i - r_hat_i| = 1000 |c_i - c_hat_i|, it equals the total absolute
  event-count miss per 1,000 links of the scored rows.
- Secondary, explains: event-count MAE = (1/n) sum_i |c_i - c_hat_i|, in events per cell. On one
  fixed set of rows it is the primary metric times sum_i e_i / (1000 n), so inside a fold it ranks
  models exactly like the primary; it re-expresses the error in events, it adds no new ranking.
- Secondary, explains: Poisson deviance = (1/n) sum_i 2 [r_i log(r_i / r_hat_i) - (r_i - r_hat_i)],
  unweighted, on the rate scale, with r_hat_i floored at 1e-9 (y log y = 0 when r_i = 0). It is
  the only secondary metric that scores the prediction as a count-model fit rather than as a
  distance, so it can disagree with the primary ranking.
- Diagnostics, qualify: fold standard deviation of the primary metric (ddof=0), the
  train-validation gap (validation minus train primary metric), calibration by predicted-rate
  bucket and municipality rank correlation. They flag instability or overfitting; they never rank.
- Legacy V1: unweighted MAE, RMSE and R², kept only for continuity with Section 4.3.

Every validation score comes from municipality-grouped folds (`GroupKFold(n_splits=5)`, groups =
`CD_MUNICIPIO_BENEFICIARIO`) on `development` rows only; `sealed_holdout` rows raise.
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
    "diagnostic": ["calibration_table", "rank_correlation", "cv_mae_std", "train_validation_gap"],
    "legacy_v1": ["mae", "rmse", "r2"],
}

N_SPLITS = 5  # municipality GroupKFold folds, shared by the tuning runner and the benchmark

# One written definition per metric, printed by the notebook and quoted by Section 4.4.1, so the
# text, the notebook and this module cannot describe different formulas.
METRIC_DEFINITIONS = {
    "exposure_weighted_mae": {
        "role": "primary",
        "formula": "sum(e_i * |r_i - r_hat_i|) / sum(e_i)",
        "unit": "events per 1,000 active beneficiary links",
        "weighting": "exposure (QT_BENEFICIARIO_ATIVO)",
    },
    "event_count_mae": {
        "role": "secondary",
        "formula": "mean(|c_i - c_hat_i|), c_hat_i = r_hat_i * e_i / 1000",
        "unit": "events per cell",
        "weighting": "none (exposure already enters through the count)",
    },
    "poisson_deviance": {
        "role": "secondary",
        "formula": "mean(2 * (r_i * log(r_i / r_hat_i) - (r_i - r_hat_i))), r_hat_i >= 1e-9",
        "unit": "deviance on the rate_per_1000 scale",
        "weighting": "none",
    },
    "cv_mae_std": {
        "role": "diagnostic",
        "formula": "std over folds (ddof=0) of the validation exposure-weighted MAE",
        "unit": "events per 1,000 active beneficiary links",
        "weighting": "one value per fold",
    },
    "train_validation_gap": {
        "role": "diagnostic",
        "formula": "mean validation exposure-weighted MAE - mean train exposure-weighted MAE",
        "unit": "events per 1,000 active beneficiary links",
        "weighting": "one value per fold",
    },
    "calibration_table": {
        "role": "diagnostic",
        "formula": "per predicted-rate decile: exposure-weighted mean predicted rate vs mean observed "
                   "rate; calibration_ratio = mean_predicted_rate / mean_observed_rate (NaN where the "
                   "observed rate is 0)",
        "unit": "rate_per_1000 by bucket, plus a dimensionless ratio",
        "weighting": "exposure within each bucket",
    },
    "rank_correlation": {
        "role": "diagnostic",
        "formula": "Spearman rho between predicted and observed event counts aggregated by "
                   "municipality (CD_MUNICIPIO_BENEFICIARIO), with its p-value",
        "unit": "dimensionless, in [-1, 1]",
        "weighting": "one point per group (unweighted counts)",
    },
    "mae": {
        "role": "legacy_v1",
        "formula": "mean(|r_i - r_hat_i|)",
        "unit": "events per 1,000 active beneficiary links",
        "weighting": "none (kept for continuity with Section 4.3)",
    },
    "rmse": {
        "role": "legacy_v1",
        "formula": "sqrt(mean((r_i - r_hat_i)^2))",
        "unit": "events per 1,000 active beneficiary links",
        "weighting": "none (kept for continuity with Section 4.3)",
    },
    "r2": {
        "role": "legacy_v1",
        "formula": "1 - sum((r_i - r_hat_i)^2) / sum((r_i - mean(r))^2)",
        "unit": "dimensionless",
        "weighting": "none (kept for continuity with Section 4.3)",
    },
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


def grouped_oof_evaluation(fit_predict, y, groups, exposure, n_splits=N_SPLITS, split=None, splitter=None):
    """Score any model out of fold under the shared municipality-GroupKFold protocol.

    `fit_predict(train_idx, val_idx)` fits on the training positions only and returns
    `(train_pred, val_pred)` on the `rate_per_1000` scale. `y`, `groups` and `exposure` are
    aligned by position. Pass the row's `split` labels as `split` to have the development-only
    boundary checked here too: any `sealed_holdout` label raises before a single fit.

    Returns (fold_level, summary). fold_level has one row per fold with the fold size, the train
    primary metric and the full V2 validation set (primary + both secondaries). summary keeps the
    tuning framework's column names (cv_train_mae, cv_test_mae, cv_mae_std) and adds the OOF
    secondary metrics and the train-validation gap, so every model in the comparison can be
    reported with the same metrics under the same folds.

    `splitter` is an optional scikit-learn group splitter (for example `GroupKFold(shuffle=True,
    random_state=seed)` for repeated folds); its `split(y, y, groups)` replaces the default
    `GroupKFold(n_splits)` and `n_splits` is then taken from it. Every guard here (the sealed-holdout
    check and the municipality-overlap check) applies to whatever folds it produces.
    """
    y = np.asarray(y, dtype=float)
    groups = np.asarray(groups)
    exposure = np.asarray(exposure, dtype=float)
    if not (len(y) == len(groups) == len(exposure)):
        raise ValueError("y, groups and exposure must have the same length.")
    if split is not None:
        leaked = int((np.asarray(split) == "sealed_holdout").sum())
        if leaked:
            raise ValueError(
                f"grouped_oof_evaluation received {leaked} sealed_holdout row(s); "
                "out-of-fold evidence is development-only."
            )
    if splitter is None:
        splitter = GroupKFold(n_splits=n_splits)
    else:
        n_splits = splitter.get_n_splits()
    n_groups = pd.Series(groups).nunique()
    if n_groups < n_splits:
        raise ValueError(
            f"Only {n_groups} municipalities available; need >= {n_splits} for "
            f"GroupKFold(n_splits={n_splits})."
        )

    fold_rows = []
    for fold_idx, (train_idx, val_idx) in enumerate(splitter.split(y, y, groups)):
        overlap = set(groups[train_idx]) & set(groups[val_idx])
        if overlap:
            raise ValueError(
                f"fold {fold_idx}: {len(overlap)} municipality(ies) appear on both sides of "
                f"the GroupKFold split: {sorted(overlap)[:5]}"
            )
        train_pred, val_pred = fit_predict(train_idx, val_idx)
        train_metrics = compute_metrics(y[train_idx], train_pred, exposure=exposure[train_idx])
        val_metrics = compute_metrics(y[val_idx], val_pred, exposure=exposure[val_idx])
        fold_rows.append({
            "fold": fold_idx,
            "n_val_rows": len(val_idx),
            "n_val_municipalities": int(pd.Series(groups[val_idx]).nunique()),
            "train_mae": train_metrics["exposure_weighted_mae"],
            "val_mae": val_metrics["exposure_weighted_mae"],
            "val_event_count_mae": val_metrics["event_count_mae"],
            "val_poisson_deviance": val_metrics["poisson_deviance"],
        })

    fold_level = pd.DataFrame(fold_rows)
    summary = {
        "cv_train_mae": fold_level["train_mae"].mean(),
        "cv_test_mae": fold_level["val_mae"].mean(),
        "cv_mae_std": fold_level["val_mae"].std(ddof=0),
        "cv_event_count_mae": fold_level["val_event_count_mae"].mean(),
        "cv_event_count_mae_std": fold_level["val_event_count_mae"].std(ddof=0),
        "cv_poisson_deviance": fold_level["val_poisson_deviance"].mean(),
        "cv_poisson_deviance_std": fold_level["val_poisson_deviance"].std(ddof=0),
        "train_validation_gap": fold_level["val_mae"].mean() - fold_level["train_mae"].mean(),
        "n_folds": n_splits,
    }
    return fold_level, summary


def estimator_oof_evaluation(make_estimator, X, y, groups, exposure, n_splits=N_SPLITS,
                             split=None, splitter=None):
    """grouped_oof_evaluation for a scikit-learn estimator, fit exactly the way the tuning
    runner fits it (exposure as `sample_weight`, rows taken by position from `X`), so a frozen
    configuration re-scored here reproduces the runner's own cv_test_mae and also gets the OOF
    secondary metrics. `make_estimator()` must return a fresh, unfitted estimator."""
    y_arr = np.asarray(y, dtype=float)
    w = np.asarray(exposure, dtype=float)
    take = X.iloc if hasattr(X, "iloc") else X

    def fit_predict(train_idx, val_idx):
        model = make_estimator()
        model.fit(take[train_idx], y_arr[train_idx], sample_weight=w[train_idx])
        return model.predict(take[train_idx]), model.predict(take[val_idx])

    return grouped_oof_evaluation(fit_predict, y_arr, groups, w, n_splits=n_splits, split=split, splitter=splitter)


def run_grouped_benchmark(
    df,
    group_col=GROUP_COLUMN,
    rate_col="rate_per_1000",
    exposure_col=EXPOSURE_COLUMN,
    split_col=SPLIT_COLUMN,
    stratum_keys=BENCHMARK_STRATUM_KEYS,
    n_splits=N_SPLITS,
    splitter=None,
):
    """Score the stratified-rate benchmark under the same municipality-GroupKFold protocol the
    tuning framework uses for every ML candidate, so "beat the floor" compares like for like.

    `df` must already be development-only (the fit refuses sealed_holdout rows). Returns
    (fold_level, summary) from grouped_oof_evaluation, with `model` added to the summary so the
    benchmark's row sits directly alongside the candidates' own summary table.
    """
    df = df.reset_index(drop=True)

    def fit_predict(train_idx, val_idx):
        train_fold = df.iloc[train_idx]
        table = fit_stratified_rate_benchmark(
            train_fold, stratum_keys=stratum_keys, rate_col=rate_col,
            exposure_col=exposure_col, split_col=split_col,
        )
        return (
            predict_stratified_rate_benchmark(table, train_fold, stratum_keys=stratum_keys),
            predict_stratified_rate_benchmark(table, df.iloc[val_idx], stratum_keys=stratum_keys),
        )

    fold_level, summary = grouped_oof_evaluation(
        fit_predict, df[rate_col], df[group_col], df[exposure_col], n_splits=n_splits,
        split=df[split_col] if split_col in df.columns else None, splitter=splitter,
    )
    return fold_level, {"model": "stratified_rate_benchmark", **summary}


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
    """Flag strata whose count column is below threshold or missing (the V1 small-count caveat).

    Default column name matches the V1 `beneficiary_links` dataset; pass the V2 column name
    (`QT_BENEFICIARIO_ATIVO`, singular) explicitly when calling this against a V2 frame.
    """
    if count_col not in df.columns:
        raise KeyError(
            f"'{count_col}' not found; flag_small_count_strata must be called against the "
            "pre-encoding table that still carries the count column."
        )
    return df[count_col].isna() | df[count_col].lt(threshold)


def _selfcheck() -> None:
    """Checks on synthetic data only: `python src/evaluation/evaluation_benchmark.py`."""
    from sklearn.linear_model import PoissonRegressor

    rng = np.random.default_rng(42)
    n = 600
    df = pd.DataFrame({
        GROUP_COLUMN: rng.integers(0, 40, n).astype(str),
        STATE_COLUMN: rng.choice(["AC", "AM", "PA"], n),
        "category": rng.choice(["imaging", "biopsy"], n),
        "age_bucket": rng.choice(["<40", "40-49", "50-59"], n),
        "SEXO": rng.choice(["Feminino", "Masculino"], n),
        EXPOSURE_COLUMN: rng.integers(10, 5000, n),
        SPLIT_COLUMN: "development",
    })
    df["claim_count"] = rng.poisson(df[EXPOSURE_COLUMN] * 2.4 / 1000)
    df["rate_per_1000"] = df["claim_count"] / df[EXPOSURE_COLUMN] * RATE_SCALE
    y, e = df["rate_per_1000"].to_numpy(), df[EXPOSURE_COLUMN].to_numpy(float)
    pred = np.full(n, y.mean())

    ew = exposure_weighted_mae(y, pred, e)
    counts, pred_counts = y * e / RATE_SCALE, pred * e / RATE_SCALE
    # The written formula and its event-count identity must both hold.
    assert np.isclose(ew, np.sum(e * np.abs(y - pred)) / e.sum())
    assert np.isclose(ew, RATE_SCALE * np.abs(counts - pred_counts).sum() / e.sum())
    assert np.isclose(event_count_mae(y, pred, e), ew * e.sum() / (RATE_SCALE * n))
    assert np.isfinite(safe_mean_poisson_deviance(y, np.zeros(n)))
    # The hierarchy and the written definitions must be the same set: every metric in the
    # hierarchy has a definition, and every definition belongs to a hierarchy group (no orphans).
    hierarchy = {m for group in METRIC_HIERARCHY.values() for m in group}
    defined = set(METRIC_DEFINITIONS)
    assert hierarchy == defined, (
        f"METRIC_HIERARCHY and METRIC_DEFINITIONS disagree: "
        f"missing definitions {sorted(hierarchy - defined)}; "
        f"undefined-in-hierarchy {sorted(defined - hierarchy)}"
    )
    for name, spec in METRIC_DEFINITIONS.items():
        assert set(spec) == {"role", "formula", "unit", "weighting"}, name
        assert spec["role"] in METRIC_HIERARCHY, name

    fold_level, summary = run_grouped_benchmark(df)
    assert len(fold_level) == N_SPLITS and summary["n_folds"] == N_SPLITS
    for key in ("cv_test_mae", "cv_event_count_mae", "cv_poisson_deviance", "train_validation_gap"):
        assert np.isfinite(summary[key]), key
    assert np.isclose(summary["train_validation_gap"], summary["cv_test_mae"] - summary["cv_train_mae"])

    X = pd.get_dummies(df[BENCHMARK_STRATUM_KEYS]).astype(float)
    _, est_summary = estimator_oof_evaluation(
        lambda: PoissonRegressor(alpha=0.01, max_iter=300), X, y, df[GROUP_COLUMN], e,
    )
    assert np.isfinite(est_summary["cv_test_mae"])

    try:
        run_grouped_benchmark(df.assign(**{SPLIT_COLUMN: "sealed_holdout"}))
    except ValueError:
        pass
    else:
        raise AssertionError("sealed_holdout rows reached the benchmark")
    try:
        grouped_oof_evaluation(lambda a, b: (y[a], y[b]), y, df[GROUP_COLUMN], e,
                               split=np.where(np.arange(n) == 0, "sealed_holdout", "development"))
    except ValueError:
        pass
    else:
        raise AssertionError("grouped_oof_evaluation accepted a sealed_holdout row")
    print("evaluation_benchmark self-check OK")


if __name__ == "__main__":
    _selfcheck()
