#!/usr/bin/env python3
"""Freeze the Artifact 7 quantitative release package.

Run once, after the final end-to-end execution of `notebooks/7_model_comparison.ipynb`, on the
commit that is going to be submitted. It never fits, predicts or scores anything. It checks that
the evidence in the repository comes from one clean run on the accepted V2 snapshot, then writes
one manifest that ties every reported number to that snapshot, that run and that commit:

1. The V2 dataset matches the accepted lock (structure, row counts per split and SHA-256), and so
   does every locked ANS source file present on this machine.
2. The committed notebook was executed top to bottom in one session (execution counts 1..N) with
   no stored error.
3. Every headline number (development comparison, feature ablation, sealed-holdout result,
   decision thresholds) is read from its result artifact and traced to the notebook line that
   prints it under its own model context.
4. Every tracked file in the evidence package (results and figures) is fingerprinted, together
   with the environment and the git commit. Git-ignored companions (the `.csv` copies) are left
   out so the manifest names only what a clean checkout has.

The manifest is generated at the release gate, on the submitted commit, not on the feature
branch. Outputs `assets/model_comparison/results/art7_release_manifest_202507.{json,md}`. With
`--check` nothing is written: the committed manifest is compared with the current state instead,
and the command fails if any number, fingerprint or artifact hash differs.

Usage
    pixi run freeze-art7-release
    pixi run python scripts/freeze_art7_release_package.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

REFERENCE_MONTH = "202507"
DATASET = f"modeling_dataset_v2_{REFERENCE_MONTH}.csv"
LOCK = Path("assets/modeling/manifests") / f"modeling_dataset_v2_{REFERENCE_MONTH}.expected.json"
NOTEBOOK = Path("notebooks/7_model_comparison.ipynb")
RESULTS = Path("assets/model_comparison/results")
FIGURES = Path("assets/model_comparison/figures")
MANIFEST_NAME = f"art7_release_manifest_{REFERENCE_MONTH}"
UNIFIED = f"unified_development_model_comparison_{REFERENCE_MONTH}.json"
SEALED = f"sealed_holdout_comparison_{REFERENCE_MONTH}.json"
SEALED_LOCK = f"sealed_holdout_lock_{REFERENCE_MONTH}.json"
RULE = f"decision_rule_preholdout_{REFERENCE_MONTH}.json"
ABLATION_SUMMARY = "feature_ablation_summary.md"
PACKAGES = ("pandas", "numpy", "scikit-learn", "scipy", "matplotlib", "seaborn")
STRUCTURE_KEYS = (
    "rows", "zero_event_rows", "municipalities", "development_rows", "sealed_holdout_rows",
    "development_municipalities", "sealed_holdout_municipalities", "columns",
)
# Fields that legitimately differ between two runs of the same release and are ignored by --check.
RUN_FIELDS = ("run", "git")


class ReleaseError(RuntimeError):
    """The repository state cannot be frozen as a release."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_sha256(path: Path) -> str:
    """SHA-256 with line endings normalized to LF, the dataset lock's hash contract."""
    return sha256_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n"))


def dataset_structure(path: Path) -> dict:
    import pandas as pd

    df = pd.read_csv(path, dtype={"CD_MUNICIPIO_BENEFICIARIO": str})
    groups = df["CD_MUNICIPIO_BENEFICIARIO"]
    dev, sealed = df["split"] == "development", df["split"] == "sealed_holdout"
    return {
        "rows": len(df),
        "zero_event_rows": int((df["claim_count"] == 0).sum()),
        "municipalities": int(groups.nunique()),
        "development_rows": int(dev.sum()),
        "sealed_holdout_rows": int(sealed.sum()),
        "development_municipalities": int(groups[dev].nunique()),
        "sealed_holdout_municipalities": int(groups[sealed].nunique()),
        "columns": list(df.columns),
    }


