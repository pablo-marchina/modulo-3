#!/usr/bin/env python3
"""Robustness of a temporal candidate against the benchmark (plan §7, §8).

Before trusting the pooled WMAE gain of a candidate (e.g. the 50/50 benchmark+AutoETS average), this
checks where the gain comes from: each window, each service, each calendar month, its concentration
in a few heavy series, whether it survives dropping them, and a **cluster bootstrap over series**
(the resampling unit of plan §8). It also reports the unweighted reading, so a gain that exists only
in the pooled metric is visible.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal.models import AUTOETS, BENCHMARK, SIMPLE_AVERAGE, forecast_all  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN, load_protocol  # noqa: E402
from temporal.splits import build_windows  # noqa: E402

DEFAULT_CANDIDATE = SIMPLE_AVERAGE
DEFAULT_MODELS = (BENCHMARK, AUTOETS, SIMPLE_AVERAGE)


def _per_series_rows(rates, exposure, protocol, window, candidate) -> pd.DataFrame:
    train_months = [m for m in window.train_months if m in rates.columns]
    train_rates = rates[train_months]
    train_exposure = exposure.reindex_like(rates)[train_months]
    target = window.target_months[0]
    actual = rates[target]
    weight = exposure[window.origin_month].astype(float)
    forecasts = forecast_all(train_rates, train_exposure, protocol, DEFAULT_MODELS)
    index = actual.index
    frame = pd.DataFrame(
        {
            "series": ["|".join(map(str, key)) for key in index],
            "weight": weight.to_numpy(),
            "actual": actual.to_numpy(),
            "base": forecasts[BENCHMARK].values.reindex(index).to_numpy(),
            "cand": forecasts[candidate].values.reindex(index).to_numpy(),
            "service": [key[1] for key in index],
            "calendar": target[-2:],
            "window": target,
        }
    )
    frame["err_base"] = (frame["actual"] - frame["base"]).abs()
    frame["err_cand"] = (frame["actual"] - frame["cand"]).abs()
    return frame[["series", "weight", "actual", "err_base", "err_cand", "service", "calendar", "window"]]


def collect_rows(rates, exposure, protocol, partition, candidate=DEFAULT_CANDIDATE) -> pd.DataFrame:
    windows = [w for w in build_windows(protocol) if w.partition == partition]
    min_train = protocol.min_observations or 1
    windows = [w for w in windows if len(w.train_months) >= min_train]
    frames = [_per_series_rows(rates, exposure, protocol, w, candidate) for w in windows]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _pooled(frame, column) -> float:
    w = frame["weight"].to_numpy(dtype=float)
    e = frame[column].to_numpy(dtype=float)
    total = np.nansum(w)
    return float(np.nansum(w * e) / total) if total > 0 else float("nan")


def _relative(frame, column="err_cand", base="err_base") -> float:
    base_wmae = _pooled(frame, base)
    if not np.isfinite(base_wmae) or base_wmae == 0:
        return float("nan")
    return (base_wmae - _pooled(frame, column)) / base_wmae


def _unweighted_relative(frame) -> float:
    base = np.nanmean(frame["err_base"].to_numpy(dtype=float))
    cand = np.nanmean(frame["err_cand"].to_numpy(dtype=float))
    return (base - cand) / base if base else float("nan")


def cluster_bootstrap(frame, n_bootstrap=2000, level=0.95, seed=42) -> dict:
    """Resample series (the plan §8 unit) with replacement and report the improvement CI."""
    rng = np.random.default_rng(seed)
    ids = pd.Index(frame["series"].unique())
    indexed = frame.set_index("series")
    stats = []
    for _ in range(n_bootstrap):
        sample = rng.choice(ids.to_numpy(), size=len(ids), replace=True)
        draw = indexed.loc[sample]
        base = _pooled(draw, "err_base")
        cand = _pooled(draw, "err_cand")
        stats.append((base - cand) / base if base else np.nan)
    stats = np.asarray(stats, dtype=float)
    lo, hi = np.nanpercentile(stats, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return {"point": float(np.nanmean(stats)), "ci_low": float(lo), "ci_high": float(hi), "level": level}


def analyze(frame) -> dict:
    """Every robustness cut for the candidate vs the benchmark on the collected rows."""
    out = {
        "n_rows": int(len(frame)),
        "n_series": int(frame["series"].nunique()),
        "n_windows": int(frame["window"].nunique()),
        "pooled_relative": _relative(frame),
        "unweighted_relative": _unweighted_relative(frame),
        "by_window": {
            window: _relative(group) for window, group in frame.groupby("window", observed=True)
        },
        "by_service": {
            service: _relative(group) for service, group in frame.groupby("service", observed=True)
        },
        "by_calendar": {
            cal: _relative(group) for cal, group in frame.groupby("calendar", observed=True)
        },
    }
    # gain concentration: share of the weighted improvement from the top 5% of series
    per_series = frame.assign(
        improvement=(frame["err_base"] - frame["err_cand"]) * frame["weight"]
    ).groupby("series", observed=True)["improvement"].sum()
    total = per_series[per_series > 0].sum()
    if total > 0:
        k = max(1, int(np.ceil(0.05 * len(per_series))))
        out["gain_concentration_top5"] = float(np.sort(per_series.to_numpy())[-k:].sum() / total)
    else:
        out["gain_concentration_top5"] = float("nan")
    # drop the heaviest series and re-evaluate
    weight_by_series = frame.groupby("series", observed=True)["weight"].sum().sort_values(ascending=False)
    out["drop_top1pct_relative"] = _relative(frame[frame["series"].isin(weight_by_series.index[int(np.ceil(0.01 * len(weight_by_series))):])])
    out["drop_top5pct_relative"] = _relative(frame[frame["series"].isin(weight_by_series.index[int(np.ceil(0.05 * len(weight_by_series))):])])
    return out


def render_markdown(result: dict, candidate: str, tag: str) -> str:
    def pct(value):
        return "n/a" if value is None or not np.isfinite(value) else f"{value:+.2%}"

    lines = [
        f"# Temporal extension -- robustness of `{candidate}` vs the benchmark ({tag})",
        "",
        f"Rows: {result['n_rows']} across {result['n_series']} series and {result['n_windows']} windows.",
        "",
        f"- Pooled relative WMAE improvement: **{pct(result['pooled_relative'])}**",
        f"- Unweighted (per-series mean) relative improvement: **{pct(result['unweighted_relative'])}**",
        f"- Gain concentration (top 5% of series): {result['gain_concentration_top5']:.2f}" if np.isfinite(result["gain_concentration_top5"]) else "- Gain concentration: n/a",
        f"- Drop top 1% heaviest series: **{pct(result['drop_top1pct_relative'])}**",
        f"- Drop top 5% heaviest series: **{pct(result['drop_top5pct_relative'])}**",
        "",
        "## Cluster bootstrap over series",
        "",
        f"- Improvement: {pct(result['bootstrap']['point'])} "
        f"(CI {result['bootstrap']['level']:.0%}: {pct(result['bootstrap']['ci_low'])} .. {pct(result['bootstrap']['ci_high'])})",
        "",
        "## By window",
        "",
        "| window | relative improvement |",
        "|---|---:|",
    ]
    for key, value in result["by_window"].items():
        lines.append(f"| {key} | {pct(value)} |")
    lines += ["", "## By service", "", "| service | relative improvement |", "|---|---:|"]
    for key, value in result["by_service"].items():
        lines.append(f"| {key} | {pct(value)} |")
    lines += ["", "## By calendar month", "", "| month | relative improvement |", "|---|---:|"]
    for key, value in result["by_calendar"].items():
        lines.append(f"| {key} | {pct(value)} |")
    lines.append("")
    return "\n".join(lines)


def _selfcheck() -> None:
    frame = pd.DataFrame(
        {
            "series": ["AC|b|40-49|F", "RO|b|40-49|F"] * 2,
            "weight": [100.0, 50.0, 100.0, 50.0],
            "err_base": [10.0, 10.0, 10.0, 10.0],
            "err_cand": [5.0, 15.0, 5.0, 15.0],
            "service": ["breast_imaging"] * 4,
            "calendar": ["11", "11", "12", "12"],
            "window": ["202411", "202411", "202412", "202412"],
        }
    )
    result = analyze(frame)
    # weighted: candidate errors 5 (w100) and 15 (w50) vs base 10 -> improvement
    assert np.isfinite(result["pooled_relative"])
    boot = cluster_bootstrap(frame, n_bootstrap=200, seed=1)
    assert boot["ci_low"] <= boot["ci_high"]
    assert set(result["by_window"]) == {"202411", "202412"}
    print("robustness self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Robustness of a temporal candidate vs the benchmark.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--protocol", type=Path, default=None)
    parser.add_argument("--panel", type=Path, default=None)
    parser.add_argument("--tag", default="2025")
    parser.add_argument("--partition", default="validation")
    parser.add_argument("--candidate", default=DEFAULT_CANDIDATE)
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0

    proto = load_protocol(args.protocol)
    proto.assert_stage_allowed("e2")
    panel = load_panel(args.repo, path=args.panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    frame = collect_rows(rates, exposure, proto, args.partition, args.candidate)
    result = analyze(frame)
    result["bootstrap"] = cluster_bootstrap(
        frame, n_bootstrap=proto.n_bootstrap or 2000, level=proto.ci_level or 0.95, seed=proto.seed
    )
    md = Path(args.repo) / "assets" / "temporal" / f"temporal_robustness_{args.tag}.md"
    md.write_text(render_markdown(result, args.candidate, args.tag), encoding="utf-8")
    json_path = Path(args.repo) / "assets" / "temporal" / f"temporal_robustness_{args.tag}.json"
    json_path.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"[robustness] {args.tag} {args.candidate}: pooled {result['pooled_relative']:+.2%}, "
          f"unweighted {result['unweighted_relative']:+.2%}, "
          f"CI {result['bootstrap']['ci_low']:+.2%}..{result['bootstrap']['ci_high']:+.2%}")
    print(f"  -> {md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
