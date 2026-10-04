#!/usr/bin/env python3
"""One-shot sealed municipality holdout evaluation (#163).

This is the ONLY code path that predicts on and scores the sealed municipality holdout. It is
deliberately NOT part of `pixi run reproduce-art7`, which must never touch the sealed rows. Run it
exactly once:

    pixi run evaluate-sealed-holdout

It reads the immutable pre-holdout decision-rule artifact (written before any sealed scoring),
refits every frozen candidate configuration on all development municipalities, scores the
candidates and the stratified-rate benchmark on the sealed rows once, applies the predeclared
rule, and writes the frozen comparison, figure and lock. It refuses to run again once the lock
exists (pass --force only to deliberately re-run and overwrite the frozen evidence).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.tree import DecisionTreeRegressor

GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
TARGET_COLUMN = "rate_per_1000"
SPLIT_COLUMN = "split"
REFERENCE_MONTH = "202507"
RANDOM_STATE = 42
SEALED_SCOPE = "sealed_holdout"
FEATURE_COLS = [STATE_COLUMN, "category", "age_bucket", "SEXO"]
METRICS = (
    "sealed_exposure_weighted_mae",
    "sealed_event_count_mae",
    "sealed_poisson_deviance",
    "sealed_mae",
    "sealed_rmse",
    "sealed_r2",
)

FACTORIES = {
    "poisson_regression": lambda **p: PoissonRegressor(max_iter=300, **p),
    "decision_tree": lambda **p: DecisionTreeRegressor(random_state=RANDOM_STATE, **p),
    "random_forest": lambda **p: RandomForestRegressor(
        n_estimators=300, random_state=RANDOM_STATE, n_jobs=1, **p
    ),
    "hgb_poisson": lambda **p: HistGradientBoostingRegressor(
        loss="poisson", max_iter=200, early_stopping=True, random_state=RANDOM_STATE, **p
    ),
    "gradient_boosting": lambda **p: GradientBoostingRegressor(
        n_estimators=200, random_state=RANDOM_STATE, **p
    ),
}


def load_evaluation_module(repo: Path):
    import importlib.util

    path = repo / "src" / "evaluation" / "evaluation_benchmark.py"
    spec = importlib.util.spec_from_file_location("evaluation_benchmark", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--force", action="store_true", help="re-run even if the lock already exists")
    args = parser.parse_args()

    repo = args.repo.resolve()
    data = repo / "data" / "interim"
    results = repo / "assets" / "model_comparison" / "results"
    figures = repo / "assets" / "model_comparison" / "figures"
    results.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)

    rule_path = results / f"decision_rule_preholdout_{REFERENCE_MONTH}.json"
    comparison_json = results / f"sealed_holdout_comparison_{REFERENCE_MONTH}.json"
    comparison_md = results / f"sealed_holdout_comparison_{REFERENCE_MONTH}.md"
    lock_path = results / f"sealed_holdout_lock_{REFERENCE_MONTH}.json"
    figure_path = figures / "model_comparison_sealed_holdout_primary_metric.png"

    if lock_path.exists() and not args.force:
        raise SystemExit(
            f"Refusing to re-score the sealed holdout: the lock already exists ({lock_path}). "
            "The holdout is evaluated exactly once; pass --force only to deliberately overwrite it."
        )
    if not rule_path.exists():
        raise SystemExit(
            f"Pre-holdout rule artifact is missing ({rule_path}); freeze the rule before evaluating the holdout."
        )

    rule = json.loads(rule_path.read_text(encoding="utf-8"))
    if rule.get("declared_before_holdout") is not True or rule.get("sealed_holdout_used") is not False:
        raise SystemExit("Pre-holdout rule artifact is not a pre-holdout contract.")
    frozen_configs = {k: dict(v) for k, v in rule["frozen_configs"].items()}
    dev_std = {k: float(v) for k, v in rule["development_cv_mae_std"].items()}
    std_fraction = float(rule["near_tie_std_fraction"])

    eb = load_evaluation_module(repo)

    dataset = data / f"modeling_dataset_v2_{REFERENCE_MONTH}.csv"
    if not dataset.exists():
        raise SystemExit(f"Canonical dataset is missing ({dataset}); run `pixi run rebuild-modeling-v2`.")
    frame = pd.read_csv(dataset, dtype={GROUP_COLUMN: str})
    dev = frame.loc[frame[SPLIT_COLUMN] == "development"].copy()
    sealed = frame.loc[frame[SPLIT_COLUMN] == SEALED_SCOPE].copy()
    if dev.empty or sealed.empty:
        raise SystemExit("development/sealed split looks broken.")

    print("Sealed holdout boundary verified against the split manifest:")
    print(f"  development rows    : {len(dev):,} across {dev[GROUP_COLUMN].nunique():,} municipalities")
    print(f"  sealed_holdout rows : {len(sealed):,} across {sealed[GROUP_COLUMN].nunique():,} municipalities")
    if set(dev[GROUP_COLUMN]) & set(sealed[GROUP_COLUMN]):
        raise SystemExit("a sealed municipality leaked into development.")

    x_dev = pd.get_dummies(dev[FEATURE_COLS], columns=FEATURE_COLS).astype(float)
    x_sealed = pd.get_dummies(sealed[FEATURE_COLS], columns=FEATURE_COLS).astype(float).reindex(
        columns=x_dev.columns, fill_value=0.0
    )
    y_dev = dev[TARGET_COLUMN].to_numpy(float)
    y_sealed = sealed[TARGET_COLUMN].to_numpy(float)
    exp_dev = dev[EXPOSURE_COLUMN].to_numpy(float)
    exp_sealed = sealed[EXPOSURE_COLUMN].to_numpy(float)

    rows = []
    for family, params in frozen_configs.items():
        model = FACTORIES[family](**params)
        model.fit(x_dev, y_dev, sample_weight=exp_dev)
        preds = model.predict(x_sealed)
        m = eb.compute_metrics(y_sealed, preds, exposure=exp_sealed)
        rows.append({
            "model": family, "role": "candidate", "params": dict(params),
            "sealed_exposure_weighted_mae": m["exposure_weighted_mae"],
            "sealed_event_count_mae": m["event_count_mae"],
            "sealed_poisson_deviance": m["poisson_deviance"],
            "sealed_mae": m["mae"], "sealed_rmse": m["rmse"], "sealed_r2": m["r2"],
        })

    bench_table = eb.fit_stratified_rate_benchmark(dev, split_col=SPLIT_COLUMN)
    bench_preds = eb.predict_stratified_rate_benchmark(bench_table, sealed)
    bm = eb.compute_metrics(y_sealed, bench_preds, exposure=exp_sealed)
    bench_mae = float(bm["exposure_weighted_mae"])
    rows.append({
        "model": "stratified_rate_benchmark", "role": "benchmark", "params": {},
        "sealed_exposure_weighted_mae": bm["exposure_weighted_mae"],
        "sealed_event_count_mae": bm["event_count_mae"],
        "sealed_poisson_deviance": bm["poisson_deviance"],
        "sealed_mae": bm["mae"], "sealed_rmse": bm["rmse"], "sealed_r2": bm["r2"],
    })

    comparison = pd.DataFrame(rows)
    comparison["sealed_delta_vs_benchmark"] = comparison["sealed_exposure_weighted_mae"] - bench_mae
    comparison["near_tie_threshold_dev"] = comparison["model"].map(
        lambda m: std_fraction * dev_std.get(m, 0.0)
    )
    comparison["beats_benchmark"] = (
        comparison["role"].eq("candidate")
        & (comparison["sealed_delta_vs_benchmark"] < 0)
        & (comparison["sealed_delta_vs_benchmark"].abs() > comparison["near_tie_threshold_dev"])
    )
    comparison["data_scope"] = SEALED_SCOPE
    comparison["sealed_holdout_used"] = True
    comparison = comparison.sort_values("sealed_exposure_weighted_mae").reset_index(drop=True)

    qualifying = comparison.loc[comparison["beats_benchmark"]].sort_values("sealed_exposure_weighted_mae")
    if qualifying.empty:
        selected_candidate = None
        recommended = "stratified_rate_benchmark"
        reason = (
            "no frozen candidate beats the stratified-rate benchmark by more than the predeclared "
            f"near-tie threshold ({std_fraction:.0%} of its development fold std)"
        )
    else:
        selected_candidate = str(qualifying.iloc[0]["model"])
        recommended = selected_candidate
        reason = f"{selected_candidate} beats the benchmark beyond the predeclared near-tie threshold"

    decision = {
        "selected_candidate": selected_candidate,
        "recommended_estimator": recommended,
        "benchmark_sealed_exposure_weighted_mae": bench_mae,
        "rule": "candidate must beat the benchmark by more than 10% of its development fold std",
        "threshold_source": "development_fold_std",
        "reason": reason,
        "data_scope": SEALED_SCOPE,
        "sealed_holdout_used": True,
        "status": "final",
        "frozen": True,
        "rule_artifact": rule_path.name,
        "rule_predeclared": True,
    }

    records = json.loads(json.dumps(comparison.to_dict(orient="records"), default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    payload = {
        "artifact": "sealed_holdout_comparison",
        "reference_month": REFERENCE_MONTH,
        "provenance": "produced exactly once by scripts/evaluate_sealed_holdout_once.py",
        "benchmark": "stratified_rate_benchmark",
        "primary_metric": "exposure_weighted_mae",
        "near_tie_std_fraction": std_fraction,
        "threshold_source": "development_fold_std",
        "decision_rule_artifact": rule_path.name,
        "rule_predeclared": True,
        "data_scope": SEALED_SCOPE,
        "sealed_holdout_used": True,
        "n_rows": int(len(sealed)),
        "n_municipalities": int(sealed[GROUP_COLUMN].nunique()),
        "frozen_configs": frozen_configs,
        "holdout_decision": decision,
        "records": records,
    }
    comparison_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    display = comparison.copy()
    display["params"] = display["params"].map(lambda p: json.dumps(p, sort_keys=True) if p else "n/a")
    md = (
        "# Sealed municipality holdout evaluation (#163)\n\n"
        "> One-shot evaluation produced by `scripts/evaluate_sealed_holdout_once.py`. Frozen candidate "
        "configurations refit on all development municipalities and scored together with the "
        "stratified-rate benchmark on the sealed municipality holdout exactly once. The predeclared "
        "near-tie threshold uses the frozen development fold standard deviation, never the sealed "
        "variability.\n\n"
        f"> Canonical input: {len(frame):,}-row `modeling_dataset_v2_{REFERENCE_MONTH}.csv`; "
        f"sealed rows = {len(sealed):,} across {sealed[GROUP_COLUMN].nunique():,} municipalities.\n\n"
        + display.to_markdown(index=False, floatfmt=".4f")
        + "\n\n"
        + f"Frozen holdout decision ({decision['status']}): selected_candidate={selected_candidate}, "
        + f"recommended_estimator={recommended}. Reason: {reason}.\n"
    )
    comparison_md.write_text(md, encoding="utf-8")

    # Lock pins every sealed metric, so routine reproduction can prove the holdout was not rescored.
    lock = {
        "artifact": "sealed_holdout_lock",
        "reference_month": REFERENCE_MONTH,
        "purpose": "one-time evaluation: every sealed metric is pinned; reproduction must match exactly",
        "rule_artifact": rule_path.name,
        "n_rows": int(len(sealed)),
        "n_municipalities": int(sealed[GROUP_COLUMN].nunique()),
        "sealed_metrics": {
            row["model"]: {k: float(row[k]) for k in METRICS} for row in records
        },
        "holdout_decision": {
            "selected_candidate": selected_candidate,
            "recommended_estimator": recommended,
            "status": "final",
        },
    }
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    order = comparison.sort_values("sealed_exposure_weighted_mae")
    colors = ["#1F5C52" if r == "benchmark" else "#CBD4CD" for r in order["role"]]
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.barh(order["model"], order["sealed_exposure_weighted_mae"], color=colors)
    ax.set_xlabel("Sealed exposure-weighted MAE (lower is better)")
    ax.set_title("Sealed municipality holdout: primary metric")
    fig.tight_layout()
    fig.savefig(figure_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print()
    print(display[["model", "role", "sealed_exposure_weighted_mae", "sealed_delta_vs_benchmark", "near_tie_threshold_dev", "beats_benchmark"]].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print()
    print(f"Frozen holdout decision ({decision['status']}): selected_candidate={selected_candidate} | recommended_estimator={recommended}")
    print(f"Sealed holdout scored exactly once ({len(sealed):,} rows, {sealed[GROUP_COLUMN].nunique():,} municipalities).")
    print(f"  comparison -> {comparison_json.relative_to(repo)}")
    print(f"  lock       -> {lock_path.relative_to(repo)}")
    print(f"  figure     -> {figure_path.relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
