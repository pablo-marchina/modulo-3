#!/usr/bin/env python3
"""Network semantics gate for Artifact 8 (#207).

Reads the re-extracted partner network and checks whether it is internally usable: how many
providers each plan carries, whether a plan's provider shares sum to its universe in a
municipality, and whether a provider repeats with conflicting shares across the plan's rows.
Graded PASS/WARN/BLOCK against ``config/gates_v1.json``.

The report under ``assets/data_quality/`` holds counts only -- never a plan's provider names.

Usage
    pixi run network-gates
    python src/audit/network_semantics.py --repo .
    python src/audit/network_semantics.py --selfcheck
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from network_common import (  # noqa: E402
    CLASSIFICATION_NOTE,
    DATA_QUALITY_DIR,
    NETWORK_HOSPITALAR_REL,
    GRADED_SCOPE,
    PLAN_KEYS,
    REPO_ROOT,
    assert_no_provider_names,
    collect_provider_names,
    load_thresholds,
    read_network,
    write_combined_gate,
)

CELL_KEYS = ["CD_OPERADORA", "CD_PLANO", "CD_MUNICIPIO"]


def plan_semantics(network, share_sum_tolerance: float) -> dict:
    """Counts only. Shares are normalised to fractions so a cell sums to ~1."""
    network = network.loc[network["CD_PLANO"].notna()].copy()
    network["_share"] = network["MARKET_SHARE_PCT_RAW"].astype(float) / 100.0

    providers_per_plan = network.groupby(list(PLAN_KEYS))["CD_CNES"].nunique()

    # A provider repeats within a plan cell (the export duplicates every plan row); collapse it
    # to one share before summing, or the provider would be counted as many times as it repeats.
    provider_key = [*CELL_KEYS, "CD_CNES"]
    provider_nunique = network.groupby(provider_key)["_share"].nunique()
    dedup = network.drop_duplicates(subset=provider_key, keep="first")
    cell_sum = dedup.groupby(CELL_KEYS)["_share"].sum()
    n_cells = int(len(cell_sum))

    # A cell whose providers claim more than the whole (sum > 1) is over-allocated: a genuine
    # conflict. A sum below 1 is an incompletely declared universe (providers out of scope), which
    # the next card handles by flagging the out-of-scope share -- it is reported, not failed.
    n_over = int((cell_sum > 1.0 + share_sum_tolerance).sum())
    n_zero = int((cell_sum <= share_sum_tolerance).sum())
    n_full = int(((cell_sum - 1.0).abs() <= share_sum_tolerance).sum())
    # A cell is "declared" when its summed share clears the same tolerance `zero_share_cells` is
    # measured against, so the two counts partition the cells exactly (declared + zero == cells).
    # The export is only useful for the provider layer where a plan's providers are declared.
    n_declared = int((cell_sum > share_sum_tolerance).sum())

    # A provider that repeats inside one plan cell with more than one share is a conflict.
    n_duplicate_keys = int(len(provider_nunique))
    n_duplicate_conflict = int((provider_nunique > 1).sum())

    return {
        "plans": int(len(providers_per_plan)),
        "cells": n_cells,
        "providers_per_plan_min": int(providers_per_plan.min()) if len(providers_per_plan) else 0,
        "providers_per_plan_max": int(providers_per_plan.max()) if len(providers_per_plan) else 0,
        "providers_per_plan_mean": float(providers_per_plan.mean()) if len(providers_per_plan) else 0.0,
        "share_sum_min": float(cell_sum.min()) if n_cells else 0.0,
        "share_sum_median": float(cell_sum.median()) if n_cells else 0.0,
        "share_sum_max": float(cell_sum.max()) if n_cells else 0.0,
        "over_allocated_cells": n_over,
        "conflict_cells": n_over,
        "conflict_cell_share": (n_over / n_cells) if n_cells else 0.0,
        "zero_share_cells": n_zero,
        "full_share_cells": n_full,
        "declared_share_cells": n_declared,
        "declared_share_cell_share": (n_declared / n_cells) if n_cells else 0.0,
        "duplicate_conflict_keys": n_duplicate_conflict,
        "duplicate_conflict_share": (n_duplicate_conflict / n_duplicate_keys) if n_duplicate_keys else 0.0,
    }


def evaluate(metrics: dict, thresholds: dict) -> tuple[str, str]:
    """Grade declared-share coverage (higher is better) and the two conflict rates (lower is better).

    The declared-share criterion is what stops a near-empty network from passing on the technicality
    of having no over-allocated cell: if most plan cells declare no provider share at all, the file
    cannot support the provider layer even though nothing is over-allocated.
    """
    config = thresholds["network_semantics"]
    declared = metrics["declared_share_cell_share"]
    conflict = metrics["conflict_cell_share"]
    duplicate = metrics["duplicate_conflict_share"]

    def grade_max(value, pass_max, warn_max):
        if value <= pass_max:
            return "PASS"
        if value <= warn_max:
            return "WARN"
        return "BLOCK"

    def grade_min(value, pass_min, warn_min):
        if value >= pass_min:
            return "PASS"
        if value >= warn_min:
            return "WARN"
        return "BLOCK"

    verdicts = (
        grade_min(declared, config["pass_min_declared_share_cell_share"],
                  config["warn_min_declared_share_cell_share"]),
        grade_max(conflict, config["pass_max_conflict_cell_share"],
                  config["warn_max_conflict_cell_share"]),
        grade_max(duplicate, config["pass_max_duplicate_conflict_share"],
                  config["warn_max_duplicate_conflict_share"]),
    )
    verdict = "BLOCK" if "BLOCK" in verdicts else ("WARN" if "WARN" in verdicts else "PASS")
    reason = (
        f"{metrics['plans']} plans, provider counts {metrics['providers_per_plan_min']}-"
        f"{metrics['providers_per_plan_max']}; {metrics['declared_share_cells']} of {metrics['cells']} "
        f"plan cells declare a provider share ({metrics['declared_share_cell_share']:.1%}); "
        f"{metrics['over_allocated_cells']} cells claim more than the whole "
        f"({metrics['conflict_cell_share']:.1%}); {metrics['duplicate_conflict_keys']} repeating "
        f"provider key(s) carry conflicting shares"
    )
    return verdict, reason


def render_report(metrics: dict, verdict: str, reason: str, version: str, month: str) -> str:
    return (
        f"# Network semantics gate -- {month} (issue #207)\n\n"
        f"Thresholds: `config/gates_v2.json` ({version}).\n\n"
        f"- Graded scope: {GRADED_SCOPE}.\n"
        f"- Classification: {CLASSIFICATION_NOTE}\n"
        f"- Verdict: **{verdict}** -- {reason}\n"
        f"- Plans: {metrics['plans']:,}\n"
        f"- Plan cells (operator x plan x municipality): {metrics['cells']:,}\n"
        f"- Providers per plan: min {metrics['providers_per_plan_min']:,}, "
        f"mean {metrics['providers_per_plan_mean']:.2f}, max {metrics['providers_per_plan_max']:,}\n"
        f"- Share-sum per cell: min {metrics['share_sum_min']:.4f}, median "
        f"{metrics['share_sum_median']:.4f}, max {metrics['share_sum_max']:.4f}\n"
        f"- Cells declaring a provider share: {metrics['declared_share_cells']:,} "
        f"({metrics['declared_share_cell_share']:.4f}); zero-share: {metrics['zero_share_cells']:,}\n"
        f"- Cells summing to the whole: {metrics['full_share_cells']:,}\n"
        f"- Over-allocated cells (conflicts): {metrics['over_allocated_cells']:,} "
        f"({metrics['conflict_cell_share']:.4f})\n"
        f"- Repeating provider keys with conflicting shares: {metrics['duplicate_conflict_keys']:,} "
        f"({metrics['duplicate_conflict_share']:.4f})\n"
    )


def _selfcheck() -> None:
    import pandas as pd

    network = pd.DataFrame(
        [
            # plan A cell sums to 1.0 -> full
            {"CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 60.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "111", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 40.0},
            # plan B cell under-declared (0.7) -> informational, not a conflict
            {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 50.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 20.0},
            # plan C cell over-allocated (1.3) -> conflict
            {"CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 80.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "333", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 50.0},
            # plan B provider repeats with a different share -> duplicate conflict
            {"CD_OPERADORA": "0001", "CD_PLANO": "222", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 25.0},
            # plan D cell declares no provider share at all (all zeros) -> undeclared
            {"CD_OPERADORA": "0001", "CD_PLANO": "444", "CD_MUNICIPIO": "110001", "CD_CNES": "1", "MARKET_SHARE_PCT_RAW": 0.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "444", "CD_MUNICIPIO": "110001", "CD_CNES": "2", "MARKET_SHARE_PCT_RAW": 0.0},
        ]
    )
    metrics = plan_semantics(network, share_sum_tolerance=0.01)
    assert metrics["plans"] == 4
    assert metrics["cells"] == 4
    assert metrics["over_allocated_cells"] == 1
    assert metrics["full_share_cells"] == 1
    assert metrics["declared_share_cells"] == 3
    assert abs(metrics["declared_share_cell_share"] - 0.75) < 1e-9
    # The two counts partition the cells: no cell is both declared and zero-share.
    assert metrics["declared_share_cells"] + metrics["zero_share_cells"] == metrics["cells"]
    assert metrics["duplicate_conflict_keys"] == 1

    thresholds = {
        "network_semantics": {
            "share_sum_tolerance": 0.01,
            "pass_min_declared_share_cell_share": 0.5,
            "warn_min_declared_share_cell_share": 0.05,
            "pass_max_conflict_cell_share": 0.0,
            "warn_max_conflict_cell_share": 0.05,
            "pass_max_duplicate_conflict_share": 0.0,
            "warn_max_duplicate_conflict_share": 0.05,
        }
    }
    verdict, reason = evaluate(metrics, thresholds)
    assert verdict == "BLOCK", verdict
    print("network_semantics self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Network semantics gate (#207).")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0

    repo = args.repo.resolve()
    thresholds = load_thresholds(repo)
    month = thresholds.get("reference_month", "202507")
    tolerance = thresholds["network_semantics"]["share_sum_tolerance"]
    network = read_network(repo / NETWORK_HOSPITALAR_REL)
    metrics = plan_semantics(network, tolerance)
    verdict, reason = evaluate(metrics, thresholds)

    payload = {
        "gate": "network_semantics",
        "version": thresholds.get("version"),
        "reference_month": month,
        "graded_scope": GRADED_SCOPE,
        "classification": CLASSIFICATION_NOTE,
        "verdict": verdict,
        "reason": reason,
        **metrics,
        "thresholds": thresholds["network_semantics"],
    }
    provider_names = collect_provider_names(network)
    directory = repo / DATA_QUALITY_DIR
    directory.mkdir(parents=True, exist_ok=True)
    report = render_report(metrics, verdict, reason, thresholds.get("version", "?"), month)
    assert_no_provider_names(report, provider_names)
    (directory / f"network_semantics_{month}.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    (directory / f"network_semantics_{month}.md").write_text(report, encoding="utf-8")
    combined = write_combined_gate(repo, month)
    print(f"[network_semantics] {verdict}: {reason}")
    print(f"  reports -> {directory} (combined: {combined.name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
