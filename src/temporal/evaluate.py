"""Rolling-origin evaluation over the partitions (plan §4, §9).

One window: fit every candidate on the training months, forecast the target month, score against the
actual with the origin exposure as weight. A stage concatenates its windows and aggregates per model.
Validation and final stages are refused until the protocol is frozen.
"""

from __future__ import annotations

import pandas as pd

from .metrics import summarize_window
from .models import BENCHMARK, MAIN_ROUND, forecast_all
from .panel import build_series_panel, load_panel, series_matrix
from .protocol import (
    EXPOSURE_COLUMN,
    MONTH_COLUMN,
    REPO_ROOT,
    TARGET_COLUMN,
    Protocol,
)
from .splits import build_windows

PARTITION_BY_STAGE = {"e1": "development", "e2": "validation", "e3": "validation", "e4": "validation", "e5": "validation", "final": "final"}


def evaluate_window(window, rates, exposure, protocol: Protocol, models=MAIN_ROUND, tie_epsilon=0.0) -> pd.DataFrame:
    train_months = [m for m in window.train_months if m in rates.columns]
    train_rates = rates[train_months]
    train_exposure = exposure.reindex_like(rates)[train_months]
    target = window.target_months[0]
    if target not in rates.columns:
        raise KeyError(f"target month {target} is absent from the series matrix")
    actual = rates[target]
    weight = exposure[window.origin_month].astype(float)
    forecasts = forecast_all(train_rates, train_exposure, protocol, models)
    base = forecasts[BENCHMARK].values
    rows = []
    for name, model_forecast in forecasts.items():
        summary = summarize_window(
            actual, model_forecast.values, weight, base, train_rates, protocol.season_length, tie_epsilon
        )
        summary.update(
            model=name,
            partition=window.partition,
            origin_month=window.origin_month,
            target_month=target,
        )
        rows.append(summary)
    return pd.DataFrame(rows)


def run_partition(partition, rates, exposure, protocol: Protocol, models=MAIN_ROUND) -> pd.DataFrame:
    windows = [w for w in build_windows(protocol) if w.partition == partition]
    frames = [evaluate_window(w, rates, exposure, protocol, models) for w in windows]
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
        [(uf, svc, age, sex) for uf in ("AC", "RO") for svc in ("breast_imaging",) for age in ("40-49",) for sex in ("Feminino",)]
    )
    months = [f"2025{m:02d}" for m in range(1, 9)]
    rng = np.random.default_rng(0)
    rates = pd.DataFrame(rng.uniform(0, 20, size=(len(index), len(months))), index=index, columns=months)
    exposure = pd.DataFrame(100.0, index=index, columns=months)
    proto = Protocol()
    frame = run_partition("development", rates, exposure, proto)
    assert not frame.empty
    assert set(frame["model"]) == set(MAIN_ROUND), set(frame["model"])
    assert frame["target_month"].nunique() == len(proto.dev_months) - 1
    # the benchmark's improvement against itself is exactly zero
    base_rows = frame[frame["model"] == BENCHMARK]
    assert (base_rows["relative_improvement"].abs() < 1e-9).all()
    print("evaluate self-check OK")


if __name__ == "__main__":
    import sys

    if "--selfcheck" in sys.argv:
        _selfcheck()
