"""Artifact 8 municipality segmentation (#178), July 2025 only.

Unsupervised KMeans over municipality-level features built from the frozen July 2025 modeling
dataset. No target is used to fit the clusters, so this is a descriptive segmentation, not a
predictor. The stratified-rate benchmark (`evaluation_benchmark.fit_stratified_rate_benchmark`)
supplies the per-row predicted rate for the observed-versus-predicted gap in each segment.

The sealed holdout boundary is structural: the benchmark is fitted on development rows only, and
the StandardScaler, the k search and the final KMeans are fitted on the support-filtered fit set
(development municipalities whose de-duplicated total exposure clears `MIN_FIT_EXPOSURE`) only. All
450 municipalities are then transformed and predicted with those frozen fit-set quantities, so
every one gets a label while none of them influences a fitted value. The numbers this module writes
carry `k_selection_scope` and `final_fit_scope` set to `development_only_and_support_filtered` so
a reader can check that claim against the artifact.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import tempfile
from pathlib import Path

# Byte-reproducible artifacts: KMeans sums squared distances in an OpenMP-parallel reduction, and the
# reduction order (so the last bits of `inertia_`) depends on the thread count. Pin every numeric
# backend to one thread before numpy/scikit-learn import, so repeated runs write byte-identical JSON.
for _thread_variable in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ[_thread_variable] = "1"
del _thread_variable

# The thread pins above must run before the numeric libraries load, so these imports deliberately
# follow executable code (ruff's E402 is suppressed, matching the repo's other deferred imports).
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.cluster import KMeans  # noqa: E402
from sklearn.metrics import silhouette_score  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]

REFERENCE_MONTH = "202507"
DATASET_PATH = Path(f"data/interim/modeling_dataset_v2_{REFERENCE_MONTH}.csv")
SEGMENTATION_JSON_PATH = Path(
    f"assets/final_model/municipality_segmentation_{REFERENCE_MONTH}.json"
)
SEGMENT_LABELS_PATH = Path(
    f"assets/final_model/municipality_segment_labels_{REFERENCE_MONTH}.csv"
)
# The CSV twin above is blocked by the `*.csv` ignore rule, so this JSON is the committed,
# inspectable labels artifact for AC3, written from the same frame in the same row order.
SEGMENT_LABELS_JSON_PATH = Path(
    f"assets/final_model/municipality_segment_labels_{REFERENCE_MONTH}.json"
)
SEGMENTATION_REPORT_PATH = Path(
    f"assets/final_model/municipality_segmentation_{REFERENCE_MONTH}.md"
)
SEGMENTATION_FIGURE_PATH = Path(
    f"assets/final_model/figures/municipality_segmentation_{REFERENCE_MONTH}.png"
)

GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
CATEGORY_COLUMN = "category"
AGE_COLUMN = "age_bucket"
SEX_COLUMN = "SEXO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
CLAIM_COUNT_COLUMN = "claim_count"
TARGET_COLUMN = "rate_per_1000"
SPLIT_COLUMN = "split"

DEVELOPMENT_SPLIT = "development"
SEALED_SPLIT = "sealed_holdout"

SERVICES = (
    "breast_imaging",
    "biopsy_diagnostic",
    "radiotherapy",
    "hormonal_targeted_therapy",
    "other_procedural",
)
AGE_BUCKETS = ("<40", "40-49", "50-59", "60-69", "70+", "Unknown")
SEXO_LEVELS = ("Feminino", "Masculino")

RANDOM_STATE = 42
K_RANGE = range(3, 9)
KMEANS_N_INIT = 10
TIE_BREAK_RULE = "highest silhouette; ties resolved toward the smaller k"

# Below this de-duplicated total active-beneficiary exposure a municipality's observed per-service
# rate is a small-count ratio (a handful of events over a few hundred true beneficiaries), so its
# silhouette would let sampling noise define the segments instead of a real service pattern. The
# threshold is in true units -- one exposure value per (municipality, age bucket, SEXO) cell, not
# the fivefold sum over the service rows -- so it is 1/5 of the former raw-row cutoff. These
# municipalities are kept out of every fitted quantity -- the StandardScaler, the k search and the
# final KMeans -- but are still assigned a label by prediction.
MIN_FIT_EXPOSURE = 1_000
# A support threshold that leaves fewer municipalities than this is a misconfiguration, not a
# result; KMeans needs at least as many points as clusters, and a smaller fit set cannot support
# a stable 3-way split, so the module refuses it rather than degenerate silently.
MIN_FIT_MUNICIPALITIES = 30
# Alternative support thresholds scored in the k-selection sensitivity note, in the same
# de-duplicated units. Each is 1/5 of the former raw-row cutoff, so they select the identical fit
# sets. Only the k-selection silhouettes are recomputed per threshold; the final model and every
# label use MIN_FIT_EXPOSURE.
SENSITIVITY_THRESHOLDS = (200, 1_000, 2_000)
# Tolerance for calling the per-service exposure share constant. July V2 copies one cell exposure
# into all five category rows, so the share is exactly 1/5; the guard measures it rather than
# asserting it, and the selfcheck feeds a frame with a real mix and expects the flag to flip.
SERVICE_SHARE_ATOL = 1e-9

FIT_SCOPE = "development_only_and_support_filtered"

# July V2 copies one cell's exposure into all five `category` rows, so any municipality-level sum
# over raw rows counts each beneficiary five times. Municipality exposure is reported in true units
# -- one value per (municipality, age bucket, SEXO) cell, summed -- and this phrase keeps the report
# and the per-segment sentences on that unit.
EXPOSURE_UNIT = "active beneficiaries (de-duplicated across the five service rows)"

# The design rationale for the shared exposure, reused verbatim by the report subsection and the
# `service_axis` JSON block so the two cannot drift.
SERVICE_SHARING_RATIONALE = (
    "Exposure is shared rather than apportioned by design: the data carries no service-specific "
    "population at risk -- there is no eligibility or biomarker information attributing "
    "beneficiaries to a particular service -- so nothing supports splitting a municipality's active "
    "beneficiaries across the five services, and apportioning by each service's share of claims was "
    "rejected because it would make the denominator depend on the numerator. Exposure is therefore "
    "one value per (municipality, age bucket, SEXO) cell, reused verbatim by all five service rows, "
    "so the measured per-service exposure share is exactly 0.2 for every service in all 450 "
    "municipalities. The rule that follows is that exposure must never be summed across services -- "
    "that counts each link five times -- and the module enforces it: `_cell_exposure()` "
    "de-duplicates to one value per cell before any municipality sum, and raises if a cell's "
    "exposure is ever non-constant."
)

# Frozen July 2025 split counts; update all three together for another reference month.
N_MUNICIPALITIES = 450
N_DEV_MUNICIPALITIES = 357
N_SEALED_MUNICIPALITIES = 93

SEALED_HOLDOUT_POLICY = (
    "The sealed holdout municipalities never influence any fitted quantity: the benchmark, the "
    "KMeans models and the StandardScaler are fitted on the support-filtered development fit set "
    "only, and the sealed rows are only transformed and predicted with those frozen values."
)

SENSITIVITY_NOTE = (
    "Only the k-selection silhouettes are recomputed for the alternative support thresholds; the "
    f"final model and every label use MIN_FIT_EXPOSURE = {MIN_FIT_EXPOSURE} {EXPOSURE_UNIT} alone."
)


def load_evaluation_module(repo_root=REPO_ROOT):
    """Load `src/evaluation/evaluation_benchmark.py` by path, the repo's cross-module pattern."""
    path = repo_root / "src" / "evaluation" / "evaluation_benchmark.py"
    spec = importlib.util.spec_from_file_location("evaluation_benchmark", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_dataset(repo_root=REPO_ROOT):
    """Read the July 2025 dataset, split it, and assert the frozen development/sealed boundary."""
    frame = pd.read_csv(repo_root / DATASET_PATH, dtype={GROUP_COLUMN: str})
    dev = frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT].copy()
    sealed = frame.loc[frame[SPLIT_COLUMN] == SEALED_SPLIT].copy()

    dev_ids = pd.Index(sorted(dev[GROUP_COLUMN].unique()))
    sealed_ids = pd.Index(sorted(sealed[GROUP_COLUMN].unique()))
    overlap = dev_ids.intersection(sealed_ids)
    if len(overlap):
        raise ValueError(
            f"{len(overlap)} municipality(ies) appear in both splits: {list(overlap)[:5]}"
        )
    if len(dev_ids) != N_DEV_MUNICIPALITIES:
        raise ValueError(
            f"expected {N_DEV_MUNICIPALITIES} development municipalities, found {len(dev_ids)}"
        )
    if len(sealed_ids) != N_SEALED_MUNICIPALITIES:
        raise ValueError(
            f"expected {N_SEALED_MUNICIPALITIES} sealed municipalities, found {len(sealed_ids)}"
        )
    return frame, dev, sealed


def _feature_columns(
    services=SERVICES, age_buckets=AGE_BUCKETS, sexo_levels=SEXO_LEVELS
):
    return [
        *[f"obs_rate_{service}" for service in services],
        *[f"pred_rate_{service}" for service in services],
        *[f"age_share_{bucket}" for bucket in age_buckets],
        *[f"sex_share_{level}" for level in sexo_levels],
        "log_exposure",
    ]


