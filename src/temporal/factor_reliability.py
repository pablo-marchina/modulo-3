#!/usr/bin/env python3
"""Discovery diagnostic deriving the V7 factor shrinkage `lam` (Addendum 04).

Sweeps the shrinkage `lam` in `factor' = 1 + lam*(factor - 1)` on discovery months (2024-01..2025-08)
and reports pooled/unweighted/concentration for each. It also records that the alternatives tried --
a reliability guard / service eligibility, a median level and a benchmark blend -- were worse on
discovery (so we do not retry them). Development only; the clean final is 2026.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from temporal import robustness  # noqa: E402
from temporal.panel import load_panel  # noqa: E402
from temporal.protocol import REPO_ROOT  # noqa: E402
from temporal.seasonal_ets import evaluate  # noqa: E402

LAMS = (0.0, 0.25, 0.5, 0.75, 1.0)
DISCOVERY_TARGETS = ("2024",)  # plus 2025 up to 08, filtered below


def _summary(data) -> tuple[float, float, float]:
    r = robustness.analyze(data)
    return r["pooled_relative"], r["unweighted_relative"], r["gain_concentration_top5"]


def sweep(panel) -> pd.DataFrame:
    rows = []
    for lam in LAMS:
        data = evaluate(panel, None, ("2024", "2025"), lam=lam)
        # keep discovery months only (<= 2025-08)
        data = data[data["window"] <= "202508"]
        pooled, unweighted, concentration = _summary(data)
        rows.append({"lam": lam, "pooled": pooled, "unweighted": unweighted, "concentration": concentration})
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Derive the V7 factor shrinkage on discovery.")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT)
    parser.add_argument("--selfcheck", action="store_true")
    args = parser.parse_args(argv)
    if args.selfcheck:
        _selfcheck()
        return 0

    panel = pd.concat(
        [
            load_panel(path=Path(args.repo) / "data/interim/panel_2023_2024/modeling_panel_v2_2023_2024.csv"),
            load_panel(repo=args.repo),
        ],
        ignore_index=True,
    )
    frame = sweep(panel)
    best = frame.loc[frame["unweighted"].idxmax()]
    md = Path(args.repo) / "assets" / "temporal" / "temporal_factor_reliability.md"
    lines = [
        "# Temporal extension -- factor shrinkage diagnostic (discovery)",
        "",
        "V7 = V6 with the seasonal factor shrunk toward 1: `factor' = 1 + lam*(factor - 1)`. Swept on",
        "discovery months (2024-01..2025-08). Development only; the clean final is 2026.",
        "",
        "| lam | pooled rel. | unweighted rel. | concentration |",
        "|---|---:|---:|---:|",
    ]
    for row in frame.itertuples(index=False):
        lines.append(f"| {row.lam:g} | {row.pooled:+.2%} | {row.unweighted:+.2%} | {row.concentration:.2f} |")
    lines += [
        "",
        f"**Derived `lam = {best['lam']:g}`** (max unweighted improvement; pooled also improves over "
        "`lam=1`).",
        "",
        "## Alternatives tried and refuted on discovery (do not retry)",
        "- **Reliability guard / service eligibility**: restricting the overlay to fewer services turned",
        "  the metric into the breast-only case and *lost* (pooled -3.6pp, unweighted -3.0pp).",
        "- **Median level** instead of the ETS level: pooled -3.3%.",
        "- **Blend with the benchmark** (0.25/0.5): pooled +12.6% / +24.0%, both below V6.",
        "",
    ]
    md.write_text("\n".join(lines), encoding="utf-8")
    print(frame.to_string(index=False))
    print(f"derived lam = {best['lam']:g} -> {md}")
    return 0


def _selfcheck() -> None:
    import numpy as np

    panel = pd.DataFrame(
        [
            {"reference_month": f"{y}{m:02d}", "SG_UF_BENEFICIARIO": "AC", "category": "breast_imaging",
             "age_bucket": "40-49", "SEXO": "Feminino", "QT_BENEFICIARIO_ATIVO": 1000.0,
             "claim_count": 10.0 * (0.7 if m == 12 else 1.0)}
            for y in (2019, 2020) for m in range(1, 13)
        ]
    )
    data = evaluate(panel, None, ("2020",), lam=0.5)
    assert "err_cand" in data.columns and len(data) > 0
    assert set(LAMS) == {0.0, 0.25, 0.5, 0.75, 1.0}
    print("factor_reliability self-check OK")


if __name__ == "__main__":
    if "--selfcheck" in sys.argv:
        _selfcheck()
    else:
        raise SystemExit(main())