def verify_dataset(repo: Path, data_root: Path, lock: dict) -> dict:
    path = data_root / DATASET
    if not path.exists():
        raise ReleaseError(f"{DATASET} not found under {data_root}; rebuild it with `pixi run rebuild-modeling-v2`.")
    observed = dataset_structure(path)
    observed["artifact_sha256"] = canonical_sha256(path)
    expected = {k: lock["accepted_validation"][k] for k in STRUCTURE_KEYS}
    expected["artifact_sha256"] = lock["locked_hashes"]["artifact_sha256"]
    diff = {k: {"observed": observed[k], "expected": expected[k]} for k in expected if observed[k] != expected[k]}
    if diff:
        raise ReleaseError("V2 dataset does not match the accepted lock: " + json.dumps(diff, default=str)[:2000])

    sources = lock["locked_hashes"].get("source_sha256", {})
    present = {rel: repo / rel for rel in sources if (repo / rel).exists()}
    bad = [rel for rel, p in present.items() if canonical_sha256(p) != sources[rel] and sha256_file(p) != sources[rel]]
    if bad:
        raise ReleaseError(f"{len(bad)} locked ANS source file(s) differ from the lock: {bad[:5]}")
    return {
        "artifact": DATASET,
        "reference_month": lock["reference_month"],
        "snapshot_status": lock["snapshot_policy"]["status"],
        "lock": LOCK.as_posix(),
        **{k: observed[k] for k in STRUCTURE_KEYS if k != "columns"},
        "columns": observed["columns"],
        "artifact_sha256": observed["artifact_sha256"],
        "artifact_sha256_matches_lock": True,
        "locked_source_files": len(sources),
        "locked_source_files_verified": len(present),
        "locked_source_files_absent_here": len(sources) - len(present),
    }


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load_notebook(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cell_text(value) -> str:
    return "".join(value) if isinstance(value, list) else str(value or "")


def verify_notebook(nb: dict) -> dict:
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    counts = [c.get("execution_count") for c in code]
    errors = [i for i, c in enumerate(code) if any(o.get("output_type") == "error" for o in c.get("outputs", []))]
    if counts != list(range(1, len(code) + 1)):
        raise ReleaseError(
            "notebook was not executed top to bottom in one session: execution counts are "
            f"{counts}. Run it again with nbconvert --execute before freezing."
        )
    if errors:
        raise ReleaseError(f"notebook stores error outputs in code cells {errors}")
    return {"path": NOTEBOOK.as_posix(), "code_cells": len(code), "execution_counts": f"1..{len(code)}",
            "error_outputs": 0}


def notebook_outputs(nb: dict) -> list[dict]:
    """Printed text of every code cell, with the section heading it sits under."""
    heading, rows = "", []
    for index, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "markdown":
            for line in cell_text(cell["source"]).splitlines():
                if line.startswith("#"):
                    heading = line.lstrip("#").strip()
                    break
            continue
        parts = []
        for out in cell.get("outputs", []):
            parts.append(cell_text(out.get("text")))
            data = out.get("data", {})
            for mime in ("text/plain", "text/markdown", "text/html"):
                parts.append(cell_text(data.get(mime)))
        rows.append({"cell_index": index, "cell_id": cell.get("id"), "section": heading, "text": "\n".join(parts)})
    return rows


def _value_tokens(value: float) -> set[str]:
    return {f"{value:.4f}", f"{value:.6f}", f"{value:.3f}"}


def trace(value: float, outputs: list[dict], context: list[str]) -> dict | None:
    """First printed notebook line that carries `value` together with its context.

    The value is matched as a whole number (`(?<![\\d.])...(?![\\d])`), so `1.1388` is not found
    inside `11.1388`, and the line must also contain every token in `context` (the model, plus the
    dropped feature group for an ablation row). That ties the number to the row it belongs to
    instead of to any cell that happens to print the same decimal string.
    """
    contexts = [c for c in context if c]
    for row in outputs:
        for line in row["text"].splitlines():
            if not any(re.search(rf"(?<![\d.]){re.escape(t)}(?![\d])", line) for t in _value_tokens(value)):
                continue
            if all(c in line for c in contexts):
                return {"cell_index": row["cell_index"], "cell_id": row["cell_id"], "section": row["section"]}
    return None


def read_markdown_table(path: Path) -> list[dict]:
    """Parse a GitHub-style markdown table (header, separator, data rows) into a list of dicts."""
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip().startswith("|")]
    if len(lines) < 2:
        raise ReleaseError(f"{path.name} is not a markdown table")
    header = [h.strip() for h in lines[0].strip().strip("|").split("|")]
    rows = []
    for line in lines[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == len(header):
            rows.append(dict(zip(header, cells)))
    if not rows:
        raise ReleaseError(f"{path.name} has no data rows")
    return rows


def collect_numbers(results: Path, outputs: list[dict]) -> list[dict]:
    unified = json.loads((results / UNIFIED).read_text(encoding="utf-8"))
    sealed_lock = json.loads((results / SEALED_LOCK).read_text(encoding="utf-8"))
    rule = json.loads((results / RULE).read_text(encoding="utf-8"))
    ablation = read_markdown_table(results / ABLATION_SUMMARY)
    numbers = []

    def add(quantity, model, value, artifact, scope, context):
        numbers.append({
            "quantity": quantity, "model": model, "value": value, "reported": f"{value:.4f}",
            "scope": scope, "artifact": (RESULTS / artifact).as_posix(),
            "printed_by": trace(value, outputs, context),
        })

    for rec in unified["records"]:
        for key in ("cv_test_mae", "cv_mae_std", "cv_train_mae", "train_validation_gap", "delta_vs_benchmark"):
            if rec["role"] == "benchmark" and key == "delta_vs_benchmark":
                continue
            add(key, rec["model"], float(rec[key]), UNIFIED, "development_only", [rec["model"]])
    for model, metrics in sealed_lock["sealed_metrics"].items():
        for key in ("sealed_exposure_weighted_mae", "sealed_event_count_mae", "sealed_poisson_deviance"):
            add(key, model, float(metrics[key]), SEALED_LOCK, "sealed_holdout", [model])
    fraction = float(rule["near_tie_std_fraction"])
    for model, std in rule["development_cv_mae_std"].items():
        add("decision_threshold", model, fraction * float(std), RULE, "development_only", [model])
    for row in ablation:
        for key in ("full_mae", "delta_mae_mean", "delta_mae_std", "pct_change_mae",
                    "delta_event_count_mae", "delta_poisson_deviance"):
            add(f"ablation_{key}", row["model"], float(row[key]), ABLATION_SUMMARY, "development_only",
                [row["model"], row["dropped_group"]])
    return numbers


def frozen_configs(results: Path) -> dict:
    unified = json.loads((results / UNIFIED).read_text(encoding="utf-8"))
    sealed = json.loads((results / SEALED).read_text(encoding="utf-8"))
    dev = {r["model"]: r["params"] for r in unified["records"] if r["role"] == "candidate"}
    if dev != sealed["frozen_configs"]:
        raise ReleaseError(
            "frozen configurations differ between the development comparison and the sealed "
            f"evaluation: {dev} vs {sealed['frozen_configs']}"
        )
    return {
        "configs": dev,
        "selection_metric": unified["records"][0]["selection_metric"],
        "validation_protocol": unified["validation_protocol"],
        "development_sealed_holdout_used": unified["sealed_holdout_used"],
        "recommended_estimator": sealed["holdout_decision"]["recommended_estimator"],
        "selected_candidate": sealed["holdout_decision"]["selected_candidate"],
        "decision_rule_artifact": (RESULTS / RULE).as_posix(),
    }


def inventory(repo: Path) -> list[dict]:
    """Fingerprint the tracked evidence files under results and figures.

    Only tracked files enter the manifest: the `.csv` companions are git-ignored, so listing them
    would name files a clean checkout does not have and break the release check.
    """
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "--", RESULTS.as_posix(), FIGURES.as_posix()],
        cwd=repo, capture_output=True, text=True, check=True,
    ).stdout.split("\0")
    files = []
    for rel in sorted(tracked):
        if not rel or MANIFEST_NAME in Path(rel).name or "/_smoke/" in f"/{rel}":
            continue
        path = repo / rel
        if path.is_file():
            files.append({"path": rel, "sha256": canonical_sha256(path) if path.suffix in {".md", ".json", ".csv"} else sha256_file(path)})
    return files


