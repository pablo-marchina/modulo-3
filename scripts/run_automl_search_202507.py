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
  clock. The script runs the whole search twice and refuses to write anything unless both runs pick
  the same *champion* (estimator and configuration). The guarantee is deliberately champion-level:
  the thread-parallel learners (xgboost, lightgbm, random forest) can move a little between runs, so
  both runs' leaderboards are written side by side instead of claiming the whole table is identical.

Outputs (the issue names both paths):

- ``assets/final_model/automl_search_202507.json`` -- machine-readable leaderboard + champion.
- ``assets/final_model/automl_search_202507.md`` -- the same, readable, with the 1.10 comparison.

Run it with ``pixi run automl-search``. It does not touch the sealed rows, does not retrain on other
months, and does not modify any earlier notebook or result.
"""
from __future__ import annotations

import argparse
import importlib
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

    A missing ``weight_val`` is raised, never silently replaced by ones: an unweighted MAE is a
    different metric (the acceptance criteria explicitly rule out a plain average), so falling back
    would let the search optimise something other than the weighted error it reports.
    """
    if weight_val is None:
        raise ValueError(
            "exposure_weighted_mae_metric received weight_val=None; refusing to fall back to an "
            "unweighted MAE, which would optimise a different metric than the one reported."
        )
    y_pred = estimator.predict(X_val)
    y_val = np.asarray(y_val, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    weight = np.asarray(weight_val, dtype=float)
    if weight.shape != y_val.shape:
        raise ValueError(
            f"exposure weight shape {weight.shape} does not match the validation target shape "
            f"{y_val.shape}; the fold split and the weights are misaligned."
        )
    total = float(np.sum(weight))
    if not np.isfinite(total) or total <= 0:
        raise ValueError("exposure weights must sum to a positive, finite value.")
    loss = float(np.sum(weight * np.abs(y_val - y_pred)) / total)
    return loss, {"exposure_weighted_mae": loss}


def _jsonable(value):
    """numpy scalars/arrays are not JSON-serialisable; FLAML's best configs contain them.

    ``get_params()`` can also carry objects (callables, sentinels) that are not JSON at all; those
    are stringified rather than dropped, so the saved parameters stay complete and inspectable.
    """
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return [_jsonable(v) for v in value.tolist()]
    if isinstance(value, np.generic):
        return value.item()
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    return str(value)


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


def _public_import_path(cls) -> str:
    """Prefer the shortest importable module that exports ``cls``.

    ``type(estimator).__module__`` can be a private path such as
    ``sklearn.ensemble._hist_gradient_boosting.gradient_boosting``. The class is usually re-exported
    from a public module (``sklearn.ensemble``), which is what a refit script should import from.
    """
    for depth in range(1, len(cls.__module__.split(".")) + 1):
        module_name = ".".join(cls.__module__.split(".")[:depth])
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        if getattr(module, cls.__name__, None) is cls:
            return f"{module_name}.{cls.__name__}"
    return f"{cls.__module__}.{cls.__name__}"


def champion_params(estimator) -> tuple[dict, list[str]]:
    """Constructor parameters that rebuild the champion, plus notes on its fit-time behaviour.

    The one adjustment is ``early_stopping``: sklearn's ``HistGradientBoosting*`` default to
    ``"auto"``, which turns early stopping on for datasets larger than 10,000 rows. It is saved
    explicitly as ``True`` so a refit on a smaller month keeps the same behaviour instead of silently
    disabling the internal 10% validation hold-out. On this data the value is a no-op (early stopping
    was already active), which the refit check reproduces.
    """
    estimator_name = type(estimator).__name__
    params = dict(estimator.get_params(deep=True))
    notes: list[str] = []
    if "early_stopping" in params:
        if params.get("early_stopping") == "auto":
            params["early_stopping"] = True
            notes.append(
                "`early_stopping` was `'auto'` in the fitted estimator -- sklearn enables it above "
                "10,000 rows, which this development set (15,835 rows) is. It is saved as `True` so a "
                "refit on a smaller month keeps early stopping on rather than silently dropping it."
            )
        notes.append(
            f"`{estimator_name}` holds out `validation_fraction={params.get('validation_fraction')}` "
            f"of the training rows for early stopping, and stops after "
            f"`n_iter_no_change={params.get('n_iter_no_change')}` rounds without improvement. The "
            f"hold-out is drawn inside each fit and is seeded through "
            f"`random_state={params.get('random_state')}`, so repeated fits are deterministic. A refit "
            "must keep `early_stopping`, `validation_fraction`, `n_iter_no_change` and `random_state` "
            "exactly as saved."
        )
    return params, notes


def refit_payload(automl, feature_columns, params=None, notes=None) -> dict:
    """Everything a later out-of-time script needs to rebuild the champion exactly.

    ``automl.best_config`` carries FLAML's own parameter names (``max_leaves``, ``log_max_bin``,
    ``n_estimators`` ...). The *fitted* estimator exposes the library-native names actually handed
    to its constructor, so both are saved, together with the exact ordered one-hot column list that
    was in force (``get_dummies`` on a new month could otherwise yield a different column set), a
    runnable refit snippet, and the fit-time notes from :func:`champion_params`.
    """
    estimator = automl.model.estimator
    class_name = type(estimator).__name__
    estimator_class = _public_import_path(type(estimator))
    module = estimator_class.rsplit(".", 1)[0]
    if params is None or notes is None:
        params, notes = champion_params(estimator)
    fitted_params = _jsonable(params)

    if "early_stopping" in params:
        early_comment = (
            "# NOTE: this estimator holds out validation_fraction="
            f"{params.get('validation_fraction')} of the\n"
            "# training rows for early stopping, and stops after n_iter_no_change="
            f"{params.get('n_iter_no_change')}\n"
            "# rounds without improvement. Keep early_stopping, validation_fraction,\n"
            "# n_iter_no_change and random_state exactly as saved below; changing them changes the\n"
            "# frozen model.\n\n"
        )
    else:
        early_comment = ""

    refit_code = (
        "import re\n"
        "import pandas as pd\n"
        f"from {module} import {class_name}\n\n"
        + early_comment
        + f"FEATURE_COLS = {list(FEATURE_COLS)!r}\n"
        f"FEATURE_COLUMNS = {list(feature_columns)!r}\n\n"
        "def encode(df):\n"
        "    X = pd.get_dummies(df[FEATURE_COLS], columns=FEATURE_COLS).astype(float)\n"
        "    X.columns = [re.sub(r'[^0-9A-Za-z_]', '_', c) for c in X.columns]\n"
        "    return X.reindex(columns=FEATURE_COLUMNS, fill_value=0.0)\n\n"
        f"model = {class_name}(**{fitted_params!r})\n"
        "model.fit(encode(train_df), train_df['rate_per_1000'],\n"
        "          sample_weight=train_df['QT_BENEFICIARIO_ATIVO'])\n"
    )
    return {
        "estimator_class": estimator_class,
        "fitted_params": fitted_params,
        "feature_columns": list(feature_columns),
        "target": TARGET_COLUMN,
        "sample_weight": EXPOSURE_COLUMN,
        "notes": notes,
        "refit_code": refit_code,
    }


def verify_refit(automl, X, y, weight, groups, params=None, tolerance=1e-6) -> dict:
    """Refit the champion from the saved material and confirm it reproduces the search score.

    Fits the reconstructed estimator once per municipality fold with the exposure as ``sample_weight``
    and averages the per-fold exposure-weighted MAE -- the definition FLAML's ``best_loss`` uses. A
    match proves the saved class, ``fitted_params`` and ordered column list are enough to rebuild the
    champion in a later out-of-time script (``params`` defaults to :func:`champion_params`).
    """
    from sklearn.model_selection import GroupKFold

    estimator_type = type(automl.model.estimator)
    if params is None:
        params, _ = champion_params(automl.model.estimator)
    fold_losses = []
    for train_idx, val_idx in GroupKFold(n_splits=N_SPLITS).split(X, y, groups):
        model = estimator_type(**params)
        model.fit(X.iloc[train_idx], y[train_idx], sample_weight=weight[train_idx])
        pred = model.predict(X.iloc[val_idx])
        w_val = np.asarray(weight[val_idx], dtype=float)
        fold_losses.append(float(np.sum(w_val * np.abs(y[val_idx] - pred)) / np.sum(w_val)))
    reproduced = float(np.mean(fold_losses))
    expected = float(automl.best_loss)
    return {
        "method": "GroupKFold refit of estimator_class + fitted_params + feature_columns",
        "n_splits": N_SPLITS,
        "reproduced_cv_exposure_weighted_mae": reproduced,
        "search_cv_exposure_weighted_mae": expected,
        "abs_diff": abs(reproduced - expected),
        "matches": abs(reproduced - expected) <= tolerance,
    }


def compare_leaderboards(board_a, board_b, tolerance=1e-9) -> list[dict]:
    """Per-learner comparison of the two runs.

    ``main`` aborts unless the champion matches; this records what the rest of the table did, so the
    artifact does not claim more determinism than it delivers. The thread-parallel learners can move
    slightly between runs (floating-point reduction order), while the champion stays fixed.
    """
    by_a = {r["estimator"]: r for r in board_a}
    by_b = {r["estimator"]: r for r in board_b}
    rows = []
    for estimator in sorted(set(by_a) | set(by_b)):
        a = by_a.get(estimator)
        b = by_b.get(estimator)
        score_a = a["cv_exposure_weighted_mae"] if a else None
        score_b = b["cv_exposure_weighted_mae"] if b else None
        same_config = bool(
            a and b
            and _canonical_config(estimator, a["params"])
            == _canonical_config(estimator, b["params"])
        )
        if score_a is None or score_b is None:
            abs_diff = None
            identical = False
        else:
            abs_diff = abs(score_a - score_b)
            identical = same_config and abs_diff <= tolerance
        rows.append({
            "estimator": estimator,
            "run1_exposure_weighted_mae": score_a,
            "run2_exposure_weighted_mae": score_b,
            "abs_diff": abs_diff,
            "same_config_and_score": identical,
        })
    return rows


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
    automl_runs = [automl]
    print(f"  winner: {first_log['best_estimator']}  cv_exposure_weighted_mae={first_log['cv_exposure_weighted_mae']:.6f} "
          f"({first_log['elapsed_seconds']}s)")

    runs = [first_log]
    champion_reproducible: bool | None = None
    if not args.single_run:
        print("Run 2/2 (reproducibility check) ...")
        second_log: dict = {}
        automl_2 = run_search_once(X, y, weight, groups, second_log)
        automl_runs.append(automl_2)
        print(f"  winner: {second_log['best_estimator']}  cv_exposure_weighted_mae={second_log['cv_exposure_weighted_mae']:.6f} "
              f"({second_log['elapsed_seconds']}s)")
        runs.append(second_log)
        champion_reproducible = (
            _canonical_config(first_log["best_estimator"], first_log["best_config"])
            == _canonical_config(second_log["best_estimator"], second_log["best_config"])
        )
        if not champion_reproducible:
            raise SystemExit(
                "The two runs picked different winners; the search is not reproducible with the "
                "current settings. Increase max_iter until the trial cap stops the search before the "
                "time budget, or investigate before committing any result."
            )
        print("  both runs picked the same winner and configuration.")

    best = first_log
    board = leaderboard(automl)
    refit_params, refit_notes = champion_params(automl.model.estimator)
    refit = refit_payload(automl, list(X.columns), params=refit_params, notes=refit_notes)
    refit_check = verify_refit(automl, X, y, weight, groups, params=refit_params)
    print(f"  refit check: saved estimator reproduces the champion at "
          f"{refit_check['reproduced_cv_exposure_weighted_mae']:.6f} "
          f"(search {refit_check['search_cv_exposure_weighted_mae']:.6f}, "
          f"matches={refit_check['matches']})")
    delta = best["cv_exposure_weighted_mae"] - existing_best
    beats_existing = delta < 0

    # The champion is enforced to match (above); the rest of the leaderboard is reported honestly.
    board_comparison = None
    leaderboard_fully_reproducible: bool | None = None
    if len(automl_runs) == 2:
        board_comparison = compare_leaderboards(
            leaderboard(automl_runs[0]), leaderboard(automl_runs[1])
        )
        leaderboard_fully_reproducible = all(r["same_config_and_score"] for r in board_comparison)
        n_matching = sum(1 for r in board_comparison if r["same_config_and_score"])
        print(f"  leaderboard: {n_matching}/{len(board_comparison)} learners identical across runs; "
              f"champion_reproducible={champion_reproducible}")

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
            "cv_exposure_weighted_mae": best["cv_exposure_weighted_mae"],
            # FLAML's own parameter names, exactly as the search reports them.
            "flaml_config": best["best_config"],
            # What a refit needs: library-native parameters, the ordered one-hot column list, and a
            # runnable snippet. See refit_payload().
            "estimator_class": refit["estimator_class"],
            "fitted_params": refit["fitted_params"],
            "feature_columns": refit["feature_columns"],
            "target": refit["target"],
            "sample_weight": refit["sample_weight"],
            "refit_notes": refit["notes"],
            "refit_code": refit["refit_code"],
            "refit_verification": refit_check,
        },
        "leaderboard": board,
        "reproducibility": {
            "repeated_run": not args.single_run,
            "champion_reproducible": champion_reproducible,
            "leaderboard_fully_reproducible": leaderboard_fully_reproducible,
            "runs": [
                {"best_estimator": r["best_estimator"], "cv_exposure_weighted_mae": r["cv_exposure_weighted_mae"],
                 "elapsed_seconds": r["elapsed_seconds"]}
                for r in runs
            ],
            "leaderboard_comparison": board_comparison,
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
    if board_comparison is not None:
        n_identical = sum(1 for r in board_comparison if r["same_config_and_score"])
        n_learners = len(board_comparison)
        comparison_lines = [
            "| estimator | run 1 | run 2 | abs diff | same config and score |",
            "|---|---:|---:|---:|:---:|",
        ]
        for r in board_comparison:
            s1 = "-" if r["run1_exposure_weighted_mae"] is None else f"{r['run1_exposure_weighted_mae']:.6f}"
            s2 = "-" if r["run2_exposure_weighted_mae"] is None else f"{r['run2_exposure_weighted_mae']:.6f}"
            ad = "-" if r["abs_diff"] is None else f"{r['abs_diff']:.6f}"
            ok = "yes" if r["same_config_and_score"] else "no"
            comparison_lines.append(f"| {r['estimator']} | {s1} | {s2} | {ad} | {ok} |")
        comparison_md = "\n".join(comparison_lines)

    if champion_reproducible:
        repro_verdict = (
            f"**Champion reproducible: yes.** Both runs picked `{best['best_estimator']}` with the "
            "same configuration."
        )
    elif champion_reproducible is None:
        repro_verdict = "**Champion reproducibility not verified** (the second run was skipped)."
    else:
        repro_verdict = "**Champion reproducible: no.**"

    if board_comparison is None:
        comparison_section = (
            "The second run was skipped (`--single-run` diagnostic mode), so the per-learner "
            "comparison was not produced."
        )
    else:
        comparison_section = "\n".join([
            f"Leaderboard identical across runs: **{str(leaderboard_fully_reproducible).lower()}** "
            f"({n_identical}/{n_learners} learners matched on both score and configuration).",
            "",
            "The thread-parallel learners (xgboost, lightgbm, random forest) can reduce "
            "floating-point sums in a different order between runs, so a small score drift there is "
            "expected. The committed leaderboard above is run 1's; the champion is unaffected.",
            "",
            "### Per-learner agreement across the two runs",
            "",
            comparison_md,
        ])

    markdown = "\n".join([
        "# Automatic wider model search -- July 2025 (#176)",
        "",
        f"> Produced by `scripts/run_automl_search_202507.py`. FLAML searched {len(ESTIMATOR_LIST)} "
        f"classical learners over the *development* municipalities only (the {len(sealed):,} "
        "sealed_holdout rows were removed before the search). Same four features, same "
        f"municipality-GroupKFold({N_SPLITS}) protocol and same primary metric `{PRIMARY_METRIC}` as "
        f"Artifact 7, with seed {SEED}, time budget {TIME_BUDGET_SECONDS}s and a {MAX_ITER}-trial "
        "cap. No deep learning is allowed.",
        "",
        "## Comparison with the current best",
        "",
        f"| Source | Score ({PRIMARY_METRIC}, lower is better) |",
        "|---|---:|",
        f"| Current best -- Artifact 7 stratified-rate benchmark ({DECISION_RULE_PATH.name}) | "
        f"{existing_best:.4f} |",
        f"| AutoML champion -- {best['best_estimator']} | {best['cv_exposure_weighted_mae']:.4f} |",
        f"| Delta (AutoML - current best) | {delta:+.4f} |",
        "",
        ("The automatic search **improves on** the current best." if beats_existing
         else "The automatic search does **not** beat the current best."),
        "",
        "## Champion configuration",
        "",
        f"`{best['best_estimator']}` -- library class `{refit['estimator_class']}`.",
        "",
        "Library-native constructor parameters (enough to rebuild the estimator directly):",
        "",
        "```python",
        json.dumps(refit["fitted_params"], indent=2, sort_keys=True),
        "```",
        "",
        "FLAML's own config names, as reported by the search: "
        f"`{json.dumps(best['best_config'], sort_keys=True)}`.",
        "",
        "### Refit recipe (for the out-of-time script)",
        "",
        f"The one-hot columns in force, in order ({len(refit['feature_columns'])} columns):",
        "",
        "```python",
        json.dumps(refit["feature_columns"]),
        "```",
        "",
        "Fit-time behaviour to preserve in a refit:",
        "",
        *[f"- {note}" for note in refit["notes"]],
        "",
        "```python",
        refit["refit_code"].rstrip("\n"),
        "```",
        "",
        "Refitting this class with `fitted_params` on the municipality folds reproduces the "
        f"champion: {refit_check['reproduced_cv_exposure_weighted_mae']:.6f} vs the search's "
        f"{refit_check['search_cv_exposure_weighted_mae']:.6f} "
        f"(abs diff {refit_check['abs_diff']:.2e}, matches: {str(refit_check['matches']).lower()}).",
        "",
        f"## Leaderboard ({len(board)} learners tried)",
        "",
        board_md.to_markdown(index=False, floatfmt=".4f"),
        "",
        "## Reproducibility",
        "",
        "The guarantee is on the **champion**. The leaderboard above is run 1's; the two runs are "
        "compared underneath.",
        "",
        f"| Run | Winner | {PRIMARY_METRIC} | Seconds |",
        "|---|---|---:|---:|",
        *[
            f"| {i + 1} | {r['best_estimator']} | {r['cv_exposure_weighted_mae']:.4f} | {r['elapsed_seconds']} |"
            for i, r in enumerate(runs)
        ],
        "",
        repro_verdict,
        "",
        comparison_section,
    ]) + "\n"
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