def _cell_exposure(full_df, group_col, age_col, sex_col, exposure_col):
    """One exposure value per (municipality, age bucket, SEXO) cell, after a constancy check.

    WHY: July V2 copies one cell's exposure into all five service `category` rows, so summing raw
    rows counts every beneficiary link five times. Collapsing to the cell's single value first keeps
    municipality totals in true units. The constancy check means a future dataset that apportions
    exposure per category raises here instead of silently shifting the scale by the number of
    categories.
    """
    cell = full_df.groupby([group_col, age_col, sex_col], observed=True)[exposure_col]
    distinct = cell.nunique()
    if (distinct > 1).any():
        offending = list(distinct.index[distinct > 1][:5])
        raise ValueError(
            f"{int((distinct > 1).sum())} exposure cell(s) carry more than one value: "
            f"{offending}"
        )
    return cell.first()


def build_municipality_features(
    full_df,
    benchmark_table,
    evaluation_module,
    services=SERVICES,
    age_buckets=AGE_BUCKETS,
    sexo_levels=SEXO_LEVELS,
    group_col=GROUP_COLUMN,
    category_col=CATEGORY_COLUMN,
    age_col=AGE_COLUMN,
    sex_col=SEX_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
    claim_col=CLAIM_COUNT_COLUMN,
    stratum_keys=None,
    expected_municipalities=None,
):
    """One row per municipality with the 19 columns `_feature_columns` fixes, in that order.

    `obs_rate_<service>` is the municipality's exposure-weighted observed rate in that service
    (`1000 * sum(claim_count) / sum(exposure)`), `pred_rate_<service>` is its exposure-weighted
    benchmark rate, the share columns are exposure shares, and `log_exposure` is the log of the
    municipality's de-duplicated total exposure (one value per age bucket x SEXO cell). Every
    municipality in the July data serves all five services, so the per-service rates have no zero
    denominator; a frame that breaks that raises rather than emitting NaN.
    """
    if stratum_keys is None:
        stratum_keys = evaluation_module.BENCHMARK_STRATUM_KEYS

    frame = full_df.copy()
    frame["_pred_rate"] = evaluation_module.predict_stratified_rate_benchmark(
        benchmark_table, frame, stratum_keys=stratum_keys
    )
    if not np.isfinite(frame["_pred_rate"]).all():
        raise ValueError(
            "benchmark prediction produced non-finite rates on the municipality frame"
        )

    per_service = frame.groupby([group_col, category_col], observed=True)
    claims = (
        per_service[claim_col]
        .sum()
        .unstack(category_col)
        .reindex(columns=list(services))
    )
    service_exposure = (
        per_service[exposure_col]
        .sum()
        .unstack(category_col)
        .reindex(columns=list(services))
    )
    weighted_pred = (
        frame.assign(_num=frame["_pred_rate"] * frame[exposure_col])
        .groupby([group_col, category_col], observed=True)["_num"]
        .sum()
        .unstack(category_col)
        .reindex(columns=list(services))
    )
    if claims.isna().any().any() or service_exposure.isna().any().any():
        raise ValueError(
            "a municipality is missing one of the five services; the rate is undefined"
        )

    # Municipality exposure is de-duplicated to one value per age bucket x SEXO cell before any
    # municipality-level sum; the age/sex shares below use the same frame so their numerator and
    # denominator stay on one scale.
    cells = _cell_exposure(frame, group_col, age_col, sex_col, exposure_col)
    total_exposure = cells.groupby(group_col, observed=True).sum()

    obs_rates = (1000.0 * claims / service_exposure).rename(
        columns={service: f"obs_rate_{service}" for service in services}
    )
    pred_rates = (weighted_pred / service_exposure).rename(
        columns={service: f"pred_rate_{service}" for service in services}
    )
    # A municipality that never shows an age bucket or a sex still has that share equal to zero;
    # unstack leaves those absent combinations NaN, and reindex(fill_value=) does not backfill NaN.
    age_share = (
        cells.groupby([group_col, age_col], observed=True)
        .sum()
        .unstack(age_col)
        .reindex(columns=list(age_buckets))
        .fillna(0.0)
        .div(total_exposure, axis=0)
    )
    age_share.columns = [f"age_share_{bucket}" for bucket in age_buckets]
    sex_share = (
        cells.groupby([group_col, sex_col], observed=True)
        .sum()
        .unstack(sex_col)
        .reindex(columns=list(sexo_levels))
        .fillna(0.0)
        .div(total_exposure, axis=0)
    )
    sex_share.columns = [f"sex_share_{level}" for level in sexo_levels]
    log_exposure = np.log(total_exposure).rename("log_exposure")

    features = pd.concat(
        [obs_rates, pred_rates, age_share, sex_share, log_exposure], axis=1
    ).sort_index()
    features.index.name = group_col

    expected_columns = _feature_columns(services, age_buckets, sexo_levels)
    if list(features.columns) != expected_columns:
        raise ValueError(f"feature columns drifted: {list(features.columns)}")
    if features.shape[1] != len(expected_columns):
        raise ValueError(
            f"expected {len(expected_columns)} feature columns, got {features.shape[1]}"
        )
    if expected_municipalities is not None and len(features) != expected_municipalities:
        raise ValueError(
            f"expected {expected_municipalities} municipality rows, got {len(features)}"
        )
    if features.isna().any().any():
        raise ValueError("municipality feature matrix contains NaN")
    return features


def fit_scaler(X_fit):
    """StandardScaler fitted on the support-filtered development fit rows only."""
    return StandardScaler().fit(X_fit.to_numpy(dtype=float))


def transform_features(scaler, X):
    """Apply a development-fitted scaler to any municipality matrix, keeping index and columns."""
    matrix = scaler.transform(X.to_numpy(dtype=float))
    return pd.DataFrame(matrix, index=X.index, columns=X.columns)


def municipality_exposure(
    full_df,
    group_col=GROUP_COLUMN,
    age_col=AGE_COLUMN,
    sex_col=SEX_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
):
    """Per-municipality de-duplicated exposure, the fit-support and weighting quantity.

    The value is in true units: one exposure per (municipality, age bucket, SEXO) cell, then summed
    by municipality, so the five service-category rows of a cell are counted once, not five times.
    """
    cells = _cell_exposure(full_df, group_col, age_col, sex_col, exposure_col)
    return cells.groupby(group_col, observed=True).sum()


def select_fit_municipalities(
    exposure,
    dev_municipalities,
    sealed_municipalities,
    threshold=MIN_FIT_EXPOSURE,
    min_size=MIN_FIT_MUNICIPALITIES,
):
    """Development municipalities whose de-duplicated total exposure clears the fit-support threshold.

    WHY: below the threshold a municipality's observed service rates are small-count ratios, so
    letting them fit would define segments out of sampling noise. Every returned id is asserted to
    be a development municipality, to be disjoint from the sealed holdout, and the set is asserted
    to be non-empty and at least `min_size` strong so a bad threshold cannot degenerate silently.
    """
    dev_index = pd.Index(dev_municipalities)
    dev_exposure = exposure.reindex(dev_index)
    if dev_exposure.isna().any():
        raise ValueError("fit support selection is missing a development municipality")
    fit_index = pd.Index(sorted(dev_exposure.index[dev_exposure >= threshold]))
    if not len(fit_index):
        raise ValueError(
            f"no development municipality reaches the fit-support threshold {threshold}"
        )
    leaked = fit_index.intersection(pd.Index(sealed_municipalities))
    if len(leaked):
        raise ValueError(
            f"fit set contains sealed municipality(ies): {sorted(leaked)[:5]}"
        )
    if not fit_index.isin(dev_index).all():
        raise ValueError("fit set is not a subset of the development municipalities")
    if len(fit_index) < min_size:
        raise ValueError(
            f"fit set has {len(fit_index)} municipalities, fewer than the {min_size} KMeans needs"
        )
    return fit_index


def _argmax_smaller_k(scores):
    """Choose the k with the highest silhouette; a tie resolves to the smaller k."""
    best = scores["silhouette"].max()
    winners = scores.loc[scores["silhouette"] == best, "k"]
    return int(winners.min())


def select_k(
    X_fit_scaled,
    k_range=K_RANGE,
    random_state=RANDOM_STATE,
    fit_municipalities=None,
    sealed_municipalities=None,
    n_init=KMEANS_N_INIT,
):
    """Score KMeans for every k in `k_range` on the fit set and return (k_star, scores).

    The caller may pass the two municipality id sets so the scope is asserted before any fit: the
    matrix index must equal the fit-set ids exactly and never contain a sealed id. The scores
    table has one row per k with `inertia` and `silhouette`.
    """
    if not X_fit_scaled.index.is_unique:
        raise ValueError("fit feature matrix has duplicate municipality indices")
    if fit_municipalities is not None:
        if set(X_fit_scaled.index) != set(fit_municipalities):
            raise ValueError(
                "k selection matrix index is not exactly the support-filtered fit set"
            )
    if sealed_municipalities is not None:
        leaked = set(X_fit_scaled.index) & set(sealed_municipalities)
        if leaked:
            raise ValueError(
                f"k selection matrix contains sealed municipality(ies): {sorted(leaked)[:5]}"
            )

    matrix = X_fit_scaled.to_numpy(dtype=float)
    rows = []
    for k in k_range:
        model = KMeans(n_clusters=k, n_init=n_init, random_state=random_state).fit(
            matrix
        )
        rows.append(
            {
                "k": int(k),
                "inertia": float(model.inertia_),
                "silhouette": float(
                    silhouette_score(matrix, model.labels_, metric="euclidean")
                ),
            }
        )
    scores = pd.DataFrame(rows)
    return _argmax_smaller_k(scores), scores


