#!/usr/bin/env python3
"""Exploratory hybrid models (Plan v3 section 5.3) -- development-tuned, validation observed.

Two structurally-motivated candidates that fix the flaws found in the audit:

- **Corrected seasonal factor** (fixes the `seasonal_index` flaw, audit A.4): a month factor is the
  average over prior years of `rate(service, month) / rate(service, that year)` (a **ratio to the
  year mean**), so it is not contaminated by the year level shift. Forecast = benchmark level x factor.
- **V-H2 aggregated temporal shape** (plan section 5.3): the benchmark is the level; the temporal
  model is a factor fitted on the **aggregated** `state x service` monthly rate (less noise) and applied
  to each stratum's benchmark rate: `forecast = benchmark_stratum x (ses_forecast_agg / train_mean_agg)`.

Plus reliability-gated/ramped blends of these with the benchmark (the combination that worked).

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
from temporal.exploratory import ses_forecast  # noqa: E402
from temporal.global_models import BENCHMARK, series_long  # noqa: E402
from temporal.models import benchmark_forecast  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN, load_protocol  # noqa: E402
from temporal.splits import build_windows  # noqa: E402

STATE = "SG_UF_BENEFICIARIO"
SERVICE = "category"
CAL = "calendar_month"
YEAR = "year"
RATE = "rate_per_1000"
CLAIMS = "claim_count"


def _long(panel):
    long = series_long(panel)
    long["ym"] = long["reference_month"].astype(str).str.zfill(6)
    long[CAL] = long["ym"].str[-2:]
    long[YEAR] = long["ym"].str[:4]
    return long


def corrected_seasonal_factor(long_train):
    """Per (service, calendar) factor = mean over years of rate(service, month)/rate(service, year)."""
    by = long_train.groupby([SERVICE, YEAR, CAL], observed=True).agg(
        **{"_c": (CLAIMS, "sum"), "_e": (EXPOSURE_COLUMN, "sum")}
    )
    by["_rate"] = by["_c"] / by["_e"].where(by["_e"] > 0) * 1000.0
    year_mean = by.groupby([SERVICE, YEAR], observed=True)["_rate"].transform("mean")
    by["_ratio"] = by["_rate"] / year_mean
    factor = by.groupby([SERVICE, CAL], observed=True)["_ratio"].mean()
    factor.name = "corrected_factor"
    return factor


def aggregate_factor(long_train, index, alpha=0.3):
    """V-H2 factor per (state, service): SES on the aggregated monthly rate / aggregate train mean.

    Aggregates `state x service` (pooling age/sex) so the level is estimated on a less noisy series,
    then applies the factor to each stratum's benchmark rate. Returns a Series aligned to `index`.
    """
    agg = long_train.groupby([STATE, SERVICE, "ym"], observed=True).agg(
        **{"_c": (CLAIMS, "sum"), "_e": (EXPOSURE_COLUMN, "sum")}
    )
    agg["_rate"] = agg["_c"] / agg["_e"].where(agg["_e"] > 0) * 1000.0
    pivot = agg["_rate"].unstack("ym")
    forecast = ses_forecast(pivot, alpha)
    mean = pivot.mean(axis=1, skipna=True)
    factor = (forecast / mean.replace(0, np.nan)).fillna(1.0)
    factor_map = factor.to_dict()
    values = [factor_map.get((str(key[0]), str(key[1])), 1.0) for key in index]
    return pd.Series(values, index=index)


def evaluate(protocol, panel, partition="development") -> dict:
    long = _long(panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    frames: dict[str, list] = {}

    def add(name, base, cand, actual, weight, target):
        idx = actual.index
        frames.setdefault(name, []).append(
            pd.DataFrame(
                {
                    "series": ["|".join(map(str, k)) for k in idx],
                    "weight": weight.reindex(idx).fillna(0.0).to_numpy(),
                    "err_base": (actual - base.reindex(idx).fillna(0)).abs().to_numpy(),
                    "err_cand": (actual - cand.reindex(idx).fillna(0)).abs().to_numpy(),
                    "service": [k[1] for k in idx],
                    "calendar": target[-2:],
                    "window": target,
                }
            )
        )

    windows = [w for w in build_windows(protocol) if w.partition == partition]
    windows = [w for w in windows if len(w.train_months) >= (protocol.min_observations or 1)]
    for window in windows:
        train_months = [m for m in window.train_months if m in rates.columns]
        tr = rates[train_months]
        te = exposure.reindex_like(rates)[train_months]
        target = window.target_months[0]
        actual = rates[target]
        weight = exposure[window.origin_month].astype(float)
        base = benchmark_forecast(tr, te)
        long_train = long[long["ym"].isin(train_months)]
        reliability = te.mean(axis=1)

        service_of = np.array([k[1] for k in actual.index])
        state_of = np.array([k[0] for k in actual.index])

        # corrected seasonal
        cfact = corrected_seasonal_factor(long_train)
        cal = target[-2:]
        cf = pd.Series([cfact.get((s, cal), 1.0) for s in service_of], index=actual.index)
        corr = base * cf
        # V-H2 aggregate temporal shape
        vh2f = aggregate_factor(long_train, actual.index)
        vh2 = base * vh2f

        # seasonally-adjusted ETS: deseasonalize the training series with the pooled factor, fit a
        # level-only ETS, then reseasonalize. Fixes the gap where a plain level estimator tracks the
        # autumn level and misses the December drop.
        des = tr.copy()
        for m in train_months:
            fm = pd.Series([cfact.get((s, m[-2:]), 1.0) for s in service_of], index=tr.index)
            des[m] = des[m] / fm
        seasonal_ets = ses_forecast(des, 0.3) * cf

        add("benchmark", base, base, actual, weight, target)
        add("corrected_seasonal", base, corr, actual, weight, target)
        add("vh2_aggregate", base, vh2, actual, weight, target)
        add("seasonal_ets", base, seasonal_ets, actual, weight, target)
        add("blend_seasonal_ets_w0.5", base, 0.5 * base + 0.5 * seasonal_ets, actual, weight, target)
        for name, cand in (("corr", corr), ("vh2", vh2)):
            for q in (0.5, 0.75):
                thr = reliability.quantile(q)
                mask = reliability >= thr
                g = base.copy()
                g[mask] = 0.5 * base[mask] + 0.5 * cand[mask]
                add(f"gated_{name}_q{q:g}", base, g, actual, weight, target)
        add("blend_vh2_w0.5", base, 0.5 * base + 0.5 * vh2, actual, weight, target)
        add("blend_corr_w0.5", base, 0.5 * base + 0.5 * corr, actual, weight, target)
    return {name: pd.concat(rows, ignore_index=True) for name, rows in frames.items()}


def summarize(frames) -> pd.DataFrame:
    rows = []
    for name, frame in frames.items():
        r = robustness.analyze(frame)
        boot = robustness.cluster_bootstrap(frame, n_bootstrap=400, seed=42)
        rows.append({"candidate": name, "pooled": r["pooled_relative"], "unweighted": r["unweighted_relative"],
                     "concentration": r["gain_concentration_top5"], "ci_low": boot["ci_low"], "ci_high": boot["ci_high"]})
    return pd.DataFrame(rows).sort_values("pooled", ascending=False).reset_index(drop=True)


def _selfcheck() -> None:
    rows = []
    for year, level in ((2023, 10.0), (2024, 20.0)):
        for m in range(1, 13):
            rate = level * (0.7 if m == 12 else 1.0)
            rows.append({"reference_month": f"{year}{m:02d}", STATE: "AC", SERVICE: "breast_imaging",
                         "age_bucket": "40-49", "SEXO": "Feminino", EXPOSURE_COLUMN: 1000.0,
                         CLAIMS: rate * 1000 / 1000})
    long = _long(pd.DataFrame(rows))
    f = corrected_seasonal_factor(long)
    # December is much lower than a normal month, and the ratio-to-year-mean is level-invariant
    assert f.get(("breast_imaging", "12")) < 0.8, f.get(("breast_imaging", "12"))
    assert abs(f.get(("breast_imaging", "06")) - 1.0) < 0.05, f.get(("breast_imaging", "06"))
    print("hybrids self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Exploratory hybrids (corrected seasonal, V-H2).")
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
    dev = summarize(evaluate(proto, panel, "development"))
    val = summarize(evaluate(proto, panel, "validation"))
    md = Path(args.repo) / "assets" / "temporal" / "temporal_hybrids_exploratory.md"
    lines = ["# Temporal extension -- exploratory hybrids (development-tuned, validation observed)", "",
             "Not adoption. Corrected seasonal factor (ratio to the year mean) and V-H2 aggregated shape.", "",
             "## Development", "", "| candidate | pooled | unweighted | concentration | CI low | CI high |", "|---|---:|---:|---:|---:|---:|"]
    for row in dev.itertuples(index=False):
        lines.append(f"| {row.candidate} | {row.pooled:+.2%} | {row.unweighted:+.2%} | {row.concentration:.2f} | {row.ci_low:+.2%} | {row.ci_high:+.2%} |")
    lines += ["", "## Validation (observed)", "", "| candidate | pooled | unweighted | concentration | CI low | CI high |", "|---|---:|---:|---:|---:|---:|"]
    for row in val.itertuples(index=False):
        lines.append(f"| {row.candidate} | {row.pooled:+.2%} | {row.unweighted:+.2%} | {row.concentration:.2f} | {row.ci_low:+.2%} | {row.ci_high:+.2%} |")
    lines.append("")
    md.write_text("\n".join(lines), encoding="utf-8")
    print("== development =="); print(dev.to_string(index=False))
    print("\n== validation =="); print(val.to_string(index=False))
    print(f"-> {md}")
    return 0


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