def environment(repo: Path) -> dict:
    packages = {}
    for name in PACKAGES:
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    lock = repo / "pixi.lock"
    return {
        "python": platform.python_version(),
        "packages": packages,
        "pixi_lock_sha256": canonical_sha256(lock) if lock.exists() else None,
        "pixi_environment": ".pixi" in sys.prefix,
    }


def git_state(repo: Path) -> dict:
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()

    dirty = [line[3:] for line in git("status", "--porcelain", "--untracked-files=no").splitlines()]
    return {"commit": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"), "dirty_files": dirty}


def build(repo: Path, data_root: Path) -> dict:
    lock = json.loads((repo / LOCK).read_text(encoding="utf-8"))
    nb = load_notebook(repo / NOTEBOOK)
    dataset = verify_dataset(repo, data_root, lock)
    notebook = verify_notebook(nb)
    numbers = collect_numbers(repo / RESULTS, notebook_outputs(nb))
    untraced = [f"{n['model']} {n['quantity']} {n['reported']}" for n in numbers if n["printed_by"] is None]
    if untraced:
        raise ReleaseError(f"{len(untraced)} reported number(s) are not printed by the notebook: {untraced[:10]}")
    return {
        "artifact": "art7_release_manifest",
        "reference_month": REFERENCE_MONTH,
        "purpose": "every Artifact 7 number, tied to one dataset snapshot, one notebook run and one commit",
        "run": {"frozen_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
        "git": git_state(repo),
        "environment": environment(repo),
        "dataset": dataset,
        "notebook": notebook,
        "models": frozen_configs(repo / RESULTS),
        "numbers": numbers,
        "artifacts": inventory(repo),
    }


def render_markdown(m: dict) -> str:
    d, env = m["dataset"], m["environment"]
    lines = [
        "# Artifact 7 release manifest",
        "",
        "> Generated by `scripts/freeze_art7_release_package.py` from the committed notebook run and result "
        "artifacts. It fits, predicts and scores nothing; every number below is read from its artifact and "
        "traced to the notebook cell that prints it.",
        "",
        "## Snapshot and run",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Reference month | {d['reference_month']} |",
        f"| Dataset | `{d['artifact']}` ({d['snapshot_status']} lock `{d['lock']}`) |",
        f"| Rows / zero-event rows | {d['rows']:,} / {d['zero_event_rows']:,} |",
        f"| Development rows / municipalities | {d['development_rows']:,} / {d['development_municipalities']} |",
        f"| Sealed-holdout rows / municipalities | {d['sealed_holdout_rows']:,} / {d['sealed_holdout_municipalities']} |",
        f"| Dataset SHA-256 (LF) | `{d['artifact_sha256']}` (matches lock) |",
        f"| Locked ANS sources verified here | {d['locked_source_files_verified']} of {d['locked_source_files']} |",
        f"| Notebook | `{m['notebook']['path']}`, {m['notebook']['code_cells']} code cells, counts {m['notebook']['execution_counts']}, no stored errors |",
        f"| Generated from commit | `{m['git']['commit']}` ({m['git']['branch']}) |",
        f"| Frozen at (UTC) | {m['run']['frozen_at_utc']} |",
        f"| Python / pixi.lock SHA-256 | {env['python']} / `{env['pixi_lock_sha256']}` |",
        "| Packages | " + ", ".join(f"{k} {v}" for k, v in env["packages"].items()) + " |",
        "",
        "## Frozen configurations",
        "",
        f"Selection metric `{m['models']['selection_metric']}`, {m['models']['validation_protocol']}. "
        f"Recommended estimator: `{m['models']['recommended_estimator']}`; selected tuned candidate: "
        f"`{m['models']['selected_candidate'] or 'none'}`.",
        "",
        "| Model | Configuration |",
        "|---|---|",
        *[f"| {k} | `{json.dumps(v)}` |" for k, v in m["models"]["configs"].items()],
        "",
        "## Reported numbers",
        "",
        "| Scope | Model | Quantity | Value | Artifact | Printed by (notebook section) |",
        "|---|---|---|---:|---|---|",
    ]
    for n in m["numbers"]:
        where = n["printed_by"]
        lines.append(
            f"| {n['scope']} | {n['model']} | {n['quantity']} | {n['reported']} | `{Path(n['artifact']).name}` | "
            f"{where['section']} (cell {where['cell_index']}) |"
        )
    lines += ["", f"## Evidence package ({len(m['artifacts'])} files)", "", "| File | SHA-256 |", "|---|---|"]
    lines += [f"| `{a['path']}` | `{a['sha256'][:16]}…` |" for a in m["artifacts"]]
    return "\n".join(lines) + "\n"


def comparable(m: dict) -> dict:
    return {k: v for k, v in m.items() if k not in RUN_FIELDS}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--data-root", type=Path, default=None, help="folder holding the V2 CSV (default: <repo>/data/interim)")
    parser.add_argument("--check", action="store_true", help="compare with the committed manifest instead of writing")
    parser.add_argument("--allow-dirty", action="store_true", help="freeze even with uncommitted tracked changes")
    args = parser.parse_args()
    repo = args.repo.resolve()
    data_root = (args.data_root or repo / "data" / "interim").resolve()
    out_json = repo / RESULTS / f"{MANIFEST_NAME}.json"

    try:
        manifest = build(repo, data_root)
        if args.check:
            if not out_json.exists():
                raise ReleaseError(f"no committed manifest at {out_json.relative_to(repo)}; run without --check first")
            committed = json.loads(out_json.read_text(encoding="utf-8"))
            if comparable(committed) != comparable(manifest):
                changed = sorted(k for k in comparable(manifest) if committed.get(k) != manifest.get(k))
                raise ReleaseError(f"current evidence differs from the committed release manifest in: {changed}")
            print(f"[PASS] evidence matches the committed release manifest (frozen from {committed['git']['commit'][:12]})")
            return 0
        dirty = [f for f in manifest["git"]["dirty_files"] if MANIFEST_NAME not in f]
        if dirty and not args.allow_dirty:
            raise ReleaseError(
                f"{len(dirty)} tracked file(s) have uncommitted changes {dirty[:5]}; commit the release "
                "run first so the manifest can name the commit that produced it."
            )
    except ReleaseError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1

    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_json.with_suffix(".md").write_text(render_markdown(manifest), encoding="utf-8")
    d = manifest["dataset"]
    print(f"[PASS] dataset {d['artifact']} matches the accepted lock ({d['rows']:,} rows, sha256 {d['artifact_sha256'][:12]})")
    print(f"[PASS] notebook executed top to bottom ({manifest['notebook']['execution_counts']}), no stored errors")
    print(f"[PASS] {len(manifest['numbers'])} reported numbers traced to printed notebook outputs")
    print(f"[PASS] {len(manifest['artifacts'])} evidence files fingerprinted")
    print(f"wrote {out_json.relative_to(repo)} and {out_json.with_suffix('.md').relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