def support_filter_sensitivity(
    features,
    exposure,
    dev_municipalities,
    sealed_municipalities,
    thresholds=SENSITIVITY_THRESHOLDS,
    k_range=K_RANGE,
    random_state=RANDOM_STATE,
    n_init=KMEANS_N_INIT,
):
    """Chosen k and silhouette for each alternative fit-support threshold, as a sensitivity note.

    Each threshold re-runs the whole k-selection recipe on its own support-filtered fit set (own
    scaler, own silhouettes) so the reader can see whether the chosen k is an artefact of the one
    threshold in force. No final model and no label are fitted for any threshold bar
    `MIN_FIT_EXPOSURE`; this function returns records only.
    """
    records = []
    for threshold in thresholds:
        fit_index = select_fit_municipalities(
            exposure, dev_municipalities, sealed_municipalities, threshold
        )
        scaler = fit_scaler(features.loc[fit_index])
        scaled = transform_features(scaler, features.loc[fit_index])
        chosen_k, scores = select_k(
            scaled,
            k_range,
            random_state,
            fit_municipalities=fit_index,
            sealed_municipalities=sealed_municipalities,
            n_init=n_init,
        )
        chosen = scores.loc[scores["k"] == chosen_k].iloc[0]
        records.append(
            {
                "threshold": int(threshold),
                "n_fit_municipalities": int(len(fit_index)),
                "chosen_k": int(chosen_k),
                "silhouette": float(chosen["silhouette"]),
            }
        )
    return records


def assign_and_label(model, X_all_scaled, exposure, group_col=GROUP_COLUMN):
    """Predict every municipality with the fit-set-fitted model and renumber to S1..Sk.

    Clusters are renumbered by descending total exposure, then descending member count, then
    ascending smallest municipality code, so the labels are stable across runs.
    """
    clusters = model.predict(X_all_scaled.to_numpy(dtype=float))
    index = X_all_scaled.index
    if hasattr(exposure, "reindex"):
        exposure_values = exposure.reindex(index).to_numpy(dtype=float)
    else:
        exposure_values = np.asarray(exposure, dtype=float)

    frame = pd.DataFrame(
        {"cluster": clusters, "exposure": exposure_values}, index=index
    )
    frame.index.name = group_col
    summary = frame.groupby("cluster", observed=True).agg(
        total_exposure=("exposure", "sum"),
        n_municipalities=("exposure", "size"),
    )
    summary["smallest_municipality"] = (
        frame.reset_index().groupby("cluster", observed=True)[group_col].min()
    )
    summary = summary.sort_values(
        ["total_exposure", "n_municipalities", "smallest_municipality"],
        ascending=[False, False, True],
    )
    mapping = {cluster: f"S{rank + 1}" for rank, cluster in enumerate(summary.index)}
    labels = frame["cluster"].map(mapping).rename("segment_label")
    return labels


def municipality_service_exposure(
    full_df,
    services=SERVICES,
    group_col=GROUP_COLUMN,
    category_col=CATEGORY_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
):
    """Per-municipality exposure in each service, the weight that pools a segment's service rates."""
    return (
        full_df.groupby([group_col, category_col], observed=True)[exposure_col]
        .sum()
        .unstack(category_col)
        .reindex(columns=list(services))
    )


def service_axis_diagnostics(
    full_df,
    services=SERVICES,
    group_col=GROUP_COLUMN,
    category_col=CATEGORY_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
    claim_col=CLAIM_COUNT_COLUMN,
    tolerance=SERVICE_SHARE_ATOL,
):
    """Measure whether the clustered frame carries any between-municipality service mix.

    WHY: in the July V2 domain one cell's exposure is copied across all five `category` rows (see
    the cross join in `notebooks/2_data_pipeline.ipynb`), so every service shares a denominator and
    the service axis carries no mix signal. This is measured from the frame itself, not asserted: a
    future dataset change flips `mix_degenerate`, and the report then reports the measured
    variation instead of the constant-share sentence.
    """
    per_service = full_df.groupby([group_col, category_col], observed=True)
    exposure = (
        per_service[exposure_col]
        .sum()
        .unstack(category_col)
        .reindex(columns=list(services))
    )
    claims = (
        per_service[claim_col]
        .sum()
        .unstack(category_col)
        .reindex(columns=list(services))
    )
    if exposure.isna().any().any() or claims.isna().any().any():
        raise ValueError("a municipality is missing one of the modeled services")

    share = exposure.div(exposure.sum(axis=1), axis=0)
    expected = 1.0 / len(services)
    max_deviation = float(np.abs(share.to_numpy() - expected).max())
    constant = bool(max_deviation <= tolerance)

    total_claims = float(claims.to_numpy().sum())
    if total_claims <= 0:
        raise ValueError("the frame has no claims to share across services")
    claim_share = claims.sum(axis=0) / total_claims

    n_municipalities = int(len(share))
    note = (
        f"per-service exposure share is constant at 1/{len(services)} across all "
        f"{n_municipalities} municipalities, so the service axis carries no between-municipality "
        "signal"
        if constant
        else f"per-service exposure share varies across the {n_municipalities} municipalities "
        f"(max deviation {max_deviation:.3e} from 1/{len(services)}), so the service axis carries a "
        "mix signal"
    )
    return {
        "per_service_exposure_share": {
            service: float(share[service].mean()) for service in services
        },
        "per_service_claim_share": {
            service: float(claim_share[service]) for service in services
        },
        "exposure_share_min": float(share.to_numpy().min()),
        "exposure_share_max": float(share.to_numpy().max()),
        "exposure_share_std_across_municipalities": float(share.std(axis=0).max()),
        "expected_constant_share": float(expected),
        "max_exposure_share_deviation": max_deviation,
        "constant_share_tolerance": float(tolerance),
        "mix_degenerate": constant,
        "n_municipalities": n_municipalities,
        "note": note,
    }


def _profile_columns(services):
    return [
        "n_municipalities",
        "total_exposure",
        "exposure_share",
        "median_exposure",
        *[f"volume_{service}" for service in services],
        *[f"observed_rate_{service}" for service in services],
        *[f"predicted_rate_{service}" for service in services],
        *[f"gap_{service}" for service in services],
        "mean_gap",
        "dominant_age_bucket",
        "dominant_age_share",
        "female_share",
    ]


def _segment_record(
    members, features, exposure, service_exposure, services, age_buckets, sexo_levels
):
    member_exposure = exposure.loc[members]
    total_exposure = float(member_exposure.sum())
    if total_exposure <= 0:
        raise ValueError("segment has no exposure")
    segment_service_exposure = service_exposure.loc[members]

    record = {
        "n_municipalities": int(len(members)),
        "total_exposure": total_exposure,
        "median_exposure": float(member_exposure.median()),
    }
    volumes = []
    gaps = []
    for service in services:
        service_total = float(segment_service_exposure[service].sum())
        if service_total <= 0:
            raise ValueError(f"segment has no exposure for service {service}")
        observed_numerator = float(
            (
                features.loc[members, f"obs_rate_{service}"]
                * segment_service_exposure[service]
            ).sum()
        )
        predicted_numerator = float(
            (
                features.loc[members, f"pred_rate_{service}"]
                * segment_service_exposure[service]
            ).sum()
        )
        observed = observed_numerator / service_total
        predicted = predicted_numerator / service_total
        volume = observed_numerator / 1000.0
        record[f"volume_{service}"] = volume
        record[f"observed_rate_{service}"] = observed
        record[f"predicted_rate_{service}"] = predicted
        record[f"gap_{service}"] = observed - predicted
        volumes.append(volume)
        gaps.append(observed - predicted)

    volume_array = np.asarray(volumes, dtype=float)
    gap_array = np.asarray(gaps, dtype=float)
    record["mean_gap"] = (
        float(np.sum(volume_array * gap_array) / volume_array.sum())
        if volume_array.sum() > 0
        else float(np.mean(gap_array))
    )

    age_columns = [f"age_share_{bucket}" for bucket in age_buckets]
    age_share = (
        features.loc[members, age_columns]
        .mul(member_exposure, axis=0)
        .sum()
        .div(total_exposure)
    )
    record["dominant_age_bucket"] = age_share.idxmax()[len("age_share_") :]
    record["dominant_age_share"] = float(age_share.max())
    record["female_share"] = float(
        features.loc[members, f"sex_share_{sexo_levels[0]}"].mul(member_exposure).sum()
        / total_exposure
    )
    return record


def segment_profile(
    labels,
    features,
    exposure,
    service_exposure,
    services=SERVICES,
    age_buckets=AGE_BUCKETS,
    sexo_levels=SEXO_LEVELS,
):
    """Per-segment profile table plus the overall row, both on the same columns and weights."""
    grand_total = float(exposure.sum())
    label_order = sorted(labels.unique(), key=lambda label: int(label[1:]))
    records = {}
    for label in label_order:
        members = labels.index[labels == label]
        record = _segment_record(
            members,
            features,
            exposure,
            service_exposure,
            services,
            age_buckets,
            sexo_levels,
        )
        record["exposure_share"] = record["total_exposure"] / grand_total
        records[label] = record

    overall_record = _segment_record(
        features.index,
        features,
        exposure,
        service_exposure,
        services,
        age_buckets,
        sexo_levels,
    )
    overall_record["exposure_share"] = 1.0

    columns = _profile_columns(services)
    stats = pd.DataFrame.from_dict(records, orient="index").reindex(columns=columns)
    stats.index.name = "segment_label"
    overall = pd.Series(overall_record).reindex(columns)
    overall.name = "overall"
    return stats, overall


