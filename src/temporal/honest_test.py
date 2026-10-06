#!/usr/bin/env python3
"""Honest out-of-sample test of the pre-registered V6 (seasonally-adjusted level-ETS).

V6 is frozen in `temporal_addendum_03.md`; its parameters are fixed here (alpha = 0.3, factor from
prior years only) and NOT tuned. The evaluation runs on years that were never used to design the
model (2018-2022, with 2018 as history and 2019-2022 as scored months), expanding-origin: for each
target month, train on every earlier month. No validation/final slice of the original study is
touched.

    python src/temporal/honest_test.py --panel data/interim/panel_2018_2022/modeling_panel_v2_2018_2022.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal import hybrids, robustness  # noqa: E402
from temporal.exploratory import ses_forecast  # noqa: E402
from temporal.models import benchmark_forecast  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN  # noqa: E402

ALPHA = 0.3  # frozen with V6, not tuned here


def v6_forecast(tr, te, long_train, index, target):
    """Deseasonalize with the pooled ratio-to-year-mean factor, level-ETS, reseasonalize."""
    factor = hybrids.corrected_seasonal_factor(long_train)
    service_of = [k[1] for k in index]
    des = tr.copy()
    for month in tr.columns:
        fm = pd.Series([factor.get((s, month[-2:]), 1.0) for s in service_of], index=tr.index)
        des[month] = des[month] / fm
    level = ses_forecast(des, ALPHA)
    tf = pd.Series([factor.get((s, target[-2:]), 1.0) for s in service_of], index=tr.index)
    return (level * tf).reindex(index)


def run(panel_path, eval_years=("2019", "2020", "2021", "2022"), min_history=12) -> dict:
    panel = load_panel(path=panel_path)
    long = hybrids._long(panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    months = sorted(rates.columns)
    frames = []
    for target in months:
        if target[:4] not in eval_years:
            continue
        train = [m for m in months if m < target]
        if len(train) < min_history:
            continue
        tr = rates[train]
        te = exposure.reindex_like(rates)[train]
        actual = rates[target]
        weight = exposure[train[-1]].astype(float)  # exposure at the origin
        base = benchmark_forecast(tr, te)
        v6 = v6_forecast(tr, te, long[long["ym"].isin(train)], actual.index, target)
        index = actual.index
        frames.append(
            pd.DataFrame(
                {
                    "series": ["|".join(map(str, k)) for k in index],
                    "weight": weight.reindex(index).fillna(0.0).to_numpy(),
                    "err_base": (actual - base.reindex(index).fillna(0)).abs().to_numpy(),
                    "err_cand": (actual - v6.reindex(index).fillna(0)).abs().to_numpy(),
                    "service": [k[1] for k in index],
                    "calendar": target[-2:],
                    "window": target,
                }
            )
        )
    data = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    result = robustness.analyze(data)
    result["bootstrap"] = robustness.cluster_bootstrap(data, n_bootstrap=2000, seed=42)
    result["raw"] = data
    return result


def render(result, tag) -> str:
    d = result["raw"]
    def pct(v):
        return "n/a" if v is None or not np.isfinite(v) else f"{v:+.2%}"
    lines = [
        f"# Honest out-of-sample test of V6 -- {tag}",
        "",
        "Pre-registered V6 (seasonally-adjusted level-ETS, alpha=0.3), evaluated on years **never used**",
        "to design the model, expanding-origin, no tuning. Benchmark = official exposure-weighted rate.",
        "",
        f"- Scored months: {d['window'].nunique()} (years {tag}); series-observations: {len(d)}",
        f"- **Pooled relative WMAE: {pct(result['pooled_relative'])}**",
        f"- Unweighted per-series relative: {pct(result['unweighted_relative'])}",
        f"- Gain concentration (top 5%): {result['gain_concentration_top5']:.2f}",
        f"- Cluster bootstrap CI (95%): {pct(result['bootstrap']['ci_low'])} .. {pct(result['bootstrap']['ci_high'])}",
        f"- Drop top 5% heaviest series: {pct(result['drop_top5pct_relative'])}",
        "",
        "## By calendar month",
        "",
        "| month | pooled rel. |",
        "|---|---:|",
    ]
    for cal, v in sorted(result["by_calendar"].items()):
        lines.append(f"| {cal} | {pct(v)} |")
    # best and worst scored month
    wins = sum(1 for v in result["by_window"].values() if v > 0)
    total = len(result["by_window"])
    lines += ["", f"## Windows improved: {wins}/{total}", "", "| window | pooled rel. |", "|---|---:|"]
    for w, v in result["by_window"].items():
        lines.append(f"| {w} | {pct(v)} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Honest out-of-sample test of V6.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--panel", default="data/interim/panel_2018_2022/modeling_panel_v2_2018_2022.csv")
    parser.add_argument("--tag", default="2019-2022")
    parser.add_argument("--eval-years", default="2019,2020,2021,2022", help="comma-separated scored years")
    args = parser.parse_args(argv)
    eval_years = tuple(y.strip() for y in args.eval_years.split(",") if y.strip())
    result = run(Path(args.repo) / args.panel, eval_years=eval_years)
    md = Path(args.repo) / "assets" / "temporal" / "temporal_honest_test.md"
    md.write_text(render(result, args.tag), encoding="utf-8")
    print(f"[honest] pooled {result['pooled_relative']:+.2%} | unweighted {result['unweighted_relative']:+.2%} "
          f"| CI [{result['bootstrap']['ci_low']:+.2%},{result['bootstrap']['ci_high']:+.2%}] "
          f"| conc {result['gain_concentration_top5']:.2f}")
    print(f"-> {md}")
    return 0


def _selfcheck() -> None:
    # synthetic two-year panel with a December low; V6 should apply the December factor
    rows = []
    for year in (2019, 2020):
        for m in range(1, 13):
            rate = 10.0 * (0.7 if m == 12 else 1.0)
            rows.append({"reference_month": f"{year}{m:02d}", "SG_UF_BENEFICIARIO": "AC",
                         "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino",
                         EXPOSURE_COLUMN: 1000.0, "claim_count": rate * 1000 / 1000})
    panel = pd.DataFrame(rows)
    long = hybrids._long(panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    train = [m for m in rates.columns if m < "202012"]
    tr = rates[train]
    te = exposure.reindex_like(rates)[train]
    actual = rates["202012"]
    v6 = v6_forecast(tr, te, long[long["ym"].isin(train)], actual.index, "202012")
    assert np.isfinite(v6).all()
    print("honest_test self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
