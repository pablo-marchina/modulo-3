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
from temporal.global_models import poisson_deviance  # noqa: E402
from temporal.models import benchmark_forecast  # noqa: E402
from temporal.seasonal_ets import ALPHA, LAMBDA, forecast as seasonal_forecast  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN  # noqa: E402

ALPHA = 0.3  # frozen with V6, not tuned here


def run(panel_path, eval_years=("2019", "2020", "2021", "2022"), min_history=12, lam=LAMBDA, alpha=ALPHA) -> dict:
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
        v6 = seasonal_forecast(tr, te, long[long["ym"].isin(train)], actual.index, target, alpha=alpha, lam=lam)
        index = actual.index
        base_i = base.reindex(index).fillna(0.0).to_numpy(dtype=float)
        cand_i = v6.reindex(index).fillna(0.0).to_numpy(dtype=float)
        actual_i = actual.to_numpy(dtype=float)
        frames.append(
            pd.DataFrame(
                {
                    "series": ["|".join(map(str, k)) for k in index],
                    "weight": weight.reindex(index).fillna(0.0).to_numpy(),
                    "actual": actual_i,
                    "base": base_i,
                    "cand": cand_i,
                    "err_base": np.abs(actual_i - base_i),
                    "err_cand": np.abs(actual_i - cand_i),
                    "service": [k[1] for k in index],
                    "calendar": target[-2:],
                    "window": target,
                }
            )
        )
    if not frames:
        raise ValueError(
            "honest test scored no month: no eval year in "
            f"{tuple(eval_years)} has at least {min_history} months of history in {panel_path}"
        )
    data = pd.concat(frames, ignore_index=True)
    result = robustness.analyze(data)
    result["bootstrap"] = robustness.cluster_bootstrap(data, n_bootstrap=2000, seed=42)
    result["raw"] = data
    result["metrics"] = {
        "benchmark": error_metrics(data["actual"], data["base"], data["weight"]),
        "v6": error_metrics(data["actual"], data["cand"], data["weight"]),
    }
    return result


def error_metrics(actual, forecast, weight) -> dict:
    """Absolute error metrics: pooled WMAE, unweighted MAE/RMSE and R^2 on the rate."""
    a = np.asarray(actual, dtype=float)
    f = np.asarray(forecast, dtype=float)
    w = np.asarray(weight, dtype=float)
    mask = np.isfinite(a) & np.isfinite(f)
    a, f, w = a[mask], f[mask], w[mask]
    weighted = np.isfinite(w) & (w > 0)
    wmae = float(np.sum(w[weighted] * np.abs(a[weighted] - f[weighted])) / np.sum(w[weighted])) if weighted.any() else float("nan")
    mae = float(np.mean(np.abs(a - f)))
    rmse = float(np.sqrt(np.mean((a - f) ** 2)))
    ss_tot = float(np.sum((a - a.mean()) ** 2))
    r2 = float(1 - np.sum((a - f) ** 2) / ss_tot) if ss_tot > 0 else float("nan")
    # Poisson deviance on the implied counts (rate * exposure / 1000); the right loss for counts
    exposure = np.where(np.isfinite(w), w, 0.0)
    deviance = poisson_deviance(a * exposure / 1000.0, f * exposure / 1000.0)
    return {"wmae": wmae, "mae": mae, "rmse": rmse, "r2": r2, "poisson_deviance": deviance}


def group_metrics(frame, column) -> list[dict]:
    """Per-group WMAE and Poisson deviance for the benchmark and V6, with the relative change."""
    rows = []
    for key, g in frame.groupby(column, observed=True):
        base = error_metrics(g["actual"], g["base"], g["weight"])
        cand = error_metrics(g["actual"], g["cand"], g["weight"])
        rows.append({"group": key, "base": base, "cand": cand})
    return rows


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
        "## Error metrics (out-of-sample)",
        "",
        "| metric | official benchmark | V6 | change |",
        "|---|---:|---:|---:|",
    ]
    b, v = result["metrics"]["benchmark"], result["metrics"]["v6"]
    def change(base_value, cand_value):
        if not np.isfinite(base_value) or base_value == 0:
            return "n/a"
        return f"{(base_value - cand_value) / base_value:+.2%}"
    lines += [
        f"| WMAE (exposure-weighted) | {b['wmae']:.4f} | {v['wmae']:.4f} | {change(b['wmae'], v['wmae'])} |",
        f"| MAE (per series) | {b['mae']:.4f} | {v['mae']:.4f} | {change(b['mae'], v['mae'])} |",
        f"| RMSE | {b['rmse']:.4f} | {v['rmse']:.4f} | {change(b['rmse'], v['rmse'])} |",
        f"| R^2 | {b['r2']:.4f} | {v['r2']:.4f} | {v['r2'] - b['r2']:+.4f} |",
        f"| Poisson deviance (counts) | {b['poisson_deviance']:.4f} | {v['poisson_deviance']:.4f} | "
        f"{change(b['poisson_deviance'], v['poisson_deviance'])} |",
        "",
    ]

    def group_section(title, rows):
        lines = [
            f"## {title}",
            "",
            "| group | WMAE official | WMAE V6 | WMAE change | Poisson dev official | Poisson dev V6 | dev change |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for row in rows:
            base, cand = row["base"], row["cand"]
            lines.append(
                f"| {row['group']} | {base['wmae']:.4f} | {cand['wmae']:.4f} | {change(base['wmae'], cand['wmae'])} | "
                f"{base['poisson_deviance']:.4f} | {cand['poisson_deviance']:.4f} | "
                f"{change(base['poisson_deviance'], cand['poisson_deviance'])} |"
            )
        lines.append("")
        return lines

    lines += group_section("By calendar month", sorted(group_metrics(d, "calendar"), key=lambda r: r["group"]))
    lines += group_section("By service", sorted(group_metrics(d, "service"), key=lambda r: r["group"]))

    wins = sum(1 for value in result["by_window"].values() if value > 0)
    total = len(result["by_window"])
    lines += [f"## Windows improved: {wins}/{total}", "", "| window | pooled rel. |", "|---|---:|"]
    for window, value in result["by_window"].items():
        lines.append(f"| {window} | {pct(value)} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Honest out-of-sample test of V6.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--panel", default="data/interim/panel_2018_2022/modeling_panel_v2_2018_2022.csv")
    parser.add_argument("--tag", default="2019-2022")
    parser.add_argument("--eval-years", default="2019,2020,2021,2022", help="comma-separated scored years")
    parser.add_argument("--lam", type=float, default=LAMBDA, help="seasonal factor shrinkage (1.0 = V6)")
    parser.add_argument("--lam-rule", action="store_true", help="use the V8 reliability rule (0.75 one prior year, else 0.5)")
    parser.add_argument("--alpha", type=float, default=ALPHA, help="level-ETS alpha")
    args = parser.parse_args(argv)
    eval_years = tuple(y.strip() for y in args.eval_years.split(",") if y.strip())
    lam = None if args.lam_rule else args.lam
    result = run(Path(args.repo) / args.panel, eval_years=eval_years, lam=lam, alpha=args.alpha)
    suffix = "_v8" if args.lam_rule else ("_v7" if abs(args.lam - 1.0) > 1e-9 else "")
    md = Path(args.repo) / "assets" / "temporal" / f"temporal_honest_test{suffix}.md"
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
    v6 = seasonal_forecast(tr, te, long[long["ym"].isin(train)], actual.index, "202012", lam=LAMBDA)
    assert np.isfinite(v6).all()
    print("honest_test self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
