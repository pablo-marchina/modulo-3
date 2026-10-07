#!/usr/bin/env python3
"""Exploratory combination diagnostic -- development (and weakly contaminated validation) only.

Question: the local ETS loses alone, but can a **combination** with the benchmark help? This tests
simple blends `w * benchmark + (1-w) * ets` and the shrinkage form `benchmark * (1 + lambda*(ets/benchmark - 1))`
using a **restricted level-only ETS** (not the default AutoETS that lost), reporting pooled and
unweighted WMAE, per-window, gain concentration and a cluster bootstrap.

Post-hoc and exploratory: it cannot support adoption. The honest test is the clean final in
`temporal_addendum_01.md`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal import robustness  # noqa: E402
from temporal.exploratory import ses_forecast, trailing_mean_forecast  # noqa: E402
from temporal.models import benchmark_forecast  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN, load_protocol  # noqa: E402
from temporal.splits import build_windows  # noqa: E402

WEIGHTS = (0.25, 0.5, 0.75)
ALPHA = 0.3


def _per_window(base: pd.Series, cand: pd.Series, actual: pd.Series, weight: pd.Series, service, calendar, window):
    idx = actual.index
    base = base.reindex(idx).fillna(0.0)
    cand = cand.reindex(idx).fillna(0.0)
    frame = pd.DataFrame(
        {
            "series": ["|".join(map(str, k)) for k in idx],
            "weight": weight.reindex(idx).fillna(0.0).to_numpy(),
            "err_base": (actual - base).abs().to_numpy(),
            "err_cand": (actual - cand).abs().to_numpy(),
            "service": service,
            "calendar": calendar,
            "window": window,
        }
    )
    return frame


def collect(protocol, rates, exposure, partition) -> dict:
    windows = [w for w in build_windows(protocol) if w.partition == partition]
    windows = [w for w in windows if len(w.train_months) >= (protocol.min_observations or 1)]
    frames: dict[str, list] = {}
    for window in windows:
        train_months = [m for m in window.train_months if m in rates.columns]
        tr = rates[train_months]
        te = exposure.reindex_like(rates)[train_months]
        target = window.target_months[0]
        actual = rates[target]
        weight = exposure[window.origin_month].astype(float)
        base = benchmark_forecast(tr, te)
        ets = ses_forecast(tr, ALPHA)
        cands = {"level_ets": ets}
        for w in WEIGHTS:
            cands[f"blend_w{w:g}"] = w * base + (1 - w) * ets
        for lam in (0.25, 0.5, 0.75):
            cands[f"shrink_l{lam:g}"] = base * (1 + lam * (ets / base.replace(0, np.nan) - 1))
        service = [k[1] for k in actual.index]
        for name, cand in cands.items():
            frames.setdefault(name, []).append(
                _per_window(base, cand, actual, weight, service, target[-2:], target)
            )
    return {name: pd.concat(rows, ignore_index=True) for name, rows in frames.items()}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Exploratory combination diagnostic.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--protocol", type=Path, default="config/temporal_protocol_multiyear.json")
    parser.add_argument("--panel", type=Path, default="data/interim/panel_2023_2024/modeling_panel_v2_2023_2024.csv")
    args = parser.parse_args(argv)

    proto = load_protocol(args.protocol)
    panel = load_panel(args.repo, path=args.panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)

    lines = [
        "# Temporal extension -- exploratory combination diagnostic",
        "",
        "**Post-hoc and exploratory; cannot support adoption.** Level-only ETS (alpha=0.3) combined with",
        "the benchmark. Development = 2023-01..2024-10; validation = 2024-11/12 (weakly contaminated).",
        "",
    ]
    for partition in ("development", "validation"):
        frames = collect(proto, rates, exposure, partition)
        lines += [
            f"## {partition}",
            "",
            "| candidate | pooled | unweighted | concentration | CI low | CI high |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for name, frame in frames.items():
            result = robustness.analyze(frame)
            boot = robustness.cluster_bootstrap(frame, n_bootstrap=1000, seed=proto.seed)
            lines.append(
                f"| {name} | {result['pooled_relative']:+.2%} | {result['unweighted_relative']:+.2%} | "
                f"{result['gain_concentration_top5']:.2f} | {boot['ci_low']:+.2%} | {boot['ci_high']:+.2%} |"
            )
        lines.append("")
        print(f"[combination] {partition}:")
        for name, frame in frames.items():
            result = robustness.analyze(frame)
            boot = robustness.cluster_bootstrap(frame, n_bootstrap=500, seed=proto.seed)
            print(
                f"  {name:14s} pooled {result['pooled_relative']:+.2%} unweighted "
                f"{result['unweighted_relative']:+.2%} conc {result['gain_concentration_top5']:.2f} "
                f"CI [{boot['ci_low']:+.2%},{boot['ci_high']:+.2%}]"
            )
    md = Path(args.repo) / "assets" / "temporal" / "temporal_combination_exploratory.md"
    md.write_text("\n".join(lines), encoding="utf-8")
    print(f"-> {md}")
    return 0


def _selfcheck() -> None:
    index = pd.Index([("AC", "breast_imaging", "40-49", "Feminino")])
    months = [f"2025{m:02d}" for m in range(1, 5)]
    rates = pd.DataFrame([[10.0, 12, 11, 13]], index=index, columns=months)
    exposure = pd.DataFrame([[100.0] * 4], index=index, columns=months)
    base = rates.mean(axis=1)
    ets = ses_forecast(rates, ALPHA)
    blend = 0.5 * base + 0.5 * ets
    assert np.isfinite(float(blend.iloc[0]))
    print("combination self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
