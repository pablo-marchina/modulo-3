"""Rolling-origin evaluation over the partitions (plan §4, §6.3, §6.4, §9).

One window: fit every candidate on the training months, forecast the target, score against the
actual with the origin exposure as weight. A stage concatenates its windows and aggregates per model.

Per model and window the row also carries the **failure/ineligibility counts** and the **sensitivity
scenario**: the WMAE restricted to the series the model fitted successfully, with the benchmark
scored on those **same** series (plan §6.3). The partition is scored both on the full universe and
on the **common subset** of series present in every window (plan §6.4).

Validation and final stages are refused until the protocol is frozen.
"""

from __future__ import annotations

import pandas as pd

from .metrics import pooled_wmae, summarize_window
from .models import (
    BENCHMARK,
    MAIN_ROUND,
    STATUS_FALLBACK,
    STATUS_INELIGIBLE,
    STATUS_OK,
    forecast_all,
)
from .panel import build_series_panel, load_panel, series_matrix
from .protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN, Protocol
from .splits import build_windows

PARTITION_BY_STAGE = {
    "e1": "development",
    "e2": "validation",
    "e3": "validation",
    "e4": "validation",
    "e5": "validation",
    "final": "final",
}


def evaluate_window(window, rates, exposure, protocol: Protocol, models=MAIN_ROUND, series_subset=None) -> pd.DataFrame:
    train_months = [m for m in window.train_months if m in rates.columns]
    train_rates = rates[train_months]
    train_exposure = exposure.reindex_like(rates)[train_months]
    target = window.target_months[0]
    if target not in rates.columns:
        raise KeyError(f"target month {target} is absent from the series matrix")
    actual = rates[target]
    weight = exposure[window.origin_month].astype(float)
    if series_subset is not None:
        keep = rates.index.intersection(series_subset)
        train_rates = train_rates.loc[keep]
        train_exposure = train_exposure.loc[keep]
        actual = actual.loc[keep]
        weight = weight.loc[keep]
    forecasts = forecast_all(train_rates, train_exposure, protocol, models)
    base = forecasts[BENCHMARK].values
    tie_epsilon = protocol.tie_epsilon if protocol.tie_epsilon is not None else 0.0
    rows = []
    for name, model_forecast in forecasts.items():
        status = model_forecast.status
        fitted = status.eq(STATUS_OK)
        summary = summarize_window(
            actual, model_forecast.values, weight, base, train_rates, protocol.season_length, tie_epsilon
        )
        summary.update(
            model=name,
            partition=window.partition,
            origin_month=window.origin_month,
            target_month=target,
            n_series=int(len(actual)),
            status_ok=int(status.eq(STATUS_OK).sum()),
            status_fallback=int(status.eq(STATUS_FALLBACK).sum()),
            status_ineligible=int(status.eq(STATUS_INELIGIBLE).sum()),
        )
        # sensitivity: model and benchmark on the same successfully-fitted series
        if fitted.any():
            summary["wmae_sensitivity"] = pooled_wmae(actual[fitted], model_forecast.values[fitted], weight[fitted])
            summary["wmae_base_sensitivity"] = pooled_wmae(actual[fitted], base[fitted], weight[fitted])
        else:
            summary["wmae_sensitivity"] = float("nan")
            summary["wmae_base_sensitivity"] = float("nan")
        rows.append(summary)
    return pd.DataFrame(rows)


def _eligible_windows(partition, protocol: Protocol):
    windows = [w for w in build_windows(protocol) if w.partition == partition]
    min_train = protocol.min_observations or 1
    return [w for w in windows if len(w.train_months) >= min_train]


def _common_series(windows, rates) -> pd.Index:
    if not windows:
        return rates.index
    common = None
    for window in windows:
        target = window.target_months[0]
        if target not in rates.columns:
            continue
        present = rates.index[rates[target].notna()]
        common = present if common is None else common.intersection(present)
    return common if common is not None else rates.index


def run_partition(partition, rates, exposure, protocol: Protocol, models=MAIN_ROUND, with_common_subset=True) -> pd.DataFrame:
    windows = _eligible_windows(partition, protocol)
    frames = []
    full = [evaluate_window(w, rates, exposure, protocol, models) for w in windows]
    if full:
        block = pd.concat(full, ignore_index=True)
        block["universe"] = "full"
        frames.append(block)
    if with_common_subset and windows:
        subset = _common_series(windows, rates)
        common = [evaluate_window(w, rates, exposure, protocol, models, series_subset=subset) for w in windows]
        block = pd.concat(common, ignore_index=True)
        block["universe"] = "common"
        frames.append(block)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_series_matrices(repo=REPO_ROOT):
    panel = load_panel(repo)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    return series, rates, exposure


def _selfcheck() -> None:
    import numpy as np

    index = pd.Index(
        [(uf, "breast_imaging", "40-49", "Feminino") for uf in ("AC", "RO", "PA", "AM", "RR", "AP")]
    )
    months = [f"2025{m:02d}" for m in range(1, 9)]
    rng = np.random.default_rng(0)
    rates = pd.DataFrame(rng.uniform(0, 20, size=(len(index), len(months))), index=index, columns=months)
    exposure = pd.DataFrame(100.0, index=index, columns=months)
    proto = Protocol()
    frame = run_partition("development", rates, exposure, proto)
    assert not frame.empty
    assert set(frame["model"]) == set(MAIN_ROUND)
    assert set(frame["universe"]) == {"full", "common"}
    assert (frame["status_ok"] + frame["status_fallback"] + frame["status_ineligible"] == frame["n_series"]).all()
    base = frame[(frame["model"] == BENCHMARK) & (frame["universe"] == "full")]
    assert (base["relative_improvement"].abs() < 1e-9).all()
    print("evaluate self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