def _plural(count, singular, plural):
    """Singular noun for a count of one, plural otherwise, so the clauses read as prose."""
    return singular if count == 1 else plural


def _rank_services_by_volume(row, n, services=SERVICES):
    """Service names by descending observed volume, ties broken by ascending service name."""
    ordered = sorted(
        ((service, float(row[f"volume_{service}"])) for service in services),
        key=lambda item: (-item[1], item[0]),
    )
    return [service for service, _ in ordered[:n]]


def _business_profile(row, overall, services=SERVICES):
    """Activity tier, dominant observed service and its volume share, the facts behind the business line.

    Activity compares the segment's breast-imaging rate -- the service carrying almost all observed
    volume -- with the cohort's; the dominant service and its share come straight from the observed
    volumes the stats table already holds.
    """
    volumes = {service: float(row[f"volume_{service}"]) for service in services}
    total_volume = sum(volumes.values())
    if total_volume <= 0:
        raise ValueError("segment has no observed volume for a business description")
    dominant_service = _rank_services_by_volume(row, 1, services)[0]
    activity = (
        "high"
        if float(row["observed_rate_breast_imaging"])
        >= float(overall["observed_rate_breast_imaging"])
        else "low"
    )
    return {
        "activity": activity,
        "dominant_service": dominant_service,
        "dominant_share": volumes[dominant_service] / total_volume,
    }


def describe_segment(row, overall, services=SERVICES):
    """Fixed-template clauses for one segment, each paired with the check its sentence asserts."""
    label = row.name
    n_municipalities = int(row["n_municipalities"])
    total_municipalities = int(overall["n_municipalities"])
    exposure_share = float(row["exposure_share"])
    top_two = _rank_services_by_volume(row, 2, services)
    top_two_volumes = [float(row[f"volume_{service}"]) for service in top_two]
    top_two_noun = (
        "observed claim"
        if all(int(round(volume)) == 1 for volume in top_two_volumes)
        else "observed claims"
    )
    gap = float(row["mean_gap"])
    if np.isclose(gap, 0.0, atol=1e-9):
        direction, operator, magnitude = "matches", "==", 0.0
    elif gap > 0:
        direction, operator, magnitude = "under-predicts", ">", gap
    else:
        direction, operator, magnitude = "over-predicts", "<", gap
    bucket = str(row["dominant_age_bucket"])
    bucket_share = float(row["dominant_age_share"])
    female_share = float(row["female_share"])
    business = _business_profile(row, overall, services)

    return [
        {
            "text": (
                f"{label} covers {n_municipalities} "
                f"{_plural(n_municipalities, 'municipality', 'municipalities')}, "
                f"{exposure_share:.1%} of the {total_municipalities} in scope."
            ),
            "check": {
                "metric": "n_municipalities",
                "group": label,
                "operator": "==",
                "expected": n_municipalities,
            },
        },
        {
            "text": (
                f"Its municipalities hold {float(row['total_exposure']):,.0f} {EXPOSURE_UNIT}, "
                f"{exposure_share:.1%} of the July 2025 total."
            ),
            "check": {
                "metric": "exposure_share",
                "group": label,
                "operator": "==",
                "expected": exposure_share,
            },
        },
        {
            "text": (
                f"The two highest-volume services are {top_two[0]} and {top_two[1]}, at "
                f"{top_two_volumes[0]:,.0f} and {top_two_volumes[1]:,.0f} {top_two_noun}."
            ),
            "check": {
                "metric": "volume_top2",
                "group": label,
                "operator": "==",
                "expected": top_two,
            },
        },
        {
            "text": (
                f"Against the benchmark, the segment {direction} demand by {abs(gap):.2f} events "
                f"per 1,000 active beneficiaries (overall {float(overall['mean_gap']):+.2f})."
            ),
            "check": {
                "metric": "mean_gap",
                "group": label,
                "operator": operator,
                "expected": 0.0,
                "magnitude": abs(gap),
            },
        },
        {
            "text": (
                f"Most exposure sits in the {bucket} age bucket, {bucket_share:.1%} of the segment."
            ),
            "check": {
                "metric": "dominant_age",
                "group": label,
                "operator": "==",
                "expected": {"bucket": bucket, "share": bucket_share},
            },
        },
        {
            "text": f"Women account for {female_share:.1%} of its exposure.",
            "check": {
                "metric": "female_share",
                "group": label,
                "operator": "==",
                "expected": female_share,
            },
        },
        {
            "text": (
                f"{label} is a {business['activity']}-activity group, mostly "
                f"{business['dominant_service']} "
                f"({business['dominant_share']:.0%} of its observed volume)."
            ),
            "check": {
                "metric": "business_profile",
                "group": label,
                "operator": "==",
                "expected": business,
            },
        },
    ]


def _derive_metric(metric, group, stats, overall):
    """Re-derive the quantity a clause's check names, from the stats table alone."""
    row = overall if group == "overall" else stats.loc[group]
    if metric == "n_municipalities":
        return int(row["n_municipalities"])
    if metric == "exposure_share":
        return float(row["exposure_share"])
    if metric == "volume_top2":
        return _rank_services_by_volume(row, 2)
    if metric == "mean_gap":
        return float(row["mean_gap"])
    if metric == "dominant_age":
        return {
            "bucket": str(row["dominant_age_bucket"]),
            "share": float(row["dominant_age_share"]),
        }
    if metric == "female_share":
        return float(row["female_share"])
    if metric == "business_profile":
        return _business_profile(row, overall)
    raise KeyError(f"unknown check metric: {metric}")


def _equal(actual, expected):
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            return False
        return all(_equal(actual[key], expected[key]) for key in expected)
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(_equal(a, e) for a, e in zip(actual, expected))
    if isinstance(expected, (int, float, np.integer, np.floating)):
        return bool(np.isclose(float(actual), float(expected)))
    return actual == expected


def _compare(actual, operator, expected):
    if operator == "==":
        return _equal(actual, expected)
    if operator == "<":
        return bool(actual < expected)
    if operator == ">":
        return bool(actual > expected)
    raise KeyError(f"unknown check operator: {operator}")


def verify_descriptions(clauses, stats, overall):
    """Re-derive every clause check from the stats table and raise on any mismatch."""
    for clause in clauses:
        check = clause["check"]
        actual = _derive_metric(check["metric"], check["group"], stats, overall)
        if not _compare(actual, check["operator"], check["expected"]):
            raise ValueError(
                f"description clause check failed: {clause['text']!r} "
                f"expected {check['expected']!r} but the stats table says {actual!r}"
            )
        if "magnitude" in check and not np.isclose(
            abs(float(actual)), float(check["magnitude"]), atol=1e-6
        ):
            raise ValueError(f"description magnitude check failed: {clause['text']!r}")
    return True


def _json_default(value):
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"object of type {type(value).__name__} is not JSON serializable")


LABEL_COLUMNS = (GROUP_COLUMN, STATE_COLUMN, SPLIT_COLUMN, "segment_label")


def _label_frame(labels, municipality_attributes):
    """The per-municipality label table, columns pinned and in the frame's natural row order."""
    frame = labels.to_frame().join(municipality_attributes).reset_index()
    return frame[[*LABEL_COLUMNS]]


def write_label_outputs(label_frame, labels_path, labels_json_path):
    """Write the label table as the downstream CSV plus the committed JSON twin.

    The CSV is the join table other tables read; `*.csv` is git-ignored, so the JSON is the
    committed, inspectable twin for AC3. Both carry the same rows in the same order, keyed by
    `CD_MUNICIPIO_BENEFICIARIO` and `segment_label`.
    """
    labels_path.parent.mkdir(parents=True, exist_ok=True)
    label_frame.to_csv(labels_path, index=False)
    labels_json_path.parent.mkdir(parents=True, exist_ok=True)
    labels_json_path.write_text(
        json.dumps(
            label_frame.to_dict(orient="records"), indent=2, default=_json_default
        )
        + "\n",
        encoding="utf-8",
    )
    return labels_path, labels_json_path


