#!/usr/bin/env python3
"""Clean-final evaluation harness for the temporal candidates (mode-B substitution).

The retrospective `honest_test.py` scores 2018-2022 by expanding origin on every earlier month of
whatever panel it is given. That is wrong for the reserved clean final: a 2026-only panel has no
history, and a 2023-2026 panel would let the December factor read 2025-12, which is BURNED
(`temporal_audit_a1_a6.md` A.1; Addendum 05). This harness makes the final path executable and safe
by construction:

- it reads the **locked** final months from `assets/temporal/temporal_final_lock.json` and refuses to
  run if the panel's final-month rows do not hash to the lock (so scoring can only happen once, on
  the same slice that was locked);
- it takes an **explicit allowed-history window** (`--history-start`, `--history-end`) and always
  removes ``BURNED_MONTHS`` (and any extra ``--exclude-months``) from every training window, so the
  December factor for 2026 uses 2023-2024 only;
- it fails with a clear message when no final window can be scored, or when a locked final month is
  missing from the panel or lacks the minimum history, instead of returning an empty frame that
  would crash `robustness.analyze`.

    pixi run temporal-final-eval --panel data/interim/panel_2023_2026/modeling_panel_v2_2023_2026.csv \
        --history-start 202301 --history-end 202611 --exclude-months 202512
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal import final_lock, hybrids, robustness  # noqa: E402
from temporal.honest_test import error_metrics  # noqa: E402
from temporal.models import benchmark_forecast  # noqa: E402
from temporal.panel import build_series_panel, load_panel, series_matrix  # noqa: E402
from temporal.protocol import EXPOSURE_COLUMN, REPO_ROOT, TARGET_COLUMN  # noqa: E402
from temporal.seasonal_ets import ALPHA, LAMBDA, forecast as seasonal_forecast  # noqa: E402

# Months whose slice was read while the study was being designed and that must never enter a
# training window again (2025 December, audit A.1). Excluded by construction, not by the caller.
BURNED_MONTHS = ("202512",)
DEFAULT_PANEL = "data/interim/panel_2023_2026/modeling_panel_v2_2023_2026.csv"
LOCK_REL = Path("assets") / "temporal" / "temporal_final_lock.json"
# V6 no shrinkage, V7 fixed 0.5, V8 the reliability rule (lam=None).
CANDIDATE_LAMBDA = {"V6": 1.0, "V7": 0.5, "V8": None}


class FinalEvalError(RuntimeError):
    """The clean final cannot be scored as configured; the caller reports it and stops."""


def candidate_lambdas(candidates) -> list[tuple[str, float | None]]:
    out = []
    for name in candidates:
        if name not in CANDIDATE_LAMBDA:
            raise FinalEvalError(f"unknown candidate {name!r}; expected one of {sorted(CANDIDATE_LAMBDA)}")
        out.append((name, CANDIDATE_LAMBDA[name]))
    return out


def allowed_history(
    months, target: str, history_start: str, history_end: str | None, exclude: set[str]
) -> list[str]:
    """The months a final target may train on: inside the window, before the target, never excluded.

    `exclude` already holds the burned months and the locked final months themselves, so a final
    month never trains on another final month nor on a burned slice.
    """
    out = []
    for month in months:
        if month >= target or month < history_start:
            continue
        if history_end is not None and month > history_end:
            continue
        if month in exclude:
            continue
        out.append(month)
    return out


def _window_frame(index, weight, actual, base, cand, target: str, origin: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "series": ["|".join(map(str, key)) for key in index],
            "weight": weight.reindex(index).fillna(0.0).to_numpy(dtype=float),
            "actual": actual,
            "base": base,
            "cand": cand,
            "err_base": np.abs(actual - base),
            "err_cand": np.abs(actual - cand),
            "service": [key[1] for key in index],
            "calendar": target[-2:],
            "window": target,
            "origin": origin,
        }
    )


def _candidate_summary(data: pd.DataFrame, pooled: dict, boot: dict) -> dict:
    window_rows = list(data.groupby("window", observed=True))
    windows_total = len(window_rows)
    improved_weighted = sum(1 for _, group in window_rows if robustness._relative(group) > 0)
    improved_unweighted = sum(1 for _, group in window_rows if robustness._unweighted_relative(group) > 0)
    return {
        "relative_improvement": pooled["pooled_relative"],
        "unweighted_relative": pooled["unweighted_relative"],
        "ci_low": boot["ci_low"],
        "ci_high": boot["ci_high"],
        "win_rate_weighted": improved_weighted / windows_total if windows_total else float("nan"),
        "win_rate_unweighted": improved_unweighted / windows_total if windows_total else float("nan"),
        "concentration": pooled["gain_concentration_top5"],
        "windows_improved": improved_weighted,
        "windows_total": windows_total,
        "sign": 1 if pooled["pooled_relative"] > 0 else -1,
        "pooled_wmae": error_metrics(data["actual"], data["base"], data["weight"])["wmae"],
        "candidate_wmae": error_metrics(data["actual"], data["cand"], data["weight"])["wmae"],
    }


def run(
    panel_path,
    final_months,
    *,
    history_start: str,
    history_end: str | None = None,
    exclude_months=BURNED_MONTHS,
    candidates=("V6", "V7", "V8"),
    min_history: int = 12,
    alpha: float = ALPHA,
    n_bootstrap: int = 2000,
    verify_lock: bool = True,
    lock: dict | None = None,
) -> dict:
    """Score the locked final months with an explicit, burned-month-free history window."""
    final_months = sorted(str(month) for month in final_months)
    if not final_months:
        raise FinalEvalError("no locked final months were given")
    panel = load_panel(path=panel_path)
    if verify_lock:
        if lock is None:
            raise FinalEvalError("verify_lock is on but no lock was provided")
        digest = final_lock.final_hash(panel, final_months)
        expected = lock.get("sha256")
        if digest != expected:
            raise FinalEvalError(
                f"panel final rows hash {digest} does not match the lock {expected}; the final slice "
                "changed since it was locked, so it must not be scored"
            )
    long = hybrids._long(panel)
    series = build_series_panel(panel)
    rates = series_matrix(series, TARGET_COLUMN)
    exposure = series_matrix(series, EXPOSURE_COLUMN)
    months = sorted(rates.columns)
    lambdas = candidate_lambdas(candidates)

    final_set = set(final_months)
    exclude = set(exclude_months) | final_set

    missing = [target for target in final_months if target not in rates.columns]
    if missing:
        raise FinalEvalError(
            f"locked final month(s) {missing} are not present in {panel_path}"
        )

    frames: dict[str, list[pd.DataFrame]] = {name: [] for name, _ in lambdas}
    windows: dict[str, dict] = {}
    for target in final_months:
        train = allowed_history(months, target, history_start, history_end, exclude)
        if len(train) < min_history:
            raise FinalEvalError(
                f"locked final {target} has {len(train)} usable history month(s) in "
                f"[{history_start}, {history_end or target}] after excluding "
                f"{sorted(set(exclude) - final_set)}; need at least {min_history}"
            )
        tr = rates[train]
        te = exposure.reindex_like(rates)[train]
        actual = rates[target]
        weight = exposure[train[-1]].astype(float)  # exposure at the origin (last allowed month)
        base = benchmark_forecast(tr, te).reindex(actual.index).fillna(0.0)
        base_i = base.to_numpy(dtype=float)
        actual_i = actual.to_numpy(dtype=float)
        windows[target] = {"history": [train[0], train[-1]], "n_history": len(train), "origin": train[-1]}
        for name, lam in lambdas:
            cand = seasonal_forecast(
                tr, te, long[long["ym"].isin(train)], actual.index, target, alpha=alpha, lam=lam
            )
            cand_i = cand.reindex(actual.index).fillna(0.0).to_numpy(dtype=float)
            frames[name].append(_window_frame(actual.index, weight, actual_i, base_i, cand_i, target, train[-1]))

    summaries = {}
    for name, _ in lambdas:
        if not frames[name]:
            raise FinalEvalError(f"no final window was scored for {name}")
        data = pd.concat(frames[name], ignore_index=True)
        pooled = robustness.analyze(data)
        boot = robustness.cluster_bootstrap(data, n_bootstrap=n_bootstrap, seed=42)
        summary = _candidate_summary(data, pooled, boot)
        summary["by_window"] = pooled["by_window"]
        summaries[name] = summary

    return {
        "final_months": final_months,
        "history_start": history_start,
        "history_end": history_end,
        "excluded": sorted(exclude),
        "min_history": min_history,
        "windows": windows,
        "candidates": summaries,
    }


def adopt_payload(result: dict, observed: list[dict] | None = None) -> dict:
    """The `adopt.py` input shape: observed windows (optional) plus the final result per candidate."""
    final = []
    for candidate, summary in result["candidates"].items():
        final.append(
            {
                "candidate": candidate,
                "relative_improvement": summary["relative_improvement"],
                "ci_low": summary["ci_low"],
                "ci_high": summary["ci_high"],
                "win_rate_weighted": summary["win_rate_weighted"],
                "win_rate_unweighted": summary["win_rate_unweighted"],
                "concentration": summary["concentration"],
                "windows_improved": summary["windows_improved"],
                "windows_total": summary["windows_total"],
                "sign": summary["sign"],
            }
        )
    return {"observed": observed or [], "final": final, "detail": result}


def render_markdown(result: dict, tag: str) -> str:
    def pct(value):
        return "n/a" if value is None or not np.isfinite(value) else f"{value:+.2%}"

    lines = [
        f"# Temporal extension -- clean-final evaluation ({tag})",
        "",
        f"Final months: {', '.join(result['final_months'])}; history window "
        f"[{result['history_start']}, {result['history_end'] or 'target'}] with "
        f"{', '.join(result['excluded'])} excluded.",
        "",
        "| candidate | pooled WMAE change | unweighted | CI 95% | windows improved | concentration |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for candidate, summary in result["candidates"].items():
        ci = f"{pct(summary['ci_low'])} .. {pct(summary['ci_high'])}"
        lines.append(
            f"| {candidate} | {pct(summary['relative_improvement'])} | {pct(summary['unweighted_relative'])} | "
            f"{ci} | {summary['windows_improved']}/{summary['windows_total']} | {summary['concentration']:.2f} |"
        )
    lines += ["", "## Windows", "", "| window | history | n months |", "|---|---|---:|"]
    for target, info in result["windows"].items():
        lines.append(f"| {target} | {info['history'][0]}..{info['history'][1]} | {info['n_history']} |")
    lines.append("")
    return "\n".join(lines)


def _selfcheck() -> None:
    import tempfile

    rows = []
    for year in (2023, 2024, 2025, 2026):
        for month in range(1, 13):
            for service in ("breast_imaging", "biopsy_diagnostic"):
                # December jumps in 2025 only, so a contaminated factor would be visible.
                rate = 10.0 * (0.7 if month == 12 else 1.0)
                if year == 2025 and month == 12:
                    rate = 1000.0
                rows.append(
                    {
                        "reference_month": f"{year}{month:02d}",
                        "CD_MUNICIPIO_BENEFICIARIO": "110001",
                        "SG_UF_BENEFICIARIO": "AC",
                        "category": service,
                        "age_bucket": "40-49",
                        "SEXO": "Feminino",
                        EXPOSURE_COLUMN: 1000.0,
                        "claim_count": rate,
                        TARGET_COLUMN: rate,
                    }
                )
    panel = pd.DataFrame(rows)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "panel.csv"
        panel.to_csv(path, index=False)
        lock = {"months": ["202606"], "sha256": final_lock.final_hash(panel, ["202606"])}
        result = run(
            path,
            lock["months"],
            history_start="202301",
            history_end="202605",
            verify_lock=True,
            lock=lock,
        )
        assert result["candidates"]["V6"]["windows_total"] == 1
        # 202512 is excluded, so the December prior years are 2023 and 2024 only.
        assert result["excluded"].count("202512") == 1
    print("final_eval self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Clean-final evaluation of the temporal candidates.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--panel", type=Path, default=DEFAULT_PANEL)
    parser.add_argument("--lock", type=Path, default=LOCK_REL)
    parser.add_argument("--history-start", required=False, help="first month allowed in training, YYYYMM")
    parser.add_argument("--history-end", default=None, help="last month allowed in training, YYYYMM")
    parser.add_argument(
        "--exclude-months",
        default="",
        help=f"extra months to keep out of training (comma-separated); BURNED {BURNED_MONTHS} always excluded",
    )
    parser.add_argument("--candidates", default="V6,V7,V8")
    parser.add_argument("--min-history", type=int, default=12)
    parser.add_argument("--observed", type=Path, default=None, help="optional observed-windows JSON for adopt")
    parser.add_argument("--tag", default="final")
    parser.add_argument("--no-verify-lock", action="store_true")
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0
    if not args.history_start:
        parser.error("--history-start is required (or --selfcheck)")

    repo = Path(args.repo).resolve()
    lock_path = (repo / args.lock) if not args.lock.is_absolute() else args.lock
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    candidates = tuple(name.strip() for name in args.candidates.split(",") if name.strip())
    extra = tuple(month.strip() for month in args.exclude_months.split(",") if month.strip())
    panel_path = (repo / args.panel) if not args.panel.is_absolute() else args.panel

    try:
        result = run(
            panel_path,
            lock["months"],
            history_start=args.history_start,
            history_end=args.history_end,
            exclude_months=tuple(BURNED_MONTHS) + extra,
            candidates=candidates,
            min_history=args.min_history,
            verify_lock=not args.no_verify_lock,
            lock=lock,
        )
    except FinalEvalError as exc:
        print(f"[FINAL-EVAL BLOCK] {exc}", file=sys.stderr)
        return 2

    observed = []
    if args.observed is not None:
        observed = json.loads(Path(args.observed).read_text(encoding="utf-8")).get("observed", [])
    payload = adopt_payload(result, observed)
    out_dir = repo / "assets" / "temporal"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"temporal_final_eval_{args.tag}.json").write_text(
        json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8"
    )
    md = out_dir / f"temporal_final_eval_{args.tag}.md"
    md.write_text(render_markdown(result, args.tag), encoding="utf-8")
    for candidate, summary in result["candidates"].items():
        print(
            f"[final-eval] {candidate}: pooled {summary['relative_improvement']:+.2%}, "
            f"unweighted {summary['unweighted_relative']:+.2%}, "
            f"CI [{summary['ci_low']:+.2%},{summary['ci_high']:+.2%}], "
            f"windows {summary['windows_improved']}/{summary['windows_total']}"
        )
    print(f"-> {md}")
    return 0


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
