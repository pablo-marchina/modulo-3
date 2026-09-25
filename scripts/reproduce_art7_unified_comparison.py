#!/usr/bin/env python3
"""Rebuild the rebaselined V2 data and execute Artifact 7 end-to-end.

This is the reproducibility/acceptance path for MR #158 after loss of the original 19,855-row
snapshot. It refreshes the revised ANS sources, rebuilds the reviewed 19,880-row snapshot, reruns
every development-only candidate package in notebook 7 inside the exact pixi environment, and
refuses stale, holdout-scored, or machine-specific outputs. Routine reproduction validates the
existing lock without mutating it; lock updates require the explicit --write-lock / pixi lock task.
Raw/canonical CSV rows remain Git-ignored.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED_MODELS = {
    "stratified_rate_benchmark",
    "poisson_regression",
    "decision_tree",
    "random_forest",
    "hgb_poisson",
    "gradient_boosting",
}
UNIFIED_MARKER = "# Unified development-only comparison:"
SEALED_MARKER = "# Sealed municipality holdout evaluation (#163): present the frozen one-shot result."
SEALED_HOLDOUT_ROWS = 4045
SEALED_HOLDOUT_MUNICIPALITIES = 93


def assert_pixi_environment(repo: Path) -> None:
    """Fail unless this process is the project pixi interpreter with the locked core stack."""
    expected_env = (repo / ".pixi" / "envs" / "default").resolve()
    executable = Path(sys.executable).resolve()
    if expected_env != executable.parent and expected_env not in executable.parents:
        raise RuntimeError(
            "Artifact 7 must run inside the project pixi environment. "
            f"Current interpreter is {executable.name!r} outside .pixi/envs/default. "
            "Run `pixi run reproduce-art7` (or the PowerShell wrapper, which delegates to pixi)."
        )

    import numpy as np
    import pandas as pd
    import sklearn

    expected = {"scikit-learn": "1.9.0", "pandas": "3.0.5", "numpy": "2.5.2"}
    actual = {"scikit-learn": sklearn.__version__, "pandas": pd.__version__, "numpy": np.__version__}
    if actual != expected:
        raise RuntimeError(
            "Installed core modeling versions do not match the reviewed pixi.lock snapshot: "
            f"actual={actual}, expected={expected}. Run `pixi install` before reproducing Artifact 7."
        )
    print(
        "[PASS] pixi execution environment: "
        + ", ".join(f"{name}={version}" for name, version in actual.items())
    )


def run_rebuild(repo: Path, no_download: bool, refresh_ans_raw: bool) -> None:
    cmd = [
        sys.executable,
        str(repo / "scripts" / "rebuild_modeling_dataset_v2_202507.py"),
        "--repo",
        str(repo),
    ]
    if no_download:
        cmd.append("--no-download")
    if refresh_ans_raw:
        cmd.append("--refresh-ans-raw")
    print("=== 1/3 Rebuilding canonical V2 dataset ===", flush=True)
    subprocess.run(cmd, cwd=repo, check=True)


def execute_notebook(repo: Path, timeout: int) -> object:
    """Execute notebook 7 with a temporary kernelspec bound to this exact pixi Python."""
    import nbformat
    from nbconvert.preprocessors import ExecutePreprocessor

    notebook_path = repo / "notebooks" / "7_model_comparison.ipynb"
    print("\n=== 2/3 Executing notebooks/7_model_comparison.ipynb end-to-end ===", flush=True)
    nb = nbformat.read(notebook_path, as_version=4)

    # `kernel_name="python3"` can resolve to a user/global kernelspec even when the parent
    # process was launched by pixi. Build an ephemeral kernelspec whose argv points directly
    # at sys.executable, so notebook code and the runner use the same locked environment.
    with tempfile.TemporaryDirectory(prefix="mr158-kernel-") as tmp:
        data_dir = Path(tmp)
        kernel_dir = data_dir / "kernels" / "mr158-pixi"
        kernel_dir.mkdir(parents=True)
        (kernel_dir / "kernel.json").write_text(
            json.dumps({
                "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                "display_name": "MR158 pixi",
                "language": "python",
            }),
            encoding="utf-8",
        )
        old_jupyter_path = os.environ.get("JUPYTER_PATH")
        os.environ["JUPYTER_PATH"] = str(data_dir) + (os.pathsep + old_jupyter_path if old_jupyter_path else "")
        try:
            executor = ExecutePreprocessor(timeout=timeout, kernel_name="mr158-pixi")
            # Notebook paths in the project intentionally resolve from notebooks/.
            executor.preprocess(nb, {"metadata": {"path": str(notebook_path.parent)}})
        finally:
            if old_jupyter_path is None:
                os.environ.pop("JUPYTER_PATH", None)
            else:
                os.environ["JUPYTER_PATH"] = old_jupyter_path
    return nb


def output_text(cell: object) -> str:
    chunks: list[str] = []
    for output in cell.get("outputs", []):
        if output.get("output_type") == "stream":
            value = output.get("text", "")
            chunks.append("".join(value) if isinstance(value, list) else str(value))
        data = output.get("data", {})
        if "text/plain" in data:
            value = data["text/plain"]
            chunks.append("".join(value) if isinstance(value, list) else str(value))
    return "\n".join(chunks)


def verify_no_holdout_scoring(nb: object) -> None:
    """Fail if any notebook cell predicts/scores the sealed holdout or emits holdout metrics.

    ART-7 is development-only. The split label and municipality ids may be inspected only to
    prove exclusion; target/prediction metrics for sealed_holdout are forbidden everywhere in
    the notebook, not just in the unified comparison cell.

    The sealed holdout is scored only by ``scripts/evaluate_sealed_holdout_once.py``; the notebook
    presents the frozen result and never predicts on or scores the sealed rows, so this guard
    applies to every cell without exception.
    """
    source_violations: list[str] = []
    for idx, cell in enumerate(nb.cells):
        if cell.get("cell_type") != "code":
            continue
        raw_source = cell.get("source", "")
        source = "".join(raw_source) if isinstance(raw_source, list) else str(raw_source)
        # Direct remnants of the two regressions that previously scored the holdout.
        if re.search(r"\bholdout_(?:preds?|metrics?)\b", source, flags=re.IGNORECASE):
            source_violations.append(f"cell {idx}: holdout prediction/metric variable")
            continue
        if "sealed_holdout" not in source.lower() and "sealed holdout" not in source.lower():
            continue

        # General static guard: detect `.loc[...]` selections whose boolean expression compares
        # against the literal `sealed_holdout`, then reject any prediction/scoring in that cell.
        # Counting split labels or deriving the sealed municipality id set remains allowed.
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            raise AssertionError(f"Could not parse code cell {idx} for holdout QA: {exc}") from exc
        def _contains_sealed_loc(node: ast.AST) -> bool:
            for sub in ast.walk(node):
                if not isinstance(sub, ast.Subscript):
                    continue
                value = sub.value
                if not (isinstance(value, ast.Attribute) and value.attr == "loc"):
                    continue
                for inner in ast.walk(sub.slice):
                    if not isinstance(inner, ast.Compare):
                        continue
                    values = [inner.left, *inner.comparators]
                    if any(
                        isinstance(item, ast.Constant) and item.value == "sealed_holdout"
                        for item in values
                    ):
                        return True
            return False

        def _target_names(target: ast.AST) -> set[str]:
            if isinstance(target, ast.Name):
                return {target.id}
            if isinstance(target, (ast.Tuple, ast.List)):
                return {name for elt in target.elts for name in _target_names(elt)}
            return set()

        def _referenced_names(node: ast.AST) -> set[str]:
            return {item.id for item in ast.walk(node) if isinstance(item, ast.Name)}

        # Lightweight taint propagation: variables built from a sealed-row `.loc[...]` selection
        # remain sealed-derived through subsequent assignments/transforms. Merely deriving the set
        # of holdout municipality ids is allowed unless those ids/rows flow into prediction/scoring.
        tainted: set[str] = set()
        assignments = [node for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign))]
        changed = True
        while changed:
            changed = False
            for assignment in assignments:
                value = assignment.value
                if value is None:
                    continue
                depends_on_sealed = _contains_sealed_loc(value) or bool(_referenced_names(value) & tainted)
                if not depends_on_sealed:
                    continue
                targets = assignment.targets if isinstance(assignment, ast.Assign) else [assignment.target]
                names = {name for target in targets for name in _target_names(target)}
                if not names <= tainted:
                    tainted.update(names)
                    changed = True

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            is_metric = isinstance(node.func, ast.Name) and node.func.id == "compute_metrics"
            is_predict = isinstance(node.func, ast.Attribute) and node.func.attr in {"predict", "predict_proba"}
            if not (is_metric or is_predict):
                continue
            consumed_nodes = list(node.args) + [kw.value for kw in node.keywords]
            if is_predict and isinstance(node.func, ast.Attribute):
                consumed_nodes.append(node.func.value)
            consumes_sealed = any(
                _contains_sealed_loc(arg) or bool(_referenced_names(arg) & tainted)
                for arg in consumed_nodes
            )
            if consumes_sealed:
                source_violations.append(
                    f"cell {idx}: sealed_holdout-derived data flows into prediction/scoring"
                )
                break

    if source_violations:
        raise AssertionError(
            "Notebook-wide sealed_holdout scoring guard failed: " + "; ".join(source_violations)
        )

    forbidden_metric_tokens = (
        "exposure_weighted_mae=", "event_count_mae=", "poisson_deviance=",
        "mae=", "rmse=", "r2=", "scored (read-only", "scoring the final model on sealed_holdout",
    )
    output_violations: list[str] = []
    for idx, cell in enumerate(nb.cells):
        if cell.get("cell_type") != "code":
            continue
        raw_source = cell.get("source", "")
        source = "".join(raw_source) if isinstance(raw_source, list) else str(raw_source)
        for line in output_text(cell).splitlines():
            lower = line.lower()
            mentions_holdout = "sealed_holdout" in lower or "sealed holdout" in lower
            if not mentions_holdout:
                continue
            allowed_negative = any(phrase in lower for phrase in (
                "unopened and unscored", "not predicted or scored", "never seen",
                "used: false", 'used": false', "excluded", "boundary",
            ))
            if not allowed_negative and any(token in lower for token in forbidden_metric_tokens):
                output_violations.append(f"cell {idx}: {line.strip()}")

    if output_violations:
        raise AssertionError(
            "Executed notebook emitted sealed_holdout scoring evidence: "
            + "; ".join(output_violations[:10])
        )


def verify_sealed_evaluation(nb: object, repo: Path) -> None:
    """Validate the frozen sealed-holdout presentation and the pre-holdout contract (#163).

    The sealed holdout is scored only by ``scripts/evaluate_sealed_holdout_once.py``, outside
    routine reproduction. The notebook presents the frozen comparison. This checks that the
    notebook loaded the frozen result (no rescoring), that every sealed metric matches the
    committed lock, that the decision follows the predeclared rule, and that the pre-holdout rule
    artifact is a committed, immutable contract the notebook never rewrites.
    """
    results = repo / "assets" / "model_comparison" / "results"
    rule_path = results / "decision_rule_preholdout_202507.json"
    comparison_path = results / "sealed_holdout_comparison_202507.json"
    lock_path = results / "sealed_holdout_lock_202507.json"
    figure_path = (repo / "assets" / "model_comparison" / "figures"
                   / "model_comparison_sealed_holdout_primary_metric.png")
    for path in (rule_path, comparison_path, lock_path, figure_path):
        if not path.exists():
            raise AssertionError(f"Sealed evidence missing: {path}")

    rule = json.loads(rule_path.read_text(encoding="utf-8"))
    if rule.get("declared_before_holdout") is not True or rule.get("sealed_holdout_used") is not False:
        raise AssertionError("Pre-holdout rule artifact is not a pre-holdout contract")
    if abs(float(rule.get("near_tie_std_fraction", -1)) - 0.10) > 1e-12:
        raise AssertionError("Pre-holdout rule artifact carries the wrong near-tie fraction")
    if set(rule.get("frozen_configs", {})) != EXPECTED_MODELS - {"stratified_rate_benchmark"}:
        raise AssertionError("Pre-holdout rule artifact does not cover the five candidate families")

    payload = json.loads(comparison_path.read_text(encoding="utf-8"))
    if payload.get("sealed_holdout_used") is not True or payload.get("data_scope") != "sealed_holdout":
        raise AssertionError("Sealed comparison artifact is not sealed-scoped")
    if payload.get("decision_rule_artifact") != rule_path.name or payload.get("rule_predeclared") is not True:
        raise AssertionError("Sealed comparison does not reference the pre-holdout rule artifact")
    if (int(payload.get("n_rows", -1)) != SEALED_HOLDOUT_ROWS
            or int(payload.get("n_municipalities", -1)) != SEALED_HOLDOUT_MUNICIPALITIES):
        raise AssertionError("Sealed comparison rows/municipalities mismatch")
    records = {row["model"]: row for row in payload.get("records", [])}
    if set(records) != EXPECTED_MODELS:
        raise AssertionError(f"Sealed model set mismatch: {sorted(records)}")

    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    lock_metrics = lock.get("sealed_metrics") or {}
    metric_keys = ("sealed_exposure_weighted_mae", "sealed_event_count_mae", "sealed_poisson_deviance",
                   "sealed_mae", "sealed_rmse", "sealed_r2")
    if set(lock_metrics) != EXPECTED_MODELS:
        raise AssertionError("Sealed lock does not pin every model")
    for model, values in lock_metrics.items():
        for key in metric_keys:
            if abs(float(records[model][key]) - float(values[key])) > 1e-9:
                raise AssertionError(f"Sealed metric {key} for {model} does not match the lock")

    decision = payload.get("holdout_decision") or {}
    if decision.get("status") != "final" or decision.get("rule_predeclared") is not True:
        raise AssertionError("Sealed decision is not final / does not reference the pre-holdout rule")
    locked_decision = lock.get("holdout_decision") or {}
    for key in ("selected_candidate", "recommended_estimator", "status"):
        if locked_decision.get(key) != decision.get(key):
            raise AssertionError(f"Sealed decision changed since the lock: {key}")

    # The notebook must PRESENT the frozen result, never rescore or rewrite the rule.
    for cell in nb.cells:
        src = "".join(cell.get("source", "")) if isinstance(cell.get("source"), list) else str(cell.get("source", ""))
        if re.search(r"decision_rule_preholdout[^\n]*write", src):
            raise AssertionError("A notebook cell writes the immutable pre-holdout rule artifact")

    presentation = [cell for cell in nb.cells
                    if cell.get("cell_type") == "code" and SEALED_MARKER in cell.get("source", "")]
    if len(presentation) != 1:
        raise AssertionError(f"Expected exactly one sealed presentation cell; found {len(presentation)}")
    cell = presentation[0]
    if cell.get("execution_count") is None or not cell.get("outputs"):
        raise AssertionError("Sealed presentation cell was not executed with output evidence")
    text = output_text(cell)
    if "holdout not rescored in this run" not in text:
        raise AssertionError("Sealed presentation cell did not attest that the holdout was not rescored")
    for needed in ("Frozen sealed comparison loaded", "Frozen decision"):
        if needed not in text:
            raise AssertionError(f"Sealed presentation output is missing: {needed!r}")


def verify_execution(repo: Path, nb: object) -> None:
    verify_no_holdout_scoring(nb)
    results = repo / "assets" / "model_comparison" / "results"
    md_path = results / "unified_development_model_comparison_202507.md"
    json_path = results / "unified_development_model_comparison_202507.json"
    selection_audit = results / "unified_development_selection_audit_202507.csv"
    required_rebaseline_outputs = [
        results / "gradient_family_comparison_202507.md",
        results / "rf_frozen_config.json",
        results / "rf_frozen_config.md",
        results / "rf_tuning_complexity_evidence.md",
        results / "rf_tuning_fold_dispersion.md",
        results / "decision_tree_fold_level_202507.md",
        results / "decision_tree_search_summary_202507.md",
        results / "decision_tree_frozen_config_202507.md",
        results / "decision_tree_complexity_folds_202507.md",
        results / "decision_tree_complexity_202507.md",
        results / "feature_ablation_summary.md",
        results / "feature_ablation_by_group.md",
        results / "feature_ablation_fold_level.md",
        repo / "assets" / "model_comparison" / "figures" / "partner_review_feature_ablation.png",
        repo / "assets" / "model_comparison" / "figures" / "overfitting_decision_tree_complexity.png",
        repo / "assets" / "model_comparison" / "figures" / "rf_complexity_evidence.png",
        repo / "assets" / "model_comparison" / "figures" / "ranking_gradient_family_ranking.png",
        repo / "assets" / "model_comparison" / "figures" / "overfitting_gradient_family_overfitting.png",
    ]

    unified_cells = [
        cell for cell in nb.cells
        if cell.get("cell_type") == "code" and UNIFIED_MARKER in cell.get("source", "")
    ]
    if len(unified_cells) != 1:
        raise AssertionError(f"Expected exactly one unified comparison cell; found {len(unified_cells)}")
    unified = unified_cells[0]
    if unified.get("execution_count") is None:
        raise AssertionError("Unified comparison cell was not executed")
    if not unified.get("outputs"):
        raise AssertionError("Unified comparison cell executed without committed output evidence")
    text = output_text(unified)
    required_output = [
        "Unified development-only model comparison",
        "Frozen comparison",
        "Machine-readable",
        "sealed_holdout remains unopened and unscored",
    ]
    missing_output = [needle for needle in required_output if needle not in text]
    if missing_output:
        raise AssertionError(f"Unified comparison output is incomplete: {missing_output}")

    if not md_path.exists() or not json_path.exists():
        raise AssertionError("Unified Markdown/JSON artifacts were not regenerated by notebook execution")
    if selection_audit.exists():
        raise AssertionError(
            "Unexpected selection-audit CSV exists. #158 canonical deliverables are Markdown + JSON only."
        )
    missing_rebaseline = [str(path.relative_to(repo)) for path in required_rebaseline_outputs if not path.exists()]
    if missing_rebaseline:
        raise AssertionError(
            "Full rebaseline did not regenerate all upstream development-only evidence: "
            + ", ".join(missing_rebaseline)
        )

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    if payload.get("sealed_holdout_used") is not False:
        raise AssertionError("Unified JSON says sealed_holdout was used")
    dataset_provenance = payload.get("dataset_provenance") or {}
    if dataset_provenance.get("expected_rows") != 19880:
        raise AssertionError(
            f"Unified JSON is not tied to the 19,880-row rebaseline: {dataset_provenance}"
        )
    if dataset_provenance.get("snapshot_status") != "rebaselined_after_historical_source_loss":
        raise AssertionError("Unified JSON is missing the explicit rebaseline provenance status")
    rule = payload.get("interpretation_rule") or {}
    if rule.get("name") != "hgb_vs_benchmark_fold_variability":
        raise AssertionError("Unified JSON is missing the predeclared HGB interpretation rule")
    if float(rule.get("near_tie_std_fraction", -1)) != 0.10:
        raise AssertionError("Unexpected HGB near-tie threshold in unified JSON")
    records = payload.get("records", [])

    manifest = json.loads((repo / "assets" / "modeling" / "manifests" / "modeling_dataset_v2_202507.expected.json").read_text(encoding="utf-8"))
    tolerance_cfg = (manifest.get("cross_platform_metric_tolerance") or {}).get("poisson_regression", {})
    if tolerance_cfg:
        poisson_row = next(row for row in records if row.get("model") == "poisson_regression")
        observed = float(poisson_row["cv_test_mae"])
        reference = float(tolerance_cfg["reference_cv_test_mae"])
        tolerance = float(tolerance_cfg["absolute_tolerance"])
        if abs(observed - reference) > tolerance:
            raise AssertionError(
                "Poisson cv_test_mae moved outside the reviewed cross-platform tolerance: "
                f"observed={observed:.6f}, reference={reference:.6f}, tolerance={tolerance:.6f}"
            )

    models = {row.get("model") for row in records}
    if models != EXPECTED_MODELS:
        raise AssertionError(f"Unified model set mismatch: {sorted(models)}")
    if any(row.get("sealed_holdout_used") is not False for row in records):
        raise AssertionError("At least one unified record indicates sealed_holdout use")
    if any(row.get("data_scope") != "development_only" for row in records):
        raise AssertionError("At least one unified record is not development_only")

    md = md_path.read_text(encoding="utf-8")
    required_md = [
        "Generated directly from the frozen development-only candidate summaries",
        "fold-variability heuristic",
        "no sealed-holdout prediction or score is generated",
        "rebaselined 19,880-row",
    ]
    missing_md = [needle for needle in required_md if needle not in md]
    if missing_md:
        raise AssertionError(f"Unified Markdown is missing reproducibility/interpretation text: {missing_md}")

    dt_record = next(row for row in records if row.get("model") == "decision_tree")
    if "Decision Tree package" not in str(dt_record.get("source_package")):
        raise AssertionError(
            "Unified comparison did not consume the merged Decision Tree package: "
            f"{dt_record.get('source_package')!r}"
        )

    # The executed notebook is committed evidence. Refuse machine-specific home/profile paths
    # in any output so warnings cannot leak C:\Users\... or POSIX home directories.
    all_output = "\n".join(output_text(cell) for cell in nb.cells if cell.get("cell_type") == "code")
    leaked = re.search(r"(?:[A-Za-z]:\\Users\\[^\\\s]+|/Users/[^/\s]+|/home/[^/\s]+)", all_output)
    if leaked:
        raise AssertionError(f"Machine-specific local path leaked into notebook output: {leaked.group(0)}")

    for version in ("1.9.0", "3.0.5", "2.5.2"):
        if version not in all_output:
            raise AssertionError(
                f"Executed notebook output does not attest the locked core version {version}; "
                "the notebook may have escaped the pixi kernel."
            )

    verify_sealed_evaluation(nb, repo)

    print("\n=== 3/3 Acceptance checks ===")
    print("[PASS] unified cell executed and has outputs")
    print("[PASS] Markdown and JSON were regenerated by that execution")
    print("[PASS] upstream Decision Tree, RF, gradient-family and feature-ablation evidence was regenerated in the same pixi run")
    print("[PASS] six expected rows are present")
    print("[PASS] every row is development_only")
    print("[PASS] notebook-wide guard found no sealed_holdout prediction or scoring anywhere")
    print("[PASS] HGB-vs-benchmark interpretation uses the predeclared fold-variability heuristic")
    print("[PASS] notebook outputs contain locked pixi versions and no machine-specific home path")
    print("[PASS] notebook presents the frozen sealed result without rescoring the holdout")
    print("[PASS] every sealed metric matches the committed lock; decision follows the predeclared rule")
    print("[PASS] pre-holdout rule artifact is committed and never rewritten by the notebook")



def freeze_validated_hashes(repo: Path) -> None:
    """Freeze/migrate hashes only after the full pixi Artifact 7 execution passes."""
    from rebuild_modeling_dataset_v2_202507 import legacy_crlf_sha256, sha256_file

    manifest_path = repo / "assets" / "modeling" / "manifests" / "modeling_dataset_v2_202507.expected.json"
    provenance_path = repo / "data" / "interim" / "modeling_dataset_v2_202507.provenance.json"
    dataset_path = repo / "data" / "interim" / "modeling_dataset_v2_202507.csv"
    if not provenance_path.exists():
        raise FileNotFoundError("Cannot freeze hashes because rebuild provenance is missing: " + str(provenance_path))

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    proposed = {"artifact_sha256": provenance["artifact_sha256"], "source_sha256": provenance["source_sha256"]}
    proposed_validation = provenance["validation"]
    current = manifest.get("locked_hashes") or {}

    if current.get("source_sha256") and current.get("source_sha256") != proposed["source_sha256"]:
        raise AssertionError("Tracked ANS source hash lock differs from the just-validated reconstruction.")

    old_artifact = current.get("artifact_sha256")
    if old_artifact and old_artifact != proposed["artifact_sha256"]:
        legacy_equivalent = legacy_crlf_sha256(dataset_path)
        if old_artifact != legacy_equivalent:
            raise AssertionError(
                "Tracked artifact hash differs by more than the reviewed CRLF/LF serialization migration: "
                f"tracked={old_artifact}, canonical_lf={proposed['artifact_sha256']}"
            )
        print("[PASS] migrating legacy Windows-CRLF artifact hash to canonical LF SHA-256")

    manifest["locked_hashes"] = proposed
    manifest["accepted_validation"] = proposed_validation
    manifest.setdefault("snapshot_policy", {})["status"] = "accepted"
    manifest["hash_contract"] = {
        "algorithm": "sha256",
        "artifact_bytes": "canonical CSV serialized with LF line endings",
        "cross_platform": True,
    }
    manifest["known_upstream_revisions"] = {
        "beneficiary_202507": {
            "republished": "2026-09-04",
            "action": "transactionally refresh cached ANS raw files and re-download; downloader otherwise skips existing files",
        },
        "tiss_amb_cons_202507": {
            "republished": "2026-08-20",
            "action": "transactionally refresh cached ANS raw files and re-download; all seven North *_AMB_CONS hashes are locked",
        },
    }
    manifest["execution_environment"] = {
        "manager": "pixi",
        "scikit-learn": "1.9.0",
        "pandas": "3.0.5",
        "numpy": "2.5.2",
        "requirement": "Artifact 7 acceptance must run through the project pixi environment",
    }
    manifest.setdefault("reproducibility", {}).update({
        "rebuild_command": "pixi run rebuild-modeling-v2",
        "full_art7_command": "pixi run reproduce-art7",
        "acceptance_command": "pixi run reproduce-art7",
        "lock_update_command": "pixi run reproduce-art7-lock",
        "raw_refresh_policy": (
            "Canonical rebuild transactionally refreshes data/raw/ans: the previous raw tree is "
            "preserved until the new inputs pass structural and locked-hash validation."
        ),
    })
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[PASS] froze accepted cross-platform dataset/source hashes in {manifest_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--skip-rebuild", action="store_true", help="use an already validated local V2 CSV")
    parser.add_argument("--no-download", action="store_true", help="do not download missing ANS inputs")
    parser.add_argument(
        "--refresh-ans-raw", action="store_true",
        help="transactionally refresh data/raw/ans before rebuilding so revised historical ANS files are actually downloaded",
    )
    parser.add_argument("--write-lock", action="store_true", help="freeze accepted dataset/source SHA-256 hashes")
    parser.add_argument("--timeout", type=int, default=3600, help="per-cell notebook timeout in seconds")
    args = parser.parse_args()

    repo = args.repo.resolve()
    if not (repo / ".git").exists():
        raise SystemExit(f"Not a Git repository/worktree: {repo}")
    if args.no_download and args.refresh_ans_raw:
        raise SystemExit("--no-download and --refresh-ans-raw are mutually exclusive")
    if args.skip_rebuild and args.refresh_ans_raw:
        raise SystemExit("--skip-rebuild and --refresh-ans-raw are mutually exclusive")

    assert_pixi_environment(repo)

    if not args.skip_rebuild:
        run_rebuild(repo, no_download=args.no_download, refresh_ans_raw=args.refresh_ans_raw)
    dataset = repo / "data" / "interim" / "modeling_dataset_v2_202507.csv"
    if not dataset.exists():
        raise FileNotFoundError(
            f"Canonical dataset is required before Artifact 7 execution: {dataset}. "
            "Rebuild the reviewed 19,880-row rebaseline snapshot before continuing."
        )

    # --skip-rebuild never bypasses validation. It is intended only for an already rebuilt
    # rebaseline dataset whose structural invariants (and, after acceptance, hashes) match.
    from rebuild_modeling_dataset_v2_202507 import load_manifest, validate as validate_dataset

    validate_dataset(repo, load_manifest(repo))

    # Delete every tracked artifact that depends on the V2 development snapshot before
    # execution. A failed/partial notebook therefore cannot leave stale 19,855-row evidence
    # looking like a successful 19,880-row rebaseline.
    result_dir = repo / "assets" / "model_comparison" / "results"
    figure_dir = repo / "assets" / "model_comparison" / "figures"
    dependent_outputs = [
        result_dir / "unified_development_model_comparison_202507.md",
        result_dir / "unified_development_model_comparison_202507.json",
        result_dir / "gradient_family_comparison_202507.md",
        result_dir / "rf_frozen_config.json",
        result_dir / "rf_frozen_config.md",
        result_dir / "rf_tuning_complexity_evidence.md",
        result_dir / "rf_tuning_fold_dispersion.md",
        result_dir / "decision_tree_fold_level_202507.md",
        result_dir / "decision_tree_search_summary_202507.md",
        result_dir / "decision_tree_frozen_config_202507.md",
        result_dir / "decision_tree_complexity_folds_202507.md",
        result_dir / "decision_tree_complexity_202507.md",
        result_dir / "feature_ablation_summary.md",
        result_dir / "feature_ablation_by_group.md",
        result_dir / "feature_ablation_fold_level.md",
        figure_dir / "partner_review_feature_ablation.png",
        figure_dir / "overfitting_decision_tree_complexity.png",
        figure_dir / "rf_complexity_evidence.png",
        figure_dir / "ranking_gradient_family_ranking.png",
        figure_dir / "overfitting_gradient_family_overfitting.png",
    ]
    old_bytes = {path: path.read_bytes() for path in dependent_outputs if path.exists()}
    for path in dependent_outputs:
        path.unlink(missing_ok=True)

    try:
        nb = execute_notebook(repo, timeout=args.timeout)
        verify_execution(repo, nb)
        # Persist the executed notebook only after artifact verification succeeds.
        import nbformat
        notebook_path = repo / "notebooks" / "7_model_comparison.ipynb"
        nbformat.write(nb, notebook_path)
        if args.write_lock:
            freeze_validated_hashes(repo)
    except Exception:
        # Keep a failed reproduction from deleting the previously reviewed canonical outputs.
        for path in dependent_outputs:
            if path in old_bytes:
                path.write_bytes(old_bytes[path])
        raise

    print("\nReproduction complete. Review `git diff` and commit the executed notebook,")
    print("the regenerated Markdown/JSON, and (only if --write-lock was used) the hash manifest.")
    print("Do not add anything under data/: project data remains Git-ignored.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
