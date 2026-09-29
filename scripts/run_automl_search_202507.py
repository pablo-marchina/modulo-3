#!/usr/bin/env python3
"""Automatic, wider model search on the July 2025 development data (#176).

Answers the "there might always be a better model out there" concern by *checking* it: instead of
the five configurations hand-picked in Artifact 7, this runs FLAML's AutoML over a wider set of
classical learners under the exact same protocol, and compares the winner with the current best
development score.

Protocol, fixed so the search is repeatable (see the issue's Definition of Done and Acceptance
Criteria):

- Data scope: the same July 2025 development municipalities used everywhere else. Rows whose
  ``split`` is ``sealed_holdout`` are removed *before* the search starts, not only before scoring,
  and the script refuses to run if a sealed municipality leaked into development.
- Features: the same four inputs used in earlier work -- ``SG_UF_BENEFICIARIO``, ``category``,
  ``age_bucket``, ``SEXO`` -- one-hot encoded exactly as ``scripts/evaluate_sealed_holdout_once.py``.
- Target and weight: ``rate_per_1000`` with ``QT_BENEFICIARIO_ATIVO`` as the exposure weight.
- Grouping: ``split_type="group"`` on ``CD_MUNICIPIO_BENEFICIARIO`` with a 5-fold GroupKFold, so a
  municipality never appears on both sides of a check.
- Metric: the primary ``exposure_weighted_mae`` (sum e_i |r_i - r_hat_i| / sum e_i), passed to FLAML
  as a custom metric so the search optimises the weighted error, not a plain average.
- No deep learning: only classical learners are allowed; FLAML's neural ``transformer`` learners are
  deliberately excluded.
- Determinism: a fixed ``seed``, a fixed ``time_budget`` cap and a fixed ``max_iter`` trial cap. The
  trial cap is what stops the search on the reference machine, so the run does not depend on wall
  clock; the script runs the whole search twice and refuses to write anything unless both runs pick
  the same winner.

Outputs (the issue names both paths):

- ``assets/final_model/automl_search_202507.json`` -- machine-readable leaderboard + champion.
- ``assets/final_model/automl_search_202507.md`` -- the same, readable, with the 1.10 comparison.

Run it with ``pixi run automl-search``. It does not touch the sealed rows, does not retrain on other
months, and does not modify any earlier notebook or result.
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

GROUP_COLUMN = "CD_MUNICIPIO_BENEFICIARIO"
STATE_COLUMN = "SG_UF_BENEFICIARIO"
EXPOSURE_COLUMN = "QT_BENEFICIARIO_ATIVO"
TARGET_COLUMN = "rate_per_1000"
SPLIT_COLUMN = "split"
REFERENCE_MONTH = "202507"
DEVELOPMENT_SCOPE = "development"
SEALED_SCOPE = "sealed_holdout"

# The same four inputs the earlier ART-7/ART-8 code uses (order preserved).
FEATURE_COLS = [STATE_COLUMN, "category", "age_bucket", "SEXO"]
PRIMARY_METRIC = "exposure_weighted_mae"

# Classical learners only. FLAML's deep-learning/NLP ``transformer`` learners are intentionally
# absent, per the issue's "no deep learning" constraint. Every learner here accepts the exposure
# ``sample_weight`` the protocol trains with, so all of them are scored fairly; KNeighbors and
# LassoLars are excluded because scikit-learn gives them no ``sample_weight`` argument.
ESTIMATOR_LIST = (
    "lgbm",
    "xgboost",
    "xgb_limitdepth",
    "catboost",
    "rf",
    "extra_tree",
    "histgb",
    "enet",
    "sgd",
)
N_SPLITS = 5
TIME_BUDGET_SECONDS = 300
MAX_ITER = 90  # with round-robin selection, ~10 trials per learner
LEARNER_SELECTOR = "roundrobin"  # every allowed learner actually gets searched
SEED = 42

# The current best development score, read from the frozen pre-holdout decision rule rather than
# retyped, so the comparison cannot drift from the evidence it quotes.
DECISION_RULE_PATH = Path("assets/model_comparison/results/decision_rule_preholdout_202507.json")
OUTPUT_JSON = Path("assets/final_model/automl_search_202507.json")
OUTPUT_MD = Path("assets/final_model/automl_search_202507.md")


def exposure_weighted_mae_metric(
    X_val,
    y_val,
    estimator,
    labels,
    X_train,
    y_train,
    weight_val,
    weight_train,
    config=None,
    groups_val=None,
    groups_train=None,
):
    """FLAML custom metric: the primary ``exposure_weighted_mae``.

    Signature and return value are FLAML's contract (``val_loss, metric_for_logging``). The weight
    is the exposure FLAML sliced for this fold from the ``sample_weight`` we passed to ``fit``.
    """
    y_pred = estimator.predict(X_val)
    y_val = np.asarray(y_val, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    weight = np.asarray(weight_val if weight_val is not None else np.ones_like(y_val), dtype=float)
    loss = float(np.sum(weight * np.abs(y_val - y_pred)) / np.sum(weight))
    return loss, {"exposure_weighted_mae": loss}


def _jsonable(value):
    """numpy scalars/arrays are not JSON-serialisable; FLAML's best configs contain them."""
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return [_jsonable(v) for v in value.tolist()]
    if isinstance(value, np.generic):
        return value.item()
    return value


