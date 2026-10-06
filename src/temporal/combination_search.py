#!/usr/bin/env python3
"""Exploratory combination search (development-tuned; validation only observed).

Tests the hypothesis "the ETS helps in combination, not alone" and iteratively improves the
combination. The working hypothesis from the diagnostics: the ETS helps the **heavy, smooth** series
(the pooled metric) but hurts the many **small, sparse** series (the unweighted metric). So the
improvement is to apply the ETS **only where it is reliable**, and leave the benchmark elsewhere.

Configurations:
- benchmark (w=0)
- global blend `w*B + (1-w)*L`
- reliability-gated blend: use the blend only for series whose training mean exposure is above a
  quantile, benchmark otherwise.
Estimators L: level-only ETS (alpha grid) and trailing mean (k=3).

Post-hoc and exploratory; development to choose, validation observed; cannot support adoption.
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


def _rows(base, cand, actual, weight, window):
    idx = actual.index
    return pd.DataFrame(
        {
            "series": ["|".join(map(str, k)) for k in idx],
            "weight": weight.reindex(idx).fillna(0.0).to_numpy(),
            "err_base": (actual - base.reindex(idx).fillna(0)).abs().to_numpy(),
            "err_cand": (actual - cand.reindex(idx).fillna(0)).abs().to_numpy(),
            "service": [k[1] for k in idx],
            "calendar": window[-2:],
            "window": window,
        }
    )


def collect(protocol, rates, exposure, partition) -> dict:
    windows = [w for w in build_windows(protocol) if w.partition == partition]
    windows = [w for w in windows if len(w.train_months) >= (protocol.min_observations or 1)]
    acc: dict[str, list] = {}

    def add(name, base, cand, actual, weight, target):
        acc.setdefault(name, []).append(_rows(base, cand, actual, weight, target))

    for window in windows:
        train_months = [m for m in window.train_months if m in rates.columns]
        tr = rates[train_months]
        te = exposure.reindex_like(rates)[train_months]
        target = window.target_months[0]
        actual = rates[target]
        weight = exposure[window.origin_month].astype(float)
        base = benchmark_forecast(tr, te)
        reliability = te.mean(axis=1)  # mean training exposure per series
        ets03 = ses_forecast(tr, 0.3)
        ets05 = ses_forecast(tr, 0.5)
        tm3 = trailing_mean_forecast(tr, te, 3) if len(train_months) >= 3 else base

        add("benchmark", base, base, actual, weight, target)
        for est_name, est in (("ses0.3", ets03), ("ses0.5", ets05), ("tm3", tm3)):
            for w in (0.5,):
                add(f"blend_{est_name}_w{w:g}", base, w * base + (1 - w) * est, actual, weight, target)
            for w in (0.4, 0.5, 0.6):
                for q in (0.6, 0.66, 0.75, 0.8):
                    thr = reliability.quantile(q)
                    mask = reliability >= thr
                    cand = base.copy()
                    cand[mask] = w * base[mask] + (1 - w) * est[mask]
                    add(f"gated_{est_name}_w{w:g}_q{q:g}", base, cand, actual, weight, target)
            # smooth ramp: ETS weight proportional to reliability, capped at the 90th percentile
            cap = reliability.quantile(0.9)
            ratio = (reliability / cap).clip(0, 1) if cap > 0 else reliability * 0
            for w in (0.3, 0.5, 0.7):
                eff = (w * ratio).clip(0, 1)
                cand = base * (1 - eff) + est * eff
                add(f"ramp_{est_name}_w{w:g}", base, cand, actual, weight, target)
    return {name: pd.concat(rows, ignore_index=True) for name, rows in acc.items()}


def summarize(frames) -> pd.DataFrame:
    rows = []
    for name, frame in frames.items():
        result = robustness.analyze(frame)
        boot = robustness.cluster_bootstrap(frame, n_bootstrap=400, seed=42)
        rows.append(
            {
                "candidate": name,
                "pooled": result["pooled_relative"],
                "unweighted": result["unweighted_relative"],
                "concentration": result["gain_concentration_top5"],
                "ci_low": boot["ci_low"],
                "ci_high": boot["ci_high"],
            }
        )
    return pd.DataFrame(rows).sort_values("pooled", ascending=False).reset_index(drop=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Exploratory combination search.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--protocol", type=Path, default="config/temporal_protocol_multiyear.json")
    parser.add_argument("--panel", type=Path, default="data/interim/panel_2023_2024/modeling_panel_v2_2023_2024.csv")
    args = parser.parse_args(argv)

    proto = load_protocol(args.protocol)
    panel = load_panel(args.repo, path=args.panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)

    dev = summarize(collect(proto, rates, exposure, "development"))
    val = summarize(collect(proto, rates, exposure, "validation"))
    md = Path(args.repo) / "assets" / "temporal" / "temporal_combination_search.md"
    lines = [
        "# Temporal extension -- exploratory combination search",
        "",
        "Development-tuned; validation observed (weakly contaminated). Not adoption. See the search in",
        "`src/temporal/combination_search.py`.",
        "",
        "## Development",
        "",
        "| candidate | pooled | unweighted | concentration | CI low | CI high |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in dev.itertuples(index=False):
        lines.append(f"| {row.candidate} | {row.pooled:+.2%} | {row.unweighted:+.2%} | {row.concentration:.2f} | {row.ci_low:+.2%} | {row.ci_high:+.2%} |")
    lines += ["", "## Validation (observed)", "", "| candidate | pooled | unweighted | concentration | CI low | CI high |", "|---|---:|---:|---:|---:|---:|"]
    for row in val.itertuples(index=False):
        lines.append(f"| {row.candidate} | {row.pooled:+.2%} | {row.unweighted:+.2%} | {row.concentration:.2f} | {row.ci_low:+.2%} | {row.ci_high:+.2%} |")
    lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    print("== development (top 12) ==")
    print(dev.head(12).to_string(index=False))
    print("\n== validation (top 12) ==")
    print(val.head(12).to_string(index=False))
    print(f"-> {md}")
    return 0


def _selfcheck() -> None:
    index = pd.Index([("AC", "breast_imaging", "40-49", "Feminino")])
    months = [f"2025{m:02d}" for m in range(1, 5)]
    rates = pd.DataFrame([[10.0, 12, 11, 13]], index=index, columns=months)
    exposure = pd.DataFrame([[100.0] * 4], index=index, columns=months)
    base = rates.mean(axis=1)
    ets = ses_forecast(rates, 0.3)
    assert np.isfinite(float((0.5 * base + 0.5 * ets).iloc[0]))
    print("combination_search self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