def write_outputs(
    repo_root,
    feature_columns,
    scaler,
    km_scores,
    k_star,
    labels,
    municipality_attributes,
    stats,
    overall,
    clauses_by_segment,
    fit_municipalities,
    sensitivity,
    service_axis,
):
    """Write the segmentation JSON and the per-municipality label CSV + JSON twin, and return their paths."""
    segments = []
    for label in stats.index:
        segments.append(
            {
                "segment_label": label,
                **stats.loc[label].to_dict(),
                "description": clauses_by_segment[label],
            }
        )
    payload = {
        "artifact": "municipality_segmentation",
        "issue": "#178",
        "reference_month": REFERENCE_MONTH,
        "method": "unsupervised KMeans on support-filtered development municipality features",
        "sealed_holdout_policy": SEALED_HOLDOUT_POLICY,
        "feature_columns": list(feature_columns),
        "scaler": {"mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist()},
        "k_selection": {
            "scope": FIT_SCOPE,
            "support_filter": {
                "threshold": int(MIN_FIT_EXPOSURE),
                "unit": EXPOSURE_COLUMN,
                "n_fit_municipalities": int(len(fit_municipalities)),
            },
            "candidates": km_scores.to_dict(orient="records"),
            "chosen_k": int(k_star),
            "tie_break": TIE_BREAK_RULE,
            "n_dev_municipalities": N_DEV_MUNICIPALITIES,
        },
        "k_selection_scope": FIT_SCOPE,
        "k_selection_sensitivity": {
            "note": SENSITIVITY_NOTE,
            "thresholds": sensitivity,
        },
        "final_fit_scope": FIT_SCOPE,
        "fit_support_threshold": int(MIN_FIT_EXPOSURE),
        "fit_support_unit": EXPOSURE_COLUMN,
        "n_fit_municipalities": int(len(fit_municipalities)),
        "n_dev_municipalities": N_DEV_MUNICIPALITIES,
        "n_municipalities": N_MUNICIPALITIES,
        "service_axis": {
            **service_axis,
            "sharing_rationale": SERVICE_SHARING_RATIONALE,
        },
        "overall": overall.to_dict(),
        "segments": segments,
    }

    json_path = repo_root / SEGMENTATION_JSON_PATH
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(
        json.dumps(payload, indent=2, default=_json_default) + "\n", encoding="utf-8"
    )

    label_frame = _label_frame(labels, municipality_attributes)
    labels_path, labels_json_path = write_label_outputs(
        label_frame,
        repo_root / SEGMENT_LABELS_PATH,
        repo_root / SEGMENT_LABELS_JSON_PATH,
    )
    return json_path, labels_path, labels_json_path


def _markdown_table(headers, rows, right_align=None):
    """Render a GitHub-flavoured markdown table; `right_align` flags the numeric columns."""
    if right_align is None:
        right_align = [False] * len(headers)
    lines = [
        "| " + " | ".join(str(header) for header in headers) + " |",
        "|" + "|".join("---:" if flag else "---" for flag in right_align) + "|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _service_rate_table(stats, services):
    """Per-segment exposure-weighted observed rate, predicted rate and gap for every service."""
    rows = []
    for label in stats.index:
        row = stats.loc[label]
        for service in services:
            rows.append(
                [
                    label,
                    service,
                    f"{float(row[f'observed_rate_{service}']):.4f}",
                    f"{float(row[f'predicted_rate_{service}']):.4f}",
                    f"{float(row[f'gap_{service}']):+.4f}",
                ]
            )
    return rows


def write_report(
    repo_root,
    feature_columns,
    km_scores,
    k_star,
    labels,
    fit_municipalities,
    stats,
    overall,
    clauses_by_segment,
    sensitivity,
    split_counts,
    service_axis,
    json_path,
    labels_path,
    labels_json_path,
    figure_path,
    services=SERVICES,
):
    """Write the generated markdown report and return its path.

    Every number is interpolated from the run that also writes the JSON, CSV and figure. The
    per-segment sentences are the clauses whose checks `verify_descriptions` re-derives from the
    same stats row `describe_segment` built them from, so those checks catch format and refactor
    drift in that row -- they do not independently verify `_segment_record`.
    """
    n_fit = int(len(fit_municipalities))
    n_total = int(overall["n_municipalities"])
    n_labels = int(len(labels))
    n_unique = int(labels.index.nunique())
    n_features = int(len(feature_columns))
    chosen_sil = float(km_scores.loc[km_scores["k"] == k_star, "silhouette"].iloc[0])
    n_clause_checks = int(sum(len(clauses) for clauses in clauses_by_segment.values()))
    n_sealed_labelled = int(split_counts.get(SEALED_SPLIT, 0))
    n_dev_labelled = int(split_counts.get(DEVELOPMENT_SPLIT, 0))
    label_values = ", ".join(str(label) for label in stats.index)

    silhouette_rows = [
        [
            int(record["k"]),
            f"{float(record['inertia']):.4f}",
            f"{float(record['silhouette']):.4f}",
        ]
        for record in km_scores.to_dict(orient="records")
    ]
    sensitivity_rows = [
        [
            f"{int(record['threshold']):,}",
            int(record["n_fit_municipalities"]),
            int(record["chosen_k"]),
            f"{float(record['silhouette']):.4f}",
        ]
        for record in sensitivity
    ]
    stats_rows = [
        [
            label,
            int(stats.loc[label, "n_municipalities"]),
            f"{float(stats.loc[label, 'exposure_share']):.2%}",
            f"{float(stats.loc[label, 'total_exposure']):,.0f}",
            f"{float(stats.loc[label, 'median_exposure']):,.0f}",
            f"{float(stats.loc[label, 'mean_gap']):+.4f}",
            str(stats.loc[label, "dominant_age_bucket"]),
            f"{float(stats.loc[label, 'female_share']):.2%}",
        ]
        for label in stats.index
    ]
    invariant_rows = [
        [
            f"Fit set is the development municipalities with de-duplicated total {EXPOSURE_COLUMN} "
            f">= MIN_FIT_EXPOSURE = {MIN_FIT_EXPOSURE}.",
            f"{n_fit} of {N_DEV_MUNICIPALITIES} development municipalities clear the threshold.",
        ],
        [
            "The StandardScaler, the k search and the final KMeans are fitted on the fit set only.",
            f"`k_selection_scope` = `final_fit_scope` = `{FIT_SCOPE}`; `n_fit_municipalities` = "
            f"{n_fit} in the JSON.",
        ],
        [
            f"The fit set is non-empty and at least MIN_FIT_MUNICIPALITIES = "
            f"{MIN_FIT_MUNICIPALITIES}.",
            f"`select_fit_municipalities` asserts n_fit = {n_fit} >= {MIN_FIT_MUNICIPALITIES}.",
        ],
        [
            "No sealed holdout municipality enters the fit set.",
            "The fit set is asserted to be a subset of the development ids and disjoint from the "
            "sealed ids before any fit.",
        ],
        [
            f"All {n_total} municipalities are labelled by assignment with the fit-set scaler and "
            f"centroids.",
            f"{labels_path.name} holds {n_labels} rows and {n_unique} unique municipality codes.",
        ],
        [
            f"k is re-picked on the fit set by max silhouette, ties to the smaller k.",
            f"Chosen k = {k_star} (silhouette {chosen_sil:.4f}); tie-break = {TIE_BREAK_RULE}.",
        ],
        [
            "The JSON records the support threshold, its unit and the fit-set size.",
            f"`fit_support_threshold` = {MIN_FIT_EXPOSURE}, `fit_support_unit` = "
            f"`{EXPOSURE_COLUMN}`, `n_fit_municipalities` = {n_fit}.",
        ],
        [
            "A sensitivity note reports the chosen k and silhouette for the "
            + " / ".join(f"{int(threshold):,}" for threshold in SENSITIVITY_THRESHOLDS)
            + " thresholds.",
            "`k_selection_sensitivity.thresholds` in the JSON: "
            + "; ".join(
                f"{int(record['threshold']):,} -> k={int(record['chosen_k'])} "
                f"({float(record['silhouette']):.4f})"
                for record in sensitivity
            )
            + ".",
        ],
        [
            "The report is generated by the module and its per-segment sentences are "
            "re-derived from the stats table.",
            f"{n_clause_checks} clause checks are re-derived from the same stats row "
            "`describe_segment` built them from and verified on every run; a mismatch raises and "
            "the artifact is not written. They catch format/refactor drift, not a bug inside "
            "`_segment_record` that corrupts the row both sides read.",
        ],
        [
            "The figure is written to a git-trackable PNG path (not a `*.csv`).",
            f'`{figure_path.relative_to(repo_root)}` at dpi 150 with `bbox_inches="tight"`.',
        ],
        [
            "The segmentation is reproducible from a pixi task.",
            "`pixi run segment-municipalities` rewrites the JSON, the CSV, this report and the "
            "figure in one deterministic pass.",
        ],
    ]
    card_rows = [
        [
            "DoD",
            "Every municipality, including the ones kept aside for later testing, has a group "
            "label.",
            f"`{labels_path.name}` has {n_labels} rows and {n_unique} unique municipality codes -- "
            f"all {n_total} in scope, {n_dev_labelled} development + {n_sealed_labelled} sealed -- "
            "and every row carries a non-empty `segment_label`.",
        ],
        [
            "DoD",
            "A report and chart are saved, with a plain description of each group.",
            f"This report (`{SEGMENTATION_REPORT_PATH.name}`) and the chart "
            f"`{figure_path.relative_to(repo_root)}` are written by the module; each segment gets a "
            "plain business line plus "
            f"{n_clause_checks} description clauses re-derived from the same stats row.",
        ],
        [
            "DoD",
            "The chosen number of groups, and how it was chosen, is written down clearly.",
            f"Chosen k = {k_star}, picked by maximum silhouette on the support-filtered fit set "
            f"(section 4, silhouette {chosen_sil:.4f}); tie-break = {TIE_BREAK_RULE}.",
        ],
        [
            "AC",
            "The number of groups is chosen using only the training municipalities.",
            f"Silhouette is scored on the {n_fit} development municipalities that clear the support "
            f"filter (`k_selection_scope` = `{FIT_SCOPE}`); no sealed municipality enters the k "
            "search.",
        ],
        [
            "AC",
            "The plain description of each group actually matches what the numbers show for that "
            "group.",
            f"All {n_clause_checks} clause checks are re-derived from the same stats row that "
            "produced the sentence, so a mismatch raises and the artifacts are not written. This "
            "catches format/refactor drift -- it is a self-consistency check of that row, not an "
            "independent check of `_segment_record`.",
        ],
        [
            "AC",
            "The output is a single, simple label per municipality, ready to be added to other "
            "tables.",
            f"`{labels_path.name}` has exactly one `segment_label` column (values {label_values}) "
            f"keyed by `{GROUP_COLUMN}`; downstream tables join on its "
            f"`{GROUP_COLUMN}`/`segment_label` columns. `{labels_json_path.name}` is the committed, "
            "inspectable evidence for this AC.",
        ],
    ]

    exposure_share = service_axis["per_service_exposure_share"]
    measured_share = float(np.mean(list(exposure_share.values())))
    claim_share = service_axis["per_service_claim_share"]
    dominant_service = max(claim_share, key=claim_share.get)
    dominant_share = claim_share[dominant_service]
    if service_axis["mix_degenerate"]:
        constancy = (
            f"Measured on this run, every service holds {measured_share:.4f} of its "
            f"municipality's exposure in all {n_total} municipalities (min "
            f"{service_axis['exposure_share_min']:.4f}, max "
            f"{service_axis['exposure_share_max']:.4f}, std "
            f"{service_axis['exposure_share_std_across_municipalities']:.2e}), so the five "
            "`obs_rate_*` and the five `pred_rate_*` features share one denominator and differ only "
            "by numerator; between-municipality variation in service mix is zero by construction."
        )
    else:
        constancy = (
            f"Measured on this run, the per-service exposure share is not constant across the "
            f"{n_total} municipalities (min {service_axis['exposure_share_min']:.4f}, max "
            f"{service_axis['exposure_share_max']:.4f}, std "
            f"{service_axis['exposure_share_std_across_municipalities']:.2e}), so this frame does "
            "carry a between-municipality service mix."
        )
    minor_claims = ", ".join(
        f"`{service}` {claim_share[service]:.3%}"
        for service in services
        if service != dominant_service
    )
    service_mix_lines = [
        "### Why the segments do not differ by service mix",
        "",
        "July V2 shares one exposure value across the five `category` rows of each municipality x "
        "age bucket x SEXO cell: `notebooks/2_data_pipeline.ipynb` builds the domain by cross join "
        '(`exposure_base.merge(services, how="cross")`), copying each cell\'s exposure into all '
        "five category rows instead of apportioning it. `documents/extras/evidence_framework_4_4.md` "
        "records that the same value is the `sample_weight` of every fit and metric, and "
        "`notebooks/7_model_comparison.ipynb` gives the reason: the same beneficiaries are the "
        "population at risk for each category.",
        "",
        SERVICE_SHARING_RATIONALE,
        "",
        constancy,
        "",
        f"Claims are concentrated in `{dominant_service}` ({dominant_share:.1%} of all July "
        f"claims; {minor_claims}), so the two highest-volume services are `{dominant_service}` in "
        "every segment (section 5). The card's example categories ('high activity, mostly imaging' "
        "vs 'low activity, spread evenly') are illustrative; the service-mix axis is inert by "
        "construction in this dataset, so the segments separate on the axes the data supports -- "
        "exposure size, age/sex mix and rate level -- which is what S1..S3 capture.",
        "",
        "(`documents/documentation.md` carries `screening_imaging | 26,285 | 96.77%`, the raw "
        "seven-category pre-V2 claims table, a different dataset; do not compare it with the "
        "shares above.)",
        "",
    ]

    feature_block = "\n".join(f"- `{column}`" for column in feature_columns)
    segments = [
        "# Municipality segmentation -- July 2025 (#178)",
        "",
        "> Produced by `src/final_model/segmentation.py` (`pixi run segment-municipalities`). "
        f"Unsupervised KMeans over {n_total} North Region municipalities from the frozen July 2025 "
        "modeling dataset. This file is generated, not hand-written: the per-segment sentences are "
        f"re-derived from the stats table and the run fails if any of the {n_clause_checks} clause "
        f"checks disagrees. Every number here comes from the same run that writes "
        f"`{json_path.name}`, `{labels_path.name}` and `{figure_path.name}`.",
        "",
        "## 1. What this is and its scope",
        "",
        "- Issue #178, Artifact 8: a descriptive segmentation of the July 2025 municipality "
        "universe.",
        f"- Reference month {REFERENCE_MONTH[:4]}-{REFERENCE_MONTH[4:]} only; there is no other "
        "month in this artifact.",
        "- Unsupervised: no target is used to fit anything, so the segments are a description, not "
        "a prediction.",
        "- Explicitly NOT an input to any prediction model. It does not feed Artifact 7 or "
        "Artifact 8's out-of-time test; it is a separate descriptive deliverable.",
        f"- Scope is the {n_total} North Region municipalities present in the frozen July dataset "
        f"({N_DEV_MUNICIPALITIES} development + {N_SEALED_MUNICIPALITIES} sealed).",
        "- The point of the artifact is a handful of simple, understandable categories for the "
        "business side and the dashboard; the card's example categories \"high activity, mostly "
        'imaging" versus "low activity, spread evenly" are illustrative, and the single '
        "`segment_label` is built to be joined onto the main results table.",
        "",
        "## 2. Leakage policy",
        "",
        f"The {N_DEV_MUNICIPALITIES}/{N_SEALED_MUNICIPALITIES} split is structural.",
        "",
        f"- Fit set = the {n_fit} development municipalities whose de-duplicated total "
        f"`{EXPOSURE_COLUMN}` reaches `{MIN_FIT_EXPOSURE}` {EXPOSURE_UNIT}.",
        "- The `StandardScaler`, the k search and the final KMeans centroids are fitted on that "
        "fit set alone.",
        f"- All {n_total} municipalities are then transformed with the fit-set scaler and assigned "
        "with `.predict()`; every municipality gets a label.",
        "- No sealed municipality enters the fit set: the module asserts the fit set is a subset "
        f"of the development ids, is non-empty and at least {MIN_FIT_MUNICIPALITIES} strong, and is "
        "disjoint from the sealed ids.",
        "",
        "## 3. Features and exposure-weighted aggregation",
        "",
        f"`{n_features}` features, in this order:",
        "",
        "```text",
        "\n".join(feature_columns),
        "```",
        "",
        "Each feature aggregates the row-level July dataset by municipality "
        f"(`{GROUP_COLUMN}`). `QT` below is `{EXPOSURE_COLUMN}`; the five service `category` rows "
        "of one age bucket x SEXO cell share a single `QT` value, so municipality-level sums "
        "de-duplicate to one value per cell:",
        "",
        "- `obs_rate_<service>` = `1000 * sum(claim_count) / sum(QT)` over the municipality's rows "
        "for that service.",
        "- `pred_rate_<service>` = `sum(benchmark_rate * QT) / sum(QT)`, the exposure-weighted "
        "benchmark rate the stratified-rate benchmark predicts for the municipality's rows.",
        "- `age_share_<bucket>` = de-duplicated `sum(QT in bucket) / sum(QT)`.",
        "- `sex_share_<level>` = de-duplicated `sum(QT in level) / sum(QT)`.",
        "- `log_exposure` = `log(sum(QT))` over de-duplicated cells, the municipality's true total "
        "exposure on a log scale.",
        "",
        "A segment's service rate pools its members the same way: the sum over member rows of "
        "`rate * QT` divided by the summed `QT`.",
        "",
        *service_mix_lines,
        "## 4. How k was chosen",
        "",
        f"KMeans is scored for k in {min(K_RANGE)}..{max(K_RANGE)} on the support-filtered fit set "
        f"({n_fit} municipalities); silhouette is Euclidean on the standardized features.",
        "",
        _markdown_table(
            ["k", "inertia", "silhouette"], silhouette_rows, [True, True, True]
        ),
        "",
        f'The tie-break is "{TIE_BREAK_RULE}". Chosen k = {k_star} (silhouette '
        f"{chosen_sil:.4f}).",
        "",
        "### Support-filter sensitivity note",
        "",
        f"{SENSITIVITY_NOTE}",
        "",
        _markdown_table(
            ["threshold", "fit municipalities", "chosen k", "silhouette"],
            sensitivity_rows,
            [True, True, True, True],
        ),
        "",
        "## 5. Segments",
        "",
        "Each segment below is described by the clauses that are re-derived from the stats table "
        "and verified on every run.",
        "",
    ]
    for label in stats.index:
        clauses = clauses_by_segment[label]
        business = next(
            clause["text"]
            for clause in clauses
            if clause["check"]["metric"] == "business_profile"
        )
        paragraph = " ".join(
            clause["text"]
            for clause in clauses
            if clause["check"]["metric"] != "business_profile"
        )
        segments.extend(
            [
                f"### {label}",
                "",
                f"**Group description in business terms:** {business}",
                "",
                paragraph,
                "",
            ]
        )
    segments.extend(
        [
            "### Segment stats",
            "",
            _markdown_table(
                [
                    "segment",
                    "municipalities",
                    "exposure share",
                    "total exposure",
                    "median exposure",
                    "mean gap",
                    "dominant age bucket",
                    "female share",
                ],
                stats_rows,
                [False, True, True, True, True, True, False, True],
            ),
            "",
            "Per-service exposure-weighted observed rate, predicted rate and gap "
            "(events per 1,000 active beneficiaries):",
            "",
            _markdown_table(
                ["segment", "service", "observed rate", "predicted rate", "gap"],
                _service_rate_table(stats, services),
                [False, False, True, True, True],
            ),
            "",
            "## 6. Labels and regeneration",
            "",
            f"`{labels_path.name}` has {n_labels} rows with columns "
            f"`{GROUP_COLUMN}`, `{STATE_COLUMN}`, `{SPLIT_COLUMN}`, `segment_label`. The CSV is the "
            "downstream join table and is git-ignored by repository policy (`.gitignore` carries "
            f"`*.csv`); the committed, inspectable twin is `{labels_json_path.name}`, the same rows "
            "in the same order. Regenerate both with:",
            "",
            "```bash",
            "pixi run segment-municipalities",
            "```",
            "",
            "which rewrites the CSV, the labels JSON twin "
            f"(`{labels_json_path.name}`), the segmentation JSON "
            f"(`{json_path.name}`), this report and the figure (`{figure_path.name}`) in one "
            f"deterministic pass (seed {RANDOM_STATE}).",
            "",
            "## 7. Definition of done and acceptance criteria",
            "",
            "The issue #178 card's own checklist, each item with this run's evidence.",
            "",
            _markdown_table(["Type", "Criterion", "Evidence"], card_rows),
            "",
            "### Engineering invariants (supporting evidence)",
            "",
            "Internal guarantees behind the checklist above, not the card's criteria.",
            "",
            _markdown_table(["Invariant", "Evidence"], invariant_rows),
            "",
        ]
    )

    report_path = repo_root / SEGMENTATION_REPORT_PATH
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(segments), encoding="utf-8")
    return report_path


def plot_segmentation(
    km_scores, k_star, scaled_features, labels, threshold, figure_path
):
    """Write the two-panel segmentation figure and return its path.

    Left: silhouette versus k on the fit set with the chosen k marked and the support filter named.
    Right: per-segment mean of every standardized feature, a symmetric diverging heatmap.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    means = scaled_features.groupby(labels, observed=True).mean()
    means = means.reindex(
        sorted(means.index, key=lambda label: int(label[1:]))
    ).transpose()
    matrix = means.to_numpy(dtype=float)
    limit = float(np.nanmax(np.abs(matrix))) or 1.0

    figure_path.parent.mkdir(parents=True, exist_ok=True)
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 6))

    chosen_sil = float(km_scores.loc[km_scores["k"] == k_star, "silhouette"].iloc[0])
    left.plot(
        km_scores["k"],
        km_scores["silhouette"],
        marker="o",
        color="#1f4e79",
        label="silhouette",
    )
    left.scatter(
        [k_star], [chosen_sil], color="#c0392b", zorder=3, label=f"chosen k = {k_star}"
    )
    left.axvline(k_star, color="#c0392b", linestyle="--", alpha=0.5)
    left.annotate(
        f"chosen k = {k_star}\nfit support >= {threshold:,} active beneficiaries",
        xy=(k_star, chosen_sil),
        xytext=(k_star + 0.4, chosen_sil + 0.02 * (abs(chosen_sil) + 1.0)),
        arrowprops={"arrowstyle": "->", "color": "#c0392b"},
    )
    left.set_xlabel("k (number of segments)")
    left.set_ylabel("silhouette (fit set, euclidean)")
    left.set_title("Silhouette by k on the support-filtered fit set")
    left.set_xticks(list(km_scores["k"]))
    left.grid(True, alpha=0.3)
    left.legend(loc="best", fontsize=8)

    image = right.imshow(matrix, aspect="auto", cmap="RdBu_r", vmin=-limit, vmax=limit)
    right.set_xticks(range(means.shape[1]))
    right.set_xticklabels([str(column) for column in means.columns])
    right.set_yticks(range(means.shape[0]))
    right.set_yticklabels([str(index) for index in means.index], fontsize=7)
    right.set_xlabel("segment")
    right.set_title("Mean standardized feature by segment")
    fig.colorbar(image, ax=right, shrink=0.8, label="standardized mean")
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return figure_path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Artifact 8 municipality segmentation (#178)."
    )
    parser.add_argument(
        "--selfcheck", action="store_true", help="run synthetic self-checks only"
    )
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    args = parser.parse_args(argv)

    if args.selfcheck:
        _selfcheck()
        return 0

    repo = args.repo.resolve()
    evaluation_module = load_evaluation_module(repo)
    frame, dev, sealed = load_dataset(repo)

    benchmark_table = evaluation_module.fit_stratified_rate_benchmark(
        dev, split_col=SPLIT_COLUMN
    )
    features = build_municipality_features(
        frame,
        benchmark_table,
        evaluation_module,
        expected_municipalities=N_MUNICIPALITIES,
    )

    dev_ids = pd.Index(sorted(dev[GROUP_COLUMN].unique()))
    sealed_ids = pd.Index(sorted(sealed[GROUP_COLUMN].unique()))
    exposure = municipality_exposure(frame).reindex(features.index)

    fit_ids = select_fit_municipalities(
        exposure, dev_ids, sealed_ids, MIN_FIT_EXPOSURE, MIN_FIT_MUNICIPALITIES
    )
    features_fit = features.loc[fit_ids]

    scaler = fit_scaler(features_fit)
    features_fit_scaled = transform_features(scaler, features_fit)
    features_all_scaled = transform_features(scaler, features)

    k_star, km_scores = select_k(
        features_fit_scaled,
        K_RANGE,
        RANDOM_STATE,
        fit_municipalities=fit_ids,
        sealed_municipalities=sealed_ids,
    )
    final_model = KMeans(
        n_clusters=k_star, n_init=KMEANS_N_INIT, random_state=RANDOM_STATE
    ).fit(features_fit_scaled.to_numpy(dtype=float))
    labels = assign_and_label(final_model, features_all_scaled, exposure)

    sensitivity = support_filter_sensitivity(features, exposure, dev_ids, sealed_ids)
    service_axis = service_axis_diagnostics(frame, services=SERVICES)

    service_exposure = municipality_service_exposure(frame).reindex(features.index)
    stats, overall = segment_profile(labels, features, exposure, service_exposure)
    clauses_by_segment = {
        label: describe_segment(stats.loc[label], overall) for label in stats.index
    }
    verify_descriptions(
        [clause for clauses in clauses_by_segment.values() for clause in clauses],
        stats,
        overall,
    )

    attributes = frame.groupby(GROUP_COLUMN, observed=True)[
        [STATE_COLUMN, SPLIT_COLUMN]
    ].first()
    split_counts = attributes[SPLIT_COLUMN].value_counts().to_dict()
    json_path, labels_path, labels_json_path = write_outputs(
        repo,
        list(features.columns),
        scaler,
        km_scores,
        k_star,
        labels,
        attributes,
        stats,
        overall,
        clauses_by_segment,
        fit_ids,
        sensitivity,
        service_axis,
    )
    report_path = write_report(
        repo,
        list(features.columns),
        km_scores,
        k_star,
        labels,
        fit_ids,
        stats,
        overall,
        clauses_by_segment,
        sensitivity,
        split_counts,
        service_axis,
        json_path,
        labels_path,
        labels_json_path,
        repo / SEGMENTATION_FIGURE_PATH,
    )
    figure_path = plot_segmentation(
        km_scores,
        k_star,
        features_all_scaled,
        labels,
        MIN_FIT_EXPOSURE,
        repo / SEGMENTATION_FIGURE_PATH,
    )

    print(
        f"Fit set (de-duplicated {EXPOSURE_COLUMN} >= {MIN_FIT_EXPOSURE}): {len(fit_ids)} "
        "development municipalities"
    )
    print("KMeans silhouette by k (support-filtered development fit set):")
    print(km_scores.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"\nChosen k = {k_star} ({TIE_BREAK_RULE}).")
    print("Support-filter sensitivity (chosen k, silhouette):")
    for record in sensitivity:
        print(
            f"  threshold {record['threshold']:>6,}: n_fit={record['n_fit_municipalities']:>3} "
            f"k={record['chosen_k']} silhouette={record['silhouette']:.4f}"
        )
    print(f"Segments: {list(stats.index)}")
    print()
    for label in stats.index:
        print(f"[{label}]")
        for clause in clauses_by_segment[label]:
            print(f"  - {clause['text']}")
        print()
    print(f"  segmentation -> {json_path.relative_to(repo)}")
    print(f"  labels       -> {labels_path.relative_to(repo)}")
    print(f"  labels json  -> {labels_json_path.relative_to(repo)}")
    print(f"  report       -> {report_path.relative_to(repo)}")
    print(f"  figure       -> {figure_path.relative_to(repo)}")
    return 0


def _selfcheck() -> None:
    """Synthetic-only checks: `python src/final_model/segmentation.py --selfcheck`."""
    rng = np.random.default_rng(RANDOM_STATE)
    n_municipalities = 40
    n_dev = 30
    municipality_ids = [f"{index:06d}" for index in range(n_municipalities)]
    states = rng.choice(["AC", "AM", "PA"], n_municipalities)

    rows = []
    for position, municipality in enumerate(municipality_ids):
        split = DEVELOPMENT_SPLIT if position < n_dev else SEALED_SPLIT
        for bucket in AGE_BUCKETS:
            for level in SEXO_LEVELS:
                # One exposure per (municipality, age bucket, SEXO) cell, shared across the five
                # service rows: the July V2 shape, which `_cell_exposure` de-duplicates.
                exposure = int(rng.integers(10, 5000))
                for state_position, service in enumerate(SERVICES):
                    baseline = 2.0 + state_position * 0.5 + len(bucket) * 0.1
                    rows.append(
                        {
                            GROUP_COLUMN: municipality,
                            STATE_COLUMN: states[position],
                            CATEGORY_COLUMN: service,
                            AGE_COLUMN: bucket,
                            SEX_COLUMN: level,
                            EXPOSURE_COLUMN: exposure,
                            CLAIM_COUNT_COLUMN: int(
                                rng.poisson(exposure * baseline / 1000)
                            ),
                            SPLIT_COLUMN: split,
                        }
                    )
    frame = pd.DataFrame(rows)
    frame[TARGET_COLUMN] = frame[CLAIM_COUNT_COLUMN] / frame[EXPOSURE_COLUMN] * 1000.0
    dev = frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SPLIT].copy()
    sealed = frame.loc[frame[SPLIT_COLUMN] == SEALED_SPLIT].copy()
    dev_ids = pd.Index(sorted(dev[GROUP_COLUMN].unique()))
    sealed_ids = pd.Index(sorted(sealed[GROUP_COLUMN].unique()))

    evaluation_module = load_evaluation_module(REPO_ROOT)

    # The benchmark refuses sealed rows, and the development fit is usable.
    benchmark_table = evaluation_module.fit_stratified_rate_benchmark(
        dev, split_col=SPLIT_COLUMN
    )
    try:
        evaluation_module.fit_stratified_rate_benchmark(frame, split_col=SPLIT_COLUMN)
    except ValueError:
        pass
    else:
        raise AssertionError("the benchmark accepted a frame containing sealed rows")

    features = build_municipality_features(
        frame,
        benchmark_table,
        evaluation_module,
        expected_municipalities=n_municipalities,
    )
    assert features.shape == (n_municipalities, 19), features.shape
    assert not features.isna().any().any()
    assert list(features.columns) == _feature_columns()
    # Regression: municipality exposure is the sum of one value per (municipality, age, SEXO) cell,
    # NOT the 5x raw-row sum that a plain `groupby(municipality).sum()` yields on the July V2
    # shared-exposure shape.
    cells = frame.groupby([GROUP_COLUMN, AGE_COLUMN, SEX_COLUMN], observed=True)[
        EXPOSURE_COLUMN
    ].first()
    dedup_exposure = cells.groupby(GROUP_COLUMN, observed=True).sum().sort_index()
    raw_exposure = (
        frame.groupby(GROUP_COLUMN, observed=True)[EXPOSURE_COLUMN].sum().sort_index()
    )
    assert np.allclose(municipality_exposure(frame).sort_index(), dedup_exposure)
    assert np.allclose(raw_exposure, len(SERVICES) * dedup_exposure)
    assert not np.allclose(raw_exposure, dedup_exposure)
    assert np.allclose(np.exp(features["log_exposure"]), dedup_exposure)
    assert np.allclose(
        features["sex_share_Feminino"] + features["sex_share_Masculino"], 1.0
    )
    assert np.allclose(
        features[[f"age_share_{bucket}" for bucket in AGE_BUCKETS]].sum(axis=1), 1.0
    )

    exposure = municipality_exposure(frame).reindex(features.index)
    fit_ids = select_fit_municipalities(
        exposure, dev_ids, sealed_ids, MIN_FIT_EXPOSURE, MIN_FIT_MUNICIPALITIES
    )
    assert fit_ids.isin(dev_ids).all() and not fit_ids.isin(sealed_ids).any()
    assert len(fit_ids) >= MIN_FIT_MUNICIPALITIES

    # The fit support selection refuses a sealed id, a degenerate size and an empty set.
    for bad in (
        {"sealed_municipalities": dev_ids[:1]},
        {"min_size": n_municipalities + 1},
        {"threshold": int(exposure.max()) + 1},
    ):
        kwargs = {
            "dev_municipalities": dev_ids,
            "sealed_municipalities": sealed_ids,
            "threshold": MIN_FIT_EXPOSURE,
            "min_size": MIN_FIT_MUNICIPALITIES,
        }
        kwargs.update(bad)
        try:
            select_fit_municipalities(exposure, **kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError(f"select_fit_municipalities accepted {bad}")

    scaler = fit_scaler(features.loc[fit_ids])
    features_fit_scaled = transform_features(scaler, features.loc[fit_ids])
    features_all_scaled = transform_features(scaler, features)
    assert np.allclose(features_fit_scaled.mean(axis=0), 0.0, atol=1e-9)

    k_star, km_scores = select_k(
        features_fit_scaled,
        K_RANGE,
        RANDOM_STATE,
        fit_municipalities=fit_ids,
        sealed_municipalities=sealed_ids,
    )
    assert k_star in K_RANGE
    assert list(km_scores.columns) == ["k", "inertia", "silhouette"]

    # The sensitivity note scores an alternative threshold and returns record-only output.
    sensitivity = support_filter_sensitivity(
        features, exposure, dev_ids, sealed_ids, thresholds=(MIN_FIT_EXPOSURE,)
    )
    assert len(sensitivity) == 1
    assert sensitivity[0]["threshold"] == MIN_FIT_EXPOSURE
    assert set(sensitivity[0]) == {
        "threshold",
        "n_fit_municipalities",
        "chosen_k",
        "silhouette",
    }

    # Tie-break: equal silhouette must resolve to the smaller k.
    tied = pd.DataFrame(
        {"k": [3, 4, 5], "inertia": [10.0, 9.0, 8.0], "silhouette": [0.5, 0.6, 0.6]}
    )
    assert _argmax_smaller_k(tied) == 4

    # select_k refuses a fit matrix that carries a sealed municipality.
    try:
        select_k(features_all_scaled, K_RANGE, RANDOM_STATE, fit_municipalities=dev_ids)
    except ValueError:
        pass
    else:
        raise AssertionError(
            "select_k accepted a matrix that is not exactly the support-filtered fit set"
        )

    final_model = KMeans(
        n_clusters=k_star, n_init=KMEANS_N_INIT, random_state=RANDOM_STATE
    ).fit(features_fit_scaled.to_numpy(dtype=float))
    labels = assign_and_label(final_model, features_all_scaled, exposure)
    assert set(labels.unique()) == {f"S{rank + 1}" for rank in range(k_star)}
    totals = exposure.groupby(labels, observed=True).sum()
    assert totals.idxmax() == "S1" and totals.is_monotonic_decreasing

    service_exposure = municipality_service_exposure(frame).reindex(features.index)
    stats, overall = segment_profile(labels, features, exposure, service_exposure)
    assert len(stats) == k_star and overall["n_municipalities"] == n_municipalities
    assert np.isclose(overall["exposure_share"], 1.0)
    assert np.isclose(stats["exposure_share"].sum(), 1.0)

    clauses_by_segment = {
        label: describe_segment(stats.loc[label], overall) for label in stats.index
    }
    all_clauses = [
        clause for clauses in clauses_by_segment.values() for clause in clauses
    ]
    verify_descriptions(all_clauses, stats, overall)

    # A deliberately wrong clause must be refused.
    broken = json.loads(json.dumps(all_clauses[0], default=_json_default))
    broken["check"]["expected"] = int(broken["check"]["expected"]) + 1
    try:
        verify_descriptions([broken], stats, overall)
    except ValueError:
        pass
    else:
        raise AssertionError(
            "verify_descriptions accepted a clause that contradicts the stats"
        )

    # The base frame is the July V2 cross-join shape: one exposure per cell shared across the five
    # service rows, so the service-axis guard reports the degenerate (no-mix) branch.
    shared_axis = service_axis_diagnostics(frame, services=SERVICES)
    assert shared_axis["mix_degenerate"] is True
    assert (
        shared_axis["max_exposure_share_deviation"]
        <= shared_axis["constant_share_tolerance"]
    )
    assert np.isclose(shared_axis["expected_constant_share"], 1.0 / len(SERVICES))

    # Perturbing one service's exposure breaks the shared denominator: the guard must report a real
    # mix, and `_cell_exposure`'s constancy check must reject the non-uniform frame rather than let
    # it silently shift the scale.
    mixed = frame.copy()
    perturbed = mixed[CATEGORY_COLUMN] == SERVICES[2]
    mixed.loc[perturbed, EXPOSURE_COLUMN] = mixed.loc[perturbed, EXPOSURE_COLUMN] * 3
    mixed_axis = service_axis_diagnostics(mixed, services=SERVICES)
    assert mixed_axis["mix_degenerate"] is False
    assert (
        mixed_axis["max_exposure_share_deviation"]
        > mixed_axis["constant_share_tolerance"]
    )
    assert np.isclose(sum(mixed_axis["per_service_claim_share"].values()), 1.0)
    try:
        municipality_exposure(mixed)
    except ValueError:
        pass
    else:
        raise AssertionError(
            "municipality_exposure accepted a frame with non-uniform cell exposure"
        )

    # The labels are written twice from one frame: a git-ignored CSV (the downstream join table) and
    # the committed JSON twin. Assert the two serializations carry the same municipality-to-label map.
    label_attributes = frame.groupby(GROUP_COLUMN, observed=True)[
        [STATE_COLUMN, SPLIT_COLUMN]
    ].first()
    label_frame = _label_frame(labels, label_attributes)
    assert len(label_frame) == n_municipalities
    with tempfile.TemporaryDirectory() as tmp_dir:
        csv_path = Path(tmp_dir) / "labels.csv"
        labels_json_path = Path(tmp_dir) / "labels.json"
        write_label_outputs(label_frame, csv_path, labels_json_path)
        csv_records = pd.read_csv(csv_path, dtype=str).to_dict(orient="records")
        json_records = json.loads(labels_json_path.read_text(encoding="utf-8"))
    assert json_records == csv_records, "labels JSON twin disagrees with the CSV"

    print("segmentation self-check OK")


if __name__ == "__main__":
    raise SystemExit(main())