def _safe_feature_name(name: str) -> str:
    """XGBoost rejects feature names containing ``[``, ``]`` or ``<`` (e.g. ``age_bucket_<40``).

    The one-hot columns are renamed to a deterministic safe form; the column *order* and the four
    source features are unchanged, so a champion can be refit on the same encoding elsewhere.
    """
    return re.sub(r"[^0-9A-Za-z_]", "_", str(name))


def _canonical_config(estimator: str, config: dict) -> str:
    return json.dumps({"estimator": estimator, "config": _jsonable(config)}, sort_keys=True)


def run_search_once(X, y, weight, groups, log):
    """One complete FLAML AutoML run under the frozen protocol. Returns the fitted AutoML object."""
    from flaml import AutoML

    automl = AutoML()
    started = time.time()
    automl.fit(
        X_train=X,
        y_train=y,
        metric=exposure_weighted_mae_metric,
        task="regression",
        estimator_list=list(ESTIMATOR_LIST),
        time_budget=TIME_BUDGET_SECONDS,
        max_iter=MAX_ITER,
        eval_method="cv",
        n_splits=N_SPLITS,
        split_type="group",
        groups=groups,
        learner_selector=LEARNER_SELECTOR,
        sample_weight=weight,
        seed=SEED,
        verbose=0,
    )
    log["elapsed_seconds"] = round(time.time() - started, 1)
    log["best_estimator"] = automl.best_estimator
    log["cv_exposure_weighted_mae"] = float(automl.best_loss)
    log["best_config"] = _jsonable(automl.best_config)
    return automl


