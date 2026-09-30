"""Per-prediction dispersion ranges for the stratified rate table (#177, Artifact 8).

Resamples whole municipalities (never individual rows) from the fit-month development data, refits the
stratified rate table on each draw, and reports the 5th and 95th percentile of every stratum rate
as a *model dispersion range*.

This is a dispersion range, NOT a confidence interval. The resampling unit is the municipality,
not the row, so the usual confidence-interval interpretation does not apply; the label must say
"range" (or "dispersion range") everywhere the values are shown.

Frozen constants, written down so the 200 draws can be reproduced exactly:

- ``SEED = 42``: the resampling seed.
- ``N_DRAWS = 200``: the number of resampled versions of the rate table.
- ``LOWER_PERCENTILE / UPPER_PERCENTILE = 5 / 95``: the range bounds.

The 200 draws are returned as a reusable long table (``draw_id``, stratum keys, ``benchmark_rate``)
so later plan-level work can reuse the exact same resampled data instead of drawing its own.

The canonical draws are fit on all development municipalities. Coverage is measured separately on
out-of-fold development rows: for each municipality GroupKFold fold the ranges are rebuilt from
that fold's training municipalities only, so neither the point prediction nor its range has seen
the held-out rows being checked.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

# The shared metric module lives in src/evaluation/. This project imports it flat (as notebook 7
# and the scripts do) rather than as a package path.
_EVAL_DIR = Path(__file__).resolve().parents[1] / "evaluation"
if str(_EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(_EVAL_DIR))

from evaluation_benchmark import (  # noqa: E402
    BENCHMARK_STRATUM_KEYS,
    EXPOSURE_COLUMN,
    GROUP_COLUMN,
    N_SPLITS,
    SPLIT_COLUMN,
    fit_stratified_rate_benchmark,
    predict_stratified_rate_benchmark,
)

RATE_COLUMN = "rate_per_1000"

# Frozen before the run so the draws are reproducible and the seed is written down.
SEED = 42
N_DRAWS = 200
LOWER_PERCENTILE = 5.0
UPPER_PERCENTILE = 95.0

# Output column names. The "dispersion" wording is deliberate: these are not confidence bounds.
LOW_COLUMN = "dispersion_low_rate_per_1000"
HIGH_COLUMN = "dispersion_high_rate_per_1000"
STATUS_COLUMN = "dispersion_status"
COVERED_COLUMN = "dispersion_covered"
POINT_COLUMN = "oof_predicted_rate_per_1000"

DISPERSION_LABEL = "model_dispersion_range"
STRATUM_LEVEL = "stratum"
OVERALL_FALLBACK = "overall_fallback"

EXPOSURE_BAND_COLUMN = "exposure_band"


@dataclass(frozen=True)
class DispersionRanges:
    """One bootstrap of the rate table: the draws, the per-stratum range and the fallback range.

    ``fallback_low`` / ``fallback_high`` are the range of the per-draw overall mean rate, used for
    a stratum that no draw produced, mirroring the benchmark's overall-mean point fallback.
    """

    draws: pd.DataFrame
    ranges: pd.DataFrame
    fallback_low: float
    fallback_high: float
    seed: int
    n_draws: int
    lower_percentile: float
    upper_percentile: float


def _municipality_positions(df, group_col=GROUP_COLUMN):
    """Map each municipality to the positional indices of its rows.

    ``groupby.indices`` returns positions into the frame (not labels), which is exactly what the
    bootstrap needs to duplicate a whole drawn municipality.
    """
    return {key: np.asarray(pos) for key, pos in df.groupby(group_col, observed=True).indices.items()}


def resample_municipalities(municipality_ids, rng):
    """Draw ``len(municipality_ids)`` municipalities with replacement.

    This is the municipality-level resampling the acceptance criteria require: a municipality is
    the unit, so every row of a chosen municipality travels with it, and one municipality can be
    chosen zero, one or several times.
    """
    municipality_ids = np.asarray(municipality_ids)
    return rng.choice(municipality_ids, size=len(municipality_ids), replace=True)


def draw_rate_tables(
    dev_df,
    n_draws=N_DRAWS,
    seed=SEED,
    stratum_keys=None,
    group_col=GROUP_COLUMN,
    rate_col=RATE_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
    split_col=SPLIT_COLUMN,
):
    """Refit the stratified rate table on ``n_draws`` municipality resamples.

    Returns a long DataFrame with one row per (draw, stratum) the draw produced: the stratum keys,
    the ``rate_per_1000`` column holding the refit benchmark rate, and ``draw_id``.
    """
    if stratum_keys is None:
        stratum_keys = BENCHMARK_STRATUM_KEYS
    if split_col is not None and split_col in dev_df.columns:
        leaked = int((dev_df[split_col] == "sealed_holdout").sum())
        if leaked:
            raise ValueError(
                f"draw_rate_tables received {leaked} sealed_holdout row(s); the dispersion draws "
                "are development-only."
            )

    dev_df = dev_df.reset_index(drop=True)
    positions = _municipality_positions(dev_df, group_col)
    municipality_ids = np.array(list(positions.keys()))
    if len(municipality_ids) < 2:
        raise ValueError("draw_rate_tables needs at least 2 municipalities to resample.")

    rng = np.random.default_rng(seed)
    frames = []
    for draw_id in range(n_draws):
        chosen = resample_municipalities(municipality_ids, rng)
        row_positions = np.concatenate([positions[key] for key in chosen])
        draw_df = dev_df.iloc[row_positions]
        table = fit_stratified_rate_benchmark(
            draw_df,
            stratum_keys=stratum_keys,
            rate_col=rate_col,
            exposure_col=exposure_col,
            split_col=split_col,
        )
        draw_frame = table.rename(rate_col).reset_index()
        draw_frame["draw_id"] = draw_id
        frames.append(draw_frame)

    return pd.concat(frames, ignore_index=True)


def dispersion_ranges_from_draws(
    draws,
    stratum_keys=None,
    rate_col=RATE_COLUMN,
    lower_percentile=LOWER_PERCENTILE,
    upper_percentile=UPPER_PERCENTILE,
):
    """Per-stratum 5th/95th percentile of the refit rates across the draws.

    Returns a DataFrame indexed by the stratum keys with ``dispersion_low_rate_per_1000``,
    ``dispersion_high_rate_per_1000`` and ``n_draws_present`` (how many draws produced that
    stratum, so a range built from very few draws is visible instead of silently trusted).
    """
    if stratum_keys is None:
        stratum_keys = BENCHMARK_STRATUM_KEYS
    grouped = draws.groupby(stratum_keys, observed=True)[rate_col]
    quantiles = grouped.quantile([lower_percentile / 100.0, upper_percentile / 100.0]).unstack()
    quantiles.columns = [LOW_COLUMN, HIGH_COLUMN]
    quantiles["n_draws_present"] = grouped.size()
    return quantiles


def overall_fallback_range(
    draws,
    rate_col=RATE_COLUMN,
    lower_percentile=LOWER_PERCENTILE,
    upper_percentile=UPPER_PERCENTILE,
):
    """Range of the per-draw unweighted mean stratum rate, the fallback for unseen strata.

    ``predict_stratified_rate_benchmark`` falls back to a table's overall mean rate for a stratum
    it never saw. This is the percentile range of that same quantity across the draws.
    """
    per_draw_mean = draws.groupby("draw_id", observed=True)[rate_col].mean()
    return (
        float(np.percentile(per_draw_mean, lower_percentile)),
        float(np.percentile(per_draw_mean, upper_percentile)),
    )


def per_stratum_dispersion_range(
    dev_df,
    n_draws=N_DRAWS,
    seed=SEED,
    stratum_keys=None,
    group_col=GROUP_COLUMN,
    rate_col=RATE_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
    split_col=SPLIT_COLUMN,
):
    """Draw, refit and summarise: returns a :class:`DispersionRanges` for ``dev_df``."""
    draws = draw_rate_tables(
        dev_df,
        n_draws=n_draws,
        seed=seed,
        stratum_keys=stratum_keys,
        group_col=group_col,
        rate_col=rate_col,
        exposure_col=exposure_col,
        split_col=split_col,
    )
    ranges = dispersion_ranges_from_draws(
        draws, stratum_keys=stratum_keys, rate_col=rate_col,
    )
    fallback_low, fallback_high = overall_fallback_range(draws, rate_col=rate_col)
    return DispersionRanges(
        draws=draws,
        ranges=ranges,
        fallback_low=fallback_low,
        fallback_high=fallback_high,
        seed=seed,
        n_draws=n_draws,
        lower_percentile=LOWER_PERCENTILE,
        upper_percentile=UPPER_PERCENTILE,
    )


def attach_dispersion_range(df, dispersion, stratum_keys=None):
    """Add the dispersion range columns to every row of ``df``.

    A row whose stratum no draw produced gets the overall fallback range and
    ``dispersion_status == "overall_fallback"``; otherwise ``dispersion_status == "stratum"``.
    """
    if stratum_keys is None:
        stratum_keys = BENCHMARK_STRATUM_KEYS
    ranges = dispersion.ranges
    keys = (
        pd.MultiIndex.from_frame(df[stratum_keys])
        if len(stratum_keys) > 1
        else df[stratum_keys[0]]
    )
    low = ranges[LOW_COLUMN].reindex(keys).to_numpy(dtype=float)
    high = ranges[HIGH_COLUMN].reindex(keys).to_numpy(dtype=float)
    status = np.where(np.isnan(low), OVERALL_FALLBACK, STRATUM_LEVEL)
    low = np.where(np.isnan(low), dispersion.fallback_low, low)
    high = np.where(np.isnan(high), dispersion.fallback_high, high)

    out = df.copy()
    out[LOW_COLUMN] = low
    out[HIGH_COLUMN] = high
    out[STATUS_COLUMN] = status
    return out


def oof_dispersion_coverage(
    dev_df,
    n_draws=N_DRAWS,
    seed=SEED,
    n_splits=N_SPLITS,
    stratum_keys=None,
    group_col=GROUP_COLUMN,
    rate_col=RATE_COLUMN,
    exposure_col=EXPOSURE_COLUMN,
    split_col=SPLIT_COLUMN,
):
    """Range and coverage on out-of-fold development rows.

    For each municipality GroupKFold fold the rate table, the point prediction and the dispersion
    draws are built from that fold's training municipalities only, and applied to the held-out
    fold. Neither the point prediction nor its range has seen the checked rows, so
    ``dispersion_covered`` is honest out-of-sample coverage (the acceptance criterion "comparison
    only uses predictions that were not part of training").
    """
    if stratum_keys is None:
        stratum_keys = BENCHMARK_STRATUM_KEYS
    dev_df = dev_df.reset_index(drop=True)
    if split_col is not None and split_col in dev_df.columns:
        leaked = int((dev_df[split_col] == "sealed_holdout").sum())
        if leaked:
            raise ValueError(
                f"oof_dispersion_coverage received {leaked} sealed_holdout row(s); coverage is "
                "measured on development rows only."
            )

    y = dev_df[rate_col]
    groups = dev_df[group_col]
    frames = []
    for fold_idx, (train_idx, val_idx) in enumerate(
        GroupKFold(n_splits=n_splits).split(dev_df, y, groups)
    ):
        train = dev_df.iloc[train_idx]
        table = fit_stratified_rate_benchmark(
            train, stratum_keys=stratum_keys, rate_col=rate_col,
            exposure_col=exposure_col, split_col=split_col,
        )
        dispersion = per_stratum_dispersion_range(
            train, n_draws=n_draws, seed=seed, stratum_keys=stratum_keys,
            group_col=group_col, rate_col=rate_col, exposure_col=exposure_col,
            split_col=split_col,
        )
        val = dev_df.iloc[val_idx].copy()
        val[POINT_COLUMN] = predict_stratified_rate_benchmark(
            table, val, stratum_keys=stratum_keys,
        )
        val["fold"] = fold_idx
        frames.append(attach_dispersion_range(val, dispersion, stratum_keys=stratum_keys))

    oof = pd.concat(frames, ignore_index=True)
    oof[COVERED_COLUMN] = (oof[rate_col] >= oof[LOW_COLUMN]) & (oof[rate_col] <= oof[HIGH_COLUMN])
    return oof


def with_exposure_bands(
    oof,
    n_bands=5,
    exposure_col=EXPOSURE_COLUMN,
    band_col=EXPOSURE_BAND_COLUMN,
):
    """Attach an ordered exposure-size band (quantiles of the exposure) to each row."""
    out = oof.copy()
    out[band_col] = pd.qcut(oof[exposure_col], q=n_bands, duplicates="drop")
    return out


def _interval_label(interval):
    """Readable label for a qcut interval, e.g. "(3.0, 10.0]" becomes "3 - 10"."""
    if not isinstance(interval, pd.Interval):
        return str(interval)
    left = int(np.ceil(interval.left))
    right = int(np.floor(interval.right))
    return f"{left} - {right}"


def coverage_table(
    oof,
    group_col,
    exposure_col=EXPOSURE_COLUMN,
    covered_col=COVERED_COLUMN,
    low_col=LOW_COLUMN,
    high_col=HIGH_COLUMN,
    label=None,
):
    """Coverage of the dispersion range within groups: rows, exposure and interval width."""
    rows = []
    for name, group in oof.groupby(group_col, observed=True):
        weight = group[exposure_col].to_numpy(dtype=float)
        covered = group[covered_col].to_numpy(dtype=float)
        width = (group[high_col] - group[low_col]).to_numpy(dtype=float)
        rows.append({
            label or group_col: (
                _interval_label(name) if isinstance(name, pd.Interval) else str(name)
            ),
            "n_rows": int(len(group)),
            "total_exposure": float(weight.sum()),
            "n_covered": int(covered.sum()),
            "row_coverage": float(covered.mean()),
            "exposure_weighted_coverage": float(np.average(covered, weights=weight)),
            "mean_range_width_per_1000": float(width.mean()),
            "median_range_width_per_1000": float(np.median(width)),
            "share_zero_width": float((width == 0).mean()),
        })
    return pd.DataFrame(rows)


def overall_coverage(
    oof,
    exposure_col=EXPOSURE_COLUMN,
    covered_col=COVERED_COLUMN,
    low_col=LOW_COLUMN,
    high_col=HIGH_COLUMN,
):
    """Coverage over every row of ``oof`` at once (not grouped by a key)."""
    weight = oof[exposure_col].to_numpy(dtype=float)
    covered = oof[covered_col].to_numpy(dtype=float)
    width = (oof[high_col] - oof[low_col]).to_numpy(dtype=float)
    return {
        "scope": "all development rows",
        "n_rows": int(len(oof)),
        "total_exposure": float(weight.sum()),
        "n_covered": int(covered.sum()),
        "row_coverage": float(covered.mean()),
        "exposure_weighted_coverage": float(np.average(covered, weights=weight)),
        "mean_range_width_per_1000": float(width.mean()),
        "median_range_width_per_1000": float(np.median(width)),
        "share_zero_width": float((width == 0).mean()),
    }


def _selfcheck() -> None:
    """Synthetic-data checks only: ``python src/final_model/uncertainty.py``."""
    rng = np.random.default_rng(0)
    n_municipalities = 60
    rows = []
    for municipality in range(n_municipalities):
        for _ in range(12):
            exposure = int(rng.integers(5, 4000))
            rows.append({
                GROUP_COLUMN: str(municipality),
                "SG_UF_BENEFICIARIO": rng.choice(["AC", "AM", "PA"]),
                "category": rng.choice(["breast_imaging", "radiotherapy", "biopsy_diagnostic"]),
                "age_bucket": rng.choice(["<40", "40-49", "50-59", "60-69"]),
                "SEXO": rng.choice(["Feminino", "Masculino"]),
                EXPOSURE_COLUMN: exposure,
                SPLIT_COLUMN: "development",
            })
    df = pd.DataFrame(rows)
    df[RATE_COLUMN] = rng.gamma(2.0, 3.0, len(df))

    dispersion = per_stratum_dispersion_range(df, n_draws=25, seed=7)
    assert dispersion.draws["draw_id"].nunique() == 25
    assert (dispersion.ranges[LOW_COLUMN] <= dispersion.ranges[HIGH_COLUMN]).all()
    assert dispersion.ranges["n_draws_present"].between(1, 25).all()
    assert dispersion.fallback_low <= dispersion.fallback_high

    attached = attach_dispersion_range(df, dispersion)
    assert attached[LOW_COLUMN].le(attached[HIGH_COLUMN]).all()
    assert attached[LOW_COLUMN].notna().all() and attached[HIGH_COLUMN].notna().all()
    assert set(attached[STATUS_COLUMN].unique()) <= {STRATUM_LEVEL, OVERALL_FALLBACK}

    oof = oof_dispersion_coverage(df, n_draws=25, seed=7)
    assert len(oof) == len(df)
    assert oof[COVERED_COLUMN].dtype == bool
    assert oof[LOW_COLUMN].le(oof[HIGH_COLUMN]).all()
    assert oof[POINT_COLUMN].notna().all()

    banded = with_exposure_bands(oof, n_bands=4)
    table = coverage_table(banded, EXPOSURE_BAND_COLUMN, label="exposure_band")
    assert table["row_coverage"].between(0, 1).all()
    assert table["n_rows"].sum() == len(df)

    overall = overall_coverage(oof)
    assert overall["n_rows"] == len(df)
    assert 0.0 <= overall["row_coverage"] <= 1.0
    assert 0.0 <= overall["share_zero_width"] <= 1.0

    # The resample must be by municipality: a draw with a duplicate municipality adds all of its
    # rows. Two draws with the same seed must be identical (the seed is the reproducibility knob).
    again = draw_rate_tables(df, n_draws=3, seed=7)
    fresh = draw_rate_tables(df, n_draws=3, seed=7)
    pd.testing.assert_frame_equal(again, fresh)
    print("uncertainty self-check OK")


if __name__ == "__main__":
    _selfcheck()
