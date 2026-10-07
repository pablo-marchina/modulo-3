#!/usr/bin/env python3
"""Identifier compatibility gate for Artifact 8 (#207).

Compares the public census plan key ``(CD_OPERADORA, CD_PLANO)`` against the re-extracted
partner network, and decides whether the network can support a plan/provider layer: unique
counts, the row match rate, the exposure-weighted match rate and the operator cardinality,
graded PASS/WARN/BLOCK against ``config/gates_v1.json``.

The report under ``assets/data_quality/`` holds counts only -- never a plan's provider names.

Usage
    pixi run network-gates
    python src/audit/identifier_compatibility.py --repo .
    python src/audit/identifier_compatibility.py --selfcheck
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
    GRADED_SCOPE,
    NETWORK_HOSPITALAR_REL,
    PLAN_KEYS,
    REPO_ROOT,
    assert_no_provider_names,
    census_plan_exposure,
    collect_provider_names,
    load_thresholds,
    normalise_code,
    read_network,
    threshold_verdict,
    write_combined_gate,
)


def _normalise_code(series):
    """Strip, drop a trailing ``.0`` and leading zeros, so ``0000111`` matches ``111``.

    Thin alias for `network_common.normalise_code`, the shared normalizer the provider allocation
    (#208) also uses, so the two can never drift.
    """
    return normalise_code(series)


def compatibility_metrics(census, network) -> dict:
    """Counts only. ``census`` is (CD_OPERADORA, CD_PLANO, exposure); ``network`` is the plan-grain export."""
    network_keys = network.loc[network["CD_PLANO"].notna(), list(PLAN_KEYS)].drop_duplicates()
    network_set = set(
        zip(_normalise_code(network_keys["CD_OPERADORA"]), _normalise_code(network_keys["CD_PLANO"]))
    )

    census = census.copy()
    census["_key"] = list(
        zip(_normalise_code(census["CD_OPERADORA"]), _normalise_code(census["CD_PLANO"]))
    )
    matched = census["_key"].isin(network_set)

    total_plans = int(len(census))
    matched_plans = int(matched.sum())
    total_exposure = float(census["exposure"].sum())
    matched_exposure = float(census.loc[matched, "exposure"].sum())

    census_operators = set(_normalise_code(census["CD_OPERADORA"]))
    network_operators = set(_normalise_code(network["CD_OPERADORA"]))
    plans_per_operator = census.groupby("CD_OPERADORA")["CD_PLANO"].nunique()

    return {
        "census_plans": total_plans,
        "network_plans": int(len(network_keys)),
        "matched_plans": matched_plans,
        "row_match_rate": (matched_plans / total_plans) if total_plans else 0.0,
        "exposure_weighted_match_rate": (matched_exposure / total_exposure) if total_exposure else 0.0,
        "census_total_exposure": total_exposure,
        "matched_exposure": matched_exposure,
        "census_operators": len(census_operators),
        "network_operators": len(network_operators),
        "operators_matched": len(census_operators & network_operators),
        "max_plans_per_operator": int(plans_per_operator.max()) if len(plans_per_operator) else 0,
    }


def evaluate(metrics: dict, thresholds: dict) -> tuple[str, str]:
    """Grade on the exposure-weighted match: the figure that matters for potential.

    The row match rate and the operator cardinality are reported as context; a plan carrying no
    census exposure is not what the provider layer allocates against.
    """
    config = thresholds["identifier_compatibility"]
    verdict = threshold_verdict(
        metrics["exposure_weighted_match_rate"],
        config["pass_min_exposure_weighted_match"],
        config["warn_min_exposure_weighted_match"],
    )
    reason = (
        f"{metrics['matched_plans']} of {metrics['census_plans']} census plans matched the network "
        f"({metrics['row_match_rate']:.1%} of plans, "
        f"{metrics['exposure_weighted_match_rate']:.1%} of exposure); "
        f"{metrics['census_operators']} census vs {metrics['network_operators']} network operators"
    )
    return verdict, reason


def render_report(metrics: dict, verdict: str, reason: str, version: str, month: str) -> str:
    return (
        f"# Identifier compatibility gate -- {month} (issue #207)\n\n"
        f"Thresholds: `config/gates_v2.json` ({version}).\n\n"
        f"- Graded scope: {GRADED_SCOPE}.\n"
        f"- Classification: {CLASSIFICATION_NOTE}\n"
        f"- Verdict: **{verdict}** -- {reason}\n"
        f"- Census plans: {metrics['census_plans']:,} ({metrics['census_operators']:,} operators)\n"
        f"- Network plans: {metrics['network_plans']:,} ({metrics['network_operators']:,} operators)\n"
        f"- Matched plans: {metrics['matched_plans']:,}\n"
        f"- Row match rate: {metrics['row_match_rate']:.4f}\n"
        f"- Exposure-weighted match rate: {metrics['exposure_weighted_match_rate']:.4f}\n"
        f"- Max plans per census operator: {metrics['max_plans_per_operator']:,}\n"
    )


def _selfcheck() -> None:
    import pandas as pd

    census = pd.DataFrame(
        [
            {"CD_OPERADORA": "0001", "CD_PLANO": "111", "exposure": 100.0},
            {"CD_OPERADORA": "0001", "CD_PLANO": "222", "exposure": 50.0},
            {"CD_OPERADORA": "0002", "CD_PLANO": "333", "exposure": 40.0},
        ]
    )
    network = pd.DataFrame(
        [
            {"CD_OPERADORA": "0001", "CD_PLANO": "111"},
            {"CD_OPERADORA": "0001", "CD_PLANO": "222"},
        ]
    )
    metrics = compatibility_metrics(census, network)
    assert metrics["census_plans"] == 3
    assert metrics["network_plans"] == 2
    assert metrics["matched_plans"] == 2
    assert abs(metrics["row_match_rate"] - 2 / 3) < 1e-9
    assert abs(metrics["exposure_weighted_match_rate"] - 150 / 190) < 1e-9

    thresholds = {
        "identifier_compatibility": {
            "pass_min_exposure_weighted_match": 0.8,
            "warn_min_exposure_weighted_match": 0.6,
        }
    }
    verdict, reason = evaluate(metrics, thresholds)
    assert verdict == "WARN", verdict
    print("identifier_compatibility self-check OK")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Identifier compatibility gate (#207).")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0

    repo = args.repo.resolve()
    thresholds = load_thresholds(repo)
    month = thresholds.get("reference_month", "202507")
    network = read_network(repo / NETWORK_HOSPITALAR_REL)
    census = census_plan_exposure(repo, month)
    metrics = compatibility_metrics(census, network)
    verdict, reason = evaluate(metrics, thresholds)

    payload = {
        "gate": "identifier_compatibility",
        "version": thresholds.get("version"),
        "reference_month": month,
        "graded_scope": GRADED_SCOPE,
        "classification": CLASSIFICATION_NOTE,
        "verdict": verdict,
        "reason": reason,
        **metrics,
        "thresholds": thresholds["identifier_compatibility"],
    }
    provider_names = collect_provider_names(network)
    directory = repo / DATA_QUALITY_DIR
    directory.mkdir(parents=True, exist_ok=True)
    report = render_report(metrics, verdict, reason, thresholds.get("version", "?"), month)
    assert_no_provider_names(report, provider_names)
    (directory / f"identifier_compatibility_{month}.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    (directory / f"identifier_compatibility_{month}.md").write_text(report, encoding="utf-8")
    combined = write_combined_gate(repo, month)
    print(f"[identifier_compatibility] {verdict}: {reason}")
    print(f"  reports -> {directory} (combined: {combined.name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