def leaderboard(automl) -> list[dict]:
    rows = []
    for estimator, loss in automl.best_loss_per_estimator.items():
        config = _jsonable(automl.best_config_per_estimator.get(estimator, {}))
        rows.append({
            "estimator": estimator,
            "cv_exposure_weighted_mae": float(loss),
            "params": config,
        })
    return sorted(rows, key=lambda r: r["cv_exposure_weighted_mae"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--single-run", action="store_true",
                        help="skip the second reproducibility run (diagnostics only; not committable)")
    args = parser.parse_args()

    repo = args.repo.resolve()
    data_path = repo / "data" / "interim" / f"modeling_dataset_v2_{REFERENCE_MONTH}.csv"
    if not data_path.exists():
        raise SystemExit(f"Canonical dataset is missing ({data_path}); run `pixi run rebuild-modeling-v2`.")

    rule_path = repo / DECISION_RULE_PATH
    if not rule_path.exists():
        raise SystemExit(f"Artifact 7 decision rule is missing ({rule_path}); cannot read the 1.10 comparison.")
    existing_best = float(json.loads(rule_path.read_text(encoding="utf-8"))["benchmark_development_cv_test_mae"])

    frame = pd.read_csv(data_path, dtype={GROUP_COLUMN: str})
    required = {*FEATURE_COLS, GROUP_COLUMN, EXPOSURE_COLUMN, TARGET_COLUMN, SPLIT_COLUMN}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise SystemExit(f"Canonical dataset is missing columns {missing}.")

    # Remove the rows kept aside for the final test BEFORE the search begins.
    dev = frame.loc[frame[SPLIT_COLUMN] == DEVELOPMENT_SCOPE].copy()
    sealed = frame.loc[frame[SPLIT_COLUMN] == SEALED_SCOPE]
    if dev.empty:
        raise SystemExit("no development rows found; the split column looks broken.")
    leaked = sorted(set(dev[GROUP_COLUMN]) & set(sealed[GROUP_COLUMN]))
    if leaked:
        raise SystemExit(f"{len(leaked)} sealed municipality(ies) leaked into development: {leaked[:5]}")

    X = pd.get_dummies(dev[FEATURE_COLS], columns=FEATURE_COLS).astype(float)
    X.columns = [_safe_feature_name(c) for c in X.columns]
    y = dev[TARGET_COLUMN].to_numpy(float)
    weight = dev[EXPOSURE_COLUMN].to_numpy(float)
    groups = dev[GROUP_COLUMN].to_numpy()

    print(f"Development-only search data: {len(dev):,} rows, {dev[GROUP_COLUMN].nunique():,} municipalities.")
    print(f"Removed before the search: {len(sealed):,} sealed_holdout rows "
          f"({sealed[GROUP_COLUMN].nunique():,} municipalities).")
    print(f"Features ({len(FEATURE_COLS)}): {FEATURE_COLS} -> {X.shape[1]} one-hot columns.")
    print(f"Learners: {list(ESTIMATOR_LIST)}")
    print(f"Seed={SEED}, time_budget={TIME_BUDGET_SECONDS}s, max_iter={MAX_ITER}, "
          f"GroupKFold(n_splits={N_SPLITS}) on {GROUP_COLUMN}.\n")

    print("Run 1/2 ...")
    first_log: dict = {}
    automl = run_search_once(X, y, weight, groups, first_log)
    print(f"  winner: {first_log['best_estimator']}  cv_exposure_weighted_mae={first_log['cv_exposure_weighted_mae']:.6f} "
          f"({first_log['elapsed_seconds']}s)")

    runs = [first_log]
    reproducible: bool | None = None
    if not args.single_run:
        print("Run 2/2 (reproducibility check) ...")
        second_log: dict = {}
        run_search_once(X, y, weight, groups, second_log)
        print(f"  winner: {second_log['best_estimator']}  cv_exposure_weighted_mae={second_log['cv_exposure_weighted_mae']:.6f} "
              f"({second_log['elapsed_seconds']}s)")
        runs.append(second_log)
        reproducible = (
            _canonical_config(first_log["best_estimator"], first_log["best_config"])
            == _canonical_config(second_log["best_estimator"], second_log["best_config"])
        )
        if not reproducible:
            raise SystemExit(
                "The two runs picked different winners; the search is not reproducible with the "
                "current settings. Increase max_iter until the trial cap stops the search before the "
                "time budget, or investigate before committing any result."
            )
        print("  both runs picked the same winner and configuration.")

    best = first_log
    board = leaderboard(automl)
    delta = best["cv_exposure_weighted_mae"] - existing_best
    beats_existing = delta < 0

    payload = {
        "artifact": "automl_search",
        "reference_month": REFERENCE_MONTH,
        "issue": "#176 [ART-8] Test a wider range of models automatically",
        "produced_by": "scripts/run_automl_search_202507.py",
        "data_scope": "development_only",
        "sealed_holdout_used": False,
        "task": "regression",
        "primary_metric": PRIMARY_METRIC,
        "comparison": {
            "existing_best_score": existing_best,
            "existing_best_source": DECISION_RULE_PATH.as_posix(),
            "existing_best_label": "Artifact 7 stratified-rate benchmark, development GroupKFold CV",
            "automl_best_score": best["cv_exposure_weighted_mae"],
            "automl_delta_vs_existing": delta,
            "automl_beats_existing": beats_existing,
        },
        "search": {
            "engine": "flaml.AutoML",
            "flaml_version": _flaml_version(),
            "python": platform.python_version(),
            "estimator_list": list(ESTIMATOR_LIST),
            "deep_learning_allowed": False,
            "eval_method": "cv",
            "split_type": "group",
            "group_column": GROUP_COLUMN,
            "n_splits": N_SPLITS,
            "features": list(FEATURE_COLS),
            "target": TARGET_COLUMN,
            "sample_weight": EXPOSURE_COLUMN,
            "seed": SEED,
            "time_budget_seconds": TIME_BUDGET_SECONDS,
            "max_iter": MAX_ITER,
            "learner_selector": LEARNER_SELECTOR,
            "n_features_encoded": int(X.shape[1]),
            "n_rows": int(len(dev)),
            "n_municipalities": int(dev[GROUP_COLUMN].nunique()),
            "sealed_rows_removed": int(len(sealed)),
            "sealed_municipalities_removed": int(sealed[GROUP_COLUMN].nunique()),
        },
        "best_model": {
            "estimator": best["best_estimator"],
            "params": best["best_config"],
            "cv_exposure_weighted_mae": best["cv_exposure_weighted_mae"],
        },
        "leaderboard": board,
        "reproducibility": {
            "repeated_run": not args.single_run,
            "runs": [
                {"best_estimator": r["best_estimator"], "cv_exposure_weighted_mae": r["cv_exposure_weighted_mae"],
                 "elapsed_seconds": r["elapsed_seconds"]}
                for r in runs
            ],
            "same_winner_and_config": reproducible,
        },
    }

    out_json = repo / OUTPUT_JSON
    out_md = repo / OUTPUT_MD
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    board_md = pd.DataFrame([
        {
            "rank": i + 1,
            "estimator": r["estimator"],
            "cv_exposure_weighted_mae": r["cv_exposure_weighted_mae"],
            "params": json.dumps(r["params"], sort_keys=True),
        }
        for i, r in enumerate(board)
    ])
    markdown = (
        f"# Automatic wider model search -- July 2025 (#176)\n\n"
        f"> Produced by `scripts/run_automl_search_202507.py`. FLAML searched "
        f"{len(ESTIMATOR_LIST)} classical learners over the *development* municipalities only "
        f"(the {len(sealed):,} sealed_holdout rows were removed before the search). "
        f"Same four features, same municipality-GroupKFold({N_SPLITS}) protocol and same primary "
        f"metric `{PRIMARY_METRIC}` as Artifact 7, with seed {SEED}, time budget "
        f"{TIME_BUDGET_SECONDS}s and a {MAX_ITER}-trial cap. No deep learning is allowed.\n\n"
        f"## Comparison with the current best\n\n"
        f"| Source | Score ({PRIMARY_METRIC}, lower is better) |\n"
        f"|---|---:|\n"
        f"| Current best -- Artifact 7 stratified-rate benchmark ({DECISION_RULE_PATH.name}) | "
        f"{existing_best:.4f} |\n"
        f"| AutoML champion -- {best['best_estimator']} | {best['cv_exposure_weighted_mae']:.4f} |\n"
        f"| Delta (AutoML - current best) | {delta:+.4f} |\n\n"
        + ("The automatic search **improves on** the current best.\n\n"
           if beats_existing else
           "The automatic search does **not** beat the current best.\n\n")
        + f"## Champion configuration\n\n"
        f"`{best['best_estimator']}` with `{json.dumps(best['best_config'], sort_keys=True)}`\n\n"
        + f"## Leaderboard ({len(board)} learners tried)\n\n"
        + board_md.to_markdown(index=False, floatfmt=".4f")
        + f"\n\n## Reproducibility\n\n"
        f"| Run | Winner | {PRIMARY_METRIC} | Seconds |\n"
        f"|---|---|---:|---:|\n"
        + "".join(
            f"| {i + 1} | {r['best_estimator']} | {r['cv_exposure_weighted_mae']:.4f} | {r['elapsed_seconds']} |\n"
            for i, r in enumerate(runs)
        )
        + (
            "\nThe search ran twice and picked the same winner and configuration both times.\n"
            if reproducible
            else "\nThe second run was skipped (`--single-run` diagnostic mode), so reproducibility "
                 "was **not** verified here.\n"
        )
    )
    out_md.write_text(markdown, encoding="utf-8")

    print()
    print(board_md[["rank", "estimator", "cv_exposure_weighted_mae"]].to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print()
    print(f"AutoML champion: {best['best_estimator']} @ {best['cv_exposure_weighted_mae']:.4f} "
          f"vs current best {existing_best:.4f} (delta {delta:+.4f}, beats={beats_existing})")
    print(f"  json -> {OUTPUT_JSON.as_posix()}")
    print(f"  md   -> {OUTPUT_MD.as_posix()}")
    return 0


def _flaml_version() -> str:
    from flaml.version import __version__

    return __version__


if __name__ == "__main__":
    raise SystemExit(main())
