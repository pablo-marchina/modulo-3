#!/usr/bin/env python3
"""Validate the committed Artifact 7 explainability package.

This script is intentionally data-free: it checks that the three committed views
(impurity importance, grouped permutation importance, and cross-family ablation)
agree with the frozen review table. It does not recompute model importance from raw
inputs; that remains the notebook's job during the clean release run.
"""
from __future__ import annotations

import argparse
from io import StringIO
from pathlib import Path

import pandas as pd

EXPECTED_ATTRIBUTES = ["category", "SEXO", "age_bucket", "SG_UF_BENEFICIARIO"]
EXPECTED_OUT_OF_SAMPLE_ORDER = ["category", "SEXO", "age_bucket", "SG_UF_BENEFICIARIO"]


def read_md_table(path: Path) -> pd.DataFrame:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip().startswith("|")]
    if len(lines) < 3:
        raise ValueError(f"no Markdown table found in {path}")
    # Drop the separator row before parsing.
    payload = "\n".join([lines[0], *lines[2:]])
    df = pd.read_csv(StringIO(payload), sep="|", skipinitialspace=True)
    df = df.dropna(axis=1, how="all")
    df.columns = [str(c).strip() for c in df.columns]
    for col in df.columns:
        df[col] = df[col].map(lambda value: value.strip() if isinstance(value, str) else value)
    return df


def validate(results_dir: Path) -> None:
    importance = read_md_table(results_dir / "feature_importance.md")
    ablation = read_md_table(results_dir / "feature_ablation_summary.md")
    review = read_md_table(results_dir / "explainability_feature_review.md")

    attrs = review["attribute"].tolist()
    if attrs != EXPECTED_ATTRIBUTES:
        raise AssertionError(f"unexpected review attribute order: {attrs}")

    impurity = dict(zip(importance["attribute"], pd.to_numeric(importance["impurity_rank"])))
    permutation = dict(zip(importance["attribute"], pd.to_numeric(importance["permutation_rank"])))

    for _, row in review.iterrows():
        attr = row["attribute"]
        if int(float(row["impurity_rank"])) != int(impurity[attr]):
            raise AssertionError(f"{attr}: impurity rank drift")
        if int(float(row["permutation_rank"])) != int(permutation[attr]):
            raise AssertionError(f"{attr}: permutation rank drift")

    # Derive cross-family ablation ranks from mean MAE degradation for each model.
    ablation["delta_mae_mean"] = pd.to_numeric(ablation["delta_mae_mean"])
    derived = {}
    for model, group in ablation.groupby("model"):
        ranked = group.sort_values("delta_mae_mean", ascending=False)["dropped_group"].tolist()
        derived[model] = {name: rank + 1 for rank, name in enumerate(ranked)}

    for _, row in review.iterrows():
        attr = row["attribute"]
        ranks = [mapping[attr] for mapping in derived.values()]
        if min(ranks) != int(float(row["ablation_rank_min"])):
            raise AssertionError(f"{attr}: ablation min rank drift")
        if max(ranks) != int(float(row["ablation_rank_max"])):
            raise AssertionError(f"{attr}: ablation max rank drift")

    permutation_order = importance.sort_values("permutation_rank")["attribute"].tolist()
    if permutation_order != EXPECTED_OUT_OF_SAMPLE_ORDER:
        raise AssertionError(f"unexpected permutation order: {permutation_order}")

    # All candidate families rank the ablation groups in the same order in the frozen package.
    for model, mapping in derived.items():
        order = [name for name, _ in sorted(mapping.items(), key=lambda item: item[1])]
        if order != EXPECTED_OUT_OF_SAMPLE_ORDER:
            raise AssertionError(f"{model}: unexpected ablation order {order}")

    print("Explainability package validated.")
    print("  impurity leader      : age_bucket")
    print("  permutation leader   : category")
    print("  ablation leader      : category (all candidate families)")
    print("  stable second        : SEXO")
    print("  weakest incremental  : SG_UF_BENEFICIARIO")
    print("  interpretation       : predictive, not causal")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="assets/model_comparison/results")
    args = parser.parse_args()
    validate(Path(args.results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
