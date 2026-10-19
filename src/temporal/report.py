#!/usr/bin/env python3
"""Single report script for the temporal extension (plan §13).

Regenerates the consolidated report index and the per-partition data hashes, so a reader can see
which tables exist, what the outcome was, and that the development/validation/final slices are the
committed ones. No raw data is written; only hashes.

    python src/temporal/report.py
    python src/temporal/report.py --selfcheck
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal.panel import PANEL_REL, load_panel  # noqa: E402
from temporal.protocol import MONTH_COLUMN, REPO_ROOT, SERIES_KEYS, load_protocol  # noqa: E402

ASSETS = Path("assets") / "temporal"
REPORT_MD = Path("documents") / "extras" / "temporal" / "temporal_report_2025.md"
HASHES_JSON = ASSETS / "temporal_partition_hashes_2025.json"
OUTCOME_JSON = ASSETS / "temporal_outcome_2025.json"

STAGE_TABLES = {
    "E0 diagnostics": "temporal_e0_diagnostics_2025.md",
    "E1 development": "temporal_e1_development_2025.md",
    "E2 validation": "temporal_e2_validation_2025.md",
    "Global count models (2025)": "temporal_global_validation_2025.md",
    "Global count models (multi-year)": "temporal_global_validation_multiyear.md",
    "Robustness of the ensemble (2025)": "temporal_robustness_2025.md",
    "Robustness of the ensemble (multi-year)": "temporal_robustness_multiyear.md",
    "Metrics comparison (official vs all models)": "temporal_metrics_comparison.md",
    "Honest out-of-sample test (V6, 2022)": "temporal_honest_test.md",
    "Honest retro (V7 shrinkage, 2022)": "temporal_honest_test_v7.md",
    "Honest retro (V8 reliability rule, 2022)": "temporal_honest_test_v8.md",
}
DOCS = (
    "README.md",
    "temporal_protocol_v3_freeze.md",
    "temporal_outcomes_deviations.md",
    "temporal_results_2025.md",
    "temporal_multiyear_plan.md",
    "temporal_multiyear_results.md",
    "temporal_ensemble_verdict.md",
    "temporal_audit_a1_a6.md",
    "temporal_audit_summary.md",
    "temporal_addendum_01.md",
    "temporal_addendum_02.md",
    "temporal_addendum_03.md",
)


def partition_hash(panel, months) -> str:
    """sha256 of the canonical CSV of the panel rows whose month is in `months` (schema-sorted)."""
    subset = panel[panel[MONTH_COLUMN].isin(list(months))]
    columns = sorted(subset.columns)
    ordered = subset.sort_values([MONTH_COLUMN, *SERIES_KEYS], kind="stable")[columns]
    payload = ordered.to_csv(index=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def partition_hashes(panel, protocol) -> dict:
    return {
        "development": partition_hash(panel, protocol.dev_months),
        "validation": partition_hash(panel, protocol.val_months),
        "final": partition_hash(panel, protocol.final_months),
    }


def build_report(repo=REPO_ROOT, protocol=None) -> Path:
    protocol = protocol or load_protocol()
    panel = load_panel(repo)
    hashes = partition_hashes(panel, protocol)

    hashes_path = Path(repo) / HASHES_JSON
    hashes_path.parent.mkdir(parents=True, exist_ok=True)
    hashes_path.write_text(
        json.dumps({"panel": PANEL_REL.as_posix(), "partitions": hashes}, indent=2) + "\n",
        encoding="utf-8",
    )

    outcome = {}
    outcome_path = Path(repo) / OUTCOME_JSON
    if outcome_path.exists():
        outcome = json.loads(outcome_path.read_text(encoding="utf-8"))

    lines = [
        "# Temporal forecasting extension -- report index (2025)",
        "",
        "Single index for the `comparison-autoetl-arima` study (plan v3). "
        "Protocol: `config/temporal_protocol_v3.json` (frozen).",
        "",
        "## Outcome",
        "",
    ]
    if outcome:
        lines.append(
            f"**{outcome.get('outcome', '?')}** -- {outcome.get('meaning', '')} "
            f"(gate {outcome.get('gate', '?')})."
        )
    else:
        lines.append("_No outcome recorded yet._")
    lines += ["", "## Tables", ""]
    for label, filename in STAGE_TABLES.items():
        target = f"../../../assets/temporal/{filename}"
        exists = (Path(repo) / ASSETS / filename).exists()
        lines.append(f"- {label}: `{target}`" + ("" if exists else " _(missing)_"))
    lines += ["", "## Documents", ""]
    lines.append("- Study index: `documents/extras/temporal/README.md`")
    for filename in DOCS:
        if filename == "README.md":
            continue
        lines.append(f"- `documents/extras/temporal/{filename}`")
    lines += [
        "",
        "## Per-partition data hashes (sha256)",
        "",
        f"Panel: `{PANEL_REL.as_posix()}`. Development/validation/final slices are disjoint and sum "
        "to the reference months.",
        "",
        "| partition | months | sha256 |",
        "|---|---|---|",
    ]
    months_by_partition = {
        "development": protocol.dev_months,
        "validation": protocol.val_months,
        "final": protocol.final_months,
    }
    for name, digest in hashes.items():
        months = ", ".join(months_by_partition[name])
        lines.append(f"| {name} | {months} | `{digest}` |")
    lines += [
        "",
        "> **Final slice note.** The final slice (202512) was never *scored* by the temporal models,",
        "> but it *was read*: the 2025 seasonality scan (#179) used all twelve months, the E0",
        "> diagnostics load the full 2025 panel, and this report hashes the slice. It is therefore",
        "> **BURNED for any December hypothesis** (see `temporal_outcomes_deviations.md`, deviation 2).",
        "",
        "## Reproduce",
        "",
        "```bash",
        "pixi run temporal-e0      # diagnostics",
        "pixi run temporal-e1      # development main round",
        "pixi run temporal-e2      # validation + gate E1->E2",
        "pixi run temporal-report  # this index and the hashes",
        "```",
        "",
    ]

    report_path = Path(repo) / REPORT_MD
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def _selfcheck() -> None:
    from temporal.protocol import Protocol

    panel = pd.DataFrame(
        [
            {MONTH_COLUMN: month, "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging", "age_bucket": "40-49", "SEXO": "Feminino", "QT_BENEFICIARIO_ATIVO": 100, "claim_count": i}
            for i, month in enumerate((f"2025{m:02d}" for m in range(1, 13)))
        ]
    )
    proto = Protocol()
    hashes = partition_hashes(panel, proto)
    assert set(hashes) == {"development", "validation", "final"}
    assert all(len(h) == 64 for h in hashes.values())
    # the three partitions are disjoint, so their hashes differ
    assert len(set(hashes.values())) == 3
    print("report self-check OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Temporal extension report index (plan v3).")
    parser.add_argument("--selfcheck", action="store_true")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    args = parser.parse_args()
    if args.selfcheck:
        _selfcheck()
    else:
        path = build_report(args.repo)
        print(f"report -> {path}")
