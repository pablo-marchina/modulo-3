#!/usr/bin/env python3
"""Exploratory diagnostic (Part C) -- development data only.

Post-hoc and exploratory: compares the benchmark against trailing means (k = 3, 6, 12) and a
level-only ETS (simple exponential smoothing with a fixed alpha grid) on the **development** windows
of the multi-year protocol. The goal is to learn whether level-estimation variance explains the
earlier loss. It uses no validation or final data, chooses nothing for adoption, and cannot by itself
support a claim.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal import metrics  # noqa: E402
from temporal.global_models import BENCHMARK, benchmark_series_rate  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN, load_protocol  # noqa: E402
from temporal.splits import build_windows  # noqa: E402

ALPHAS = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9)


def trailing_mean_forecast(train_rates, train_exposure, k):
    cols = list(train_rates.columns)[-k:]
    r = train_rates[cols]
    e = train_exposure[cols]
    return (r * e).sum(axis=1) / e.sum(axis=1).replace(0, np.nan)


def ses_forecast(train_rates, alpha):
    """Level-only ETS: level_t = alpha*y_t + (1-alpha)*level_{t-1}; forecast = last level."""
    out = []
    for row in train_rates.to_numpy(dtype=float):
        finite = row[np.isfinite(row)]
        if finite.size == 0:
            out.append(0.0)
            continue
        level = finite[0]
        for y in finite[1:]:
            level = alpha * y + (1 - alpha) * level
        out.append(level)
    return pd.Series(out, index=train_rates.index)


def run(protocol, rates, exposure) -> pd.DataFrame:
    windows = [w for w in build_windows(protocol) if w.partition == "development"]
    rows = []
    for window in windows:
        train_months = [m for m in window.train_months if m in rates.columns]
        tr = rates[train_months]
        te = exposure.reindex_like(rates)[train_months]
        target = window.target_months[0]
        if target not in rates.columns:
            continue
        actual = rates[target]
        weight = exposure[window.origin_month].astype(float)
        forecasts = {BENCHMARK: benchmark_series_rate_long(tr)}
        for k in (3, 6, 12):
            if len(train_months) >= k:
                forecasts[f"trailing_mean_k{k}"] = trailing_mean_forecast(tr, te, k)
        for alpha in ALPHAS:
            forecasts[f"ses_alpha_{alpha:g}"] = ses_forecast(tr, alpha)
        base = forecasts[BENCHMARK].reindex(actual.index).fillna(0.0)
        base_wmae = metrics.pooled_wmae(actual, base, weight)
        for name, forecast in forecasts.items():
            forecast = forecast.reindex(actual.index).fillna(0.0)
            wmae = metrics.pooled_wmae(actual, forecast, weight)
            rows.append(
                {
                    "model": name,
                    "partition": "development",
                    "target_month": target,
                    "wmae": wmae,
                    "wmae_base": base_wmae,
                    "relative_improvement": (base_wmae - wmae) / base_wmae if base_wmae else np.nan,
                    "unweighted_mae": metrics.mean_absolute_error(actual, forecast),
                }
            )
    return pd.DataFrame(rows)


def benchmark_series_rate_long(train_rates):
    """Pooled benchmark rate over the training window from the rates matrix (mean of columns)."""
    return train_rates.mean(axis=1, skipna=True)


def _selfcheck() -> None:
    index = pd.Index([("AC", "breast_imaging", "40-49", "Feminino")])
    months = [f"2025{m:02d}" for m in range(1, 7)]
    rates = pd.DataFrame([[10.0, 12, 11, 13, 12, 14]], index=index, columns=months)
    exposure = pd.DataFrame([[100.0] * 6], index=index, columns=months)
    tm = trailing_mean_forecast(rates, exposure, 3)
    assert abs(float(tm.iloc[0]) - 13.0) < 1e-9  # mean of last 3 (13,12,14)
    ses = ses_forecast(rates, 0.5)
    assert np.isfinite(float(ses.iloc[0]))
    print("exploratory self-check OK")


def main(argv=None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Exploratory development diagnostic (Part C).")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--protocol", type=Path, default="config/temporal_protocol_multiyear.json")
    parser.add_argument("--panel", type=Path, default="data/interim/panel_2023_2024/modeling_panel_v2_2023_2024.csv")
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0

    proto = load_protocol(args.protocol)
    panel = load_panel(args.repo, path=args.panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    frame = run(proto, rates, exposure)
    agg = (
        frame.groupby("model", observed=True)
        .agg(mean_wmae=("wmae", "mean"), mean_wmae_base=("wmae_base", "mean"),
             mean_relative_improvement=("relative_improvement", "mean"),
             mean_unweighted_mae=("unweighted_mae", "mean"), n_windows=("target_month", "nunique"))
        .reset_index()
    )
    md = Path(args.repo) / "assets" / "temporal" / "temporal_exploratory_dev.md"
    lines = [
        "# Temporal extension -- exploratory development diagnostic (Part C)",
        "",
        "**Post-hoc and exploratory. Development windows only; no validation/final data; cannot support",
        "adoption.** Trailing means (k = 3, 6, 12) and level-only ETS (alpha grid) vs the benchmark.",
        "",
        "| model | windows | WMAE | base WMAE | mean rel. improvement | mean unweighted MAE |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in agg.itertuples(index=False):
        lines.append(
            f"| {row.model} | {row.n_windows} | {row.mean_wmae:.4f} | {row.mean_wmae_base:.4f} | "
            f"{row.mean_relative_improvement:+.2%} | {row.mean_unweighted_mae:.4f} |"
        )
    lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[exploratory] {len(frame)} rows -> {md}")
    print(agg.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
