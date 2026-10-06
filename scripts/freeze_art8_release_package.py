#!/usr/bin/env python3
"""Freeze the Artifact 8 final-model release package.

Run once, after the full run of `notebooks/8_final_model.ipynb` is committed, on the commit that is
tagged `art8-evidence`. It never fits, predicts or scores anything. It checks that the evidence in
the repository carries one clean full run of the notebook on the out-of-time lock, then writes one
manifest that ties every reported number to that lock, that run and that commit. What the check proves
depends on `--verify-execution`: without it, the committed notebook is shown to look like a clean run
whose printed numbers match the lock, which a hand-edited file could imitate; with it, the notebook is
also re-run in a temporary folder and the fresh run must be clean and print the same numbers, which
backs the committed outputs with a real execution. `freeze-art8-release` always uses it.

1. The lock chain holds: the pre-registration, the sensitivity declaration and the AutoML search
   match the hashes the out-of-time lock recorded, and the final decision record names that same
   lock.
2. The committed notebook shows one top-to-bottom run (execution counts 1..N) with no stored error,
   no stderr, no partner market-share column and no Styler representation, and, with
   `--verify-execution`, a fresh re-run of it passes the same checks.
3. Every headline number (the margin, each candidate's pooled and monthly error, the three kept-apart
   evidence values, the operational checks) is read from the lock or the decision record and traced
   to the notebook line that prints it, under its own candidate or label.
4. Every tracked file under `assets/final_model/` is fingerprinted, together with the notebook,
   the environment and the git commit. Git-ignored files (the monthly panel builds, the operational
   prediction base) are left out, so the manifest names only what a clean checkout has.

The monthly panel files are rebuilt per machine and hash differently on each, so this script does not
verify them; the lock already records them and states why.

Outputs `assets/final_model/art8_release_manifest_2025.{json,md}`. With `--check` nothing is written:
the committed manifest is compared with the current state instead, and the command fails if any
number, fingerprint or hash differs. Run `--check` on the tag, before outputs are cleared for
publication, not on `main`. `--require-commit` pins it to that tag: the frozen commit must be an
ancestor of HEAD and only the manifest may have changed since. The run time, the commit and the
environment are recorded but not compared, so `--check` also works outside the pixi task.

Usage
    pixi run freeze-art8-release      # includes --verify-execution
    pixi run check-art8-release       # includes --require-commit
    python scripts/freeze_art8_release_package.py --selftest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "qa"))
import notebook8_checks as nb8  # noqa: E402

FINAL = Path("assets/final_model")
NOTEBOOK = nb8.NOTEBOOK
LOCK = FINAL / "out_of_time_lock_2025.json"
DECISION = FINAL / "final_model_decision_art8.json"
MANIFEST_NAME = "art8_release_manifest_2025"
# Files the lock records by hash, keyed by the lock's own field names.
LOCK_INPUTS = {
    "preregistration": FINAL / "preregistration_art8.json",
    "sensitivity_declaration": FINAL / "sensitivity_declaration_art8.json",
    "automl_search": FINAL / "automl_search_202507.json",
}
PACKAGES = ("pandas", "numpy", "scikit-learn", "scipy", "matplotlib", "tabulate")
# Fields that legitimately differ between two runs of the same release and are ignored by --check.
RUN_FIELDS = ("run", "git", "environment")
# What the notebook labels the three kept-apart evidence rows, in decision-record order.
EVIDENCE_LABELS = {
    "development_out_of_fold": "Development, out of fold",
    "sealed_municipality_holdout": "Sealed municipality holdout",
    "out_of_time_aug_dec_2025": "Out of time, Aug-Dec 2025",
}


class ReleaseError(RuntimeError):
    """The repository state cannot be frozen as a release."""


def sha256_lf(path: Path) -> str:
    """SHA-256 with line endings normalized to LF, the lock's hash contract."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def read_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ReleaseError(f"{Path(path).name} not found: the evidence this freeze reads is incomplete") from None
    except json.JSONDecodeError as exc:
        raise ReleaseError(f"{Path(path).name} is not valid JSON: {exc}") from None


# --------------------------------------------------------------------------
# 1. the lock chain
# --------------------------------------------------------------------------

def verify_chain(repo: Path) -> dict:
    lock_path = repo / LOCK
    if not lock_path.exists():
        raise ReleaseError(f"{LOCK} not found: the out-of-time test has not run on this checkout.")
    lock, decision = read_json(lock_path), read_json(repo / DECISION)
    bad = []
    files = {}
    for name, rel in LOCK_INPUTS.items():
        recorded = lock[name]["sha256_lf"]
        actual = sha256_lf(repo / rel)
        files[name] = {"path": rel.as_posix(), "sha256_lf": actual}
        if actual != recorded:
            bad.append(f"{name}: {rel.as_posix()} hashes to {actual[:12]}, the lock recorded {recorded[:12]}")
    lock_hash = sha256_lf(lock_path)
    named = decision["decision"]["lock"]["sha256_lf"]
    if named != lock_hash:
        bad.append(f"the decision record names lock {named[:12]}, the lock on disk hashes to {lock_hash[:12]}")
    if bad:
        raise ReleaseError("the lock chain is broken: " + "; ".join(bad))
    return {
        "lock": {"path": LOCK.as_posix(), "sha256_lf": lock_hash, "created_utc": lock["created_utc"],
                 "written_on_commit": lock["git"]["commit"]},
        "decision_record": {"path": DECISION.as_posix(), "sha256_lf": sha256_lf(repo / DECISION),
                            "names_this_lock": True},
        "inputs": files,
        "months_scored": lock["decision"]["months"],
        "months_blocked": [b["month"] for b in lock["blocked_months"]],
    }


# --------------------------------------------------------------------------
# 2. the notebook
# --------------------------------------------------------------------------

def verify_notebook(repo: Path, nb: dict, rel: Path = NOTEBOOK) -> dict:
    findings = nb8.check_notebook(nb, require_executed=True)
    failed = [f"{name}: {detail}" + (f" {items[:3]}" if items else "")
              for name, status, detail, items in findings if status != nb8.PASS]
    if failed:
        raise ReleaseError("the notebook is not a clean full run: " + "; ".join(failed))
    cells = nb8.code_cells(nb)
    return {"path": rel.as_posix(), "sha256_lf": sha256_lf(repo / rel), "code_cells": len(cells),
            "execution_counts": f"1..{len(cells)}", "error_outputs": 0, "checks_passed": [f[0] for f in findings]}


def printed_rows(nb: dict) -> list[dict]:
    """Printed text of every code cell, with the section heading it sits under."""
    heading, rows = "", []
    for index, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "markdown":
            for line in nb8.join(cell["source"]).splitlines():
                if line.startswith("#"):
                    heading = line.lstrip("#").strip()
                    break
            continue
        rows.append({"cell_index": index, "cell_id": cell.get("id"), "section": heading, "text": nb8.output_text(cell)})
    return rows


# --------------------------------------------------------------------------
# 3. every reported number, traced to the line that prints it
# --------------------------------------------------------------------------

def tokens(value) -> list[str]:
    if isinstance(value, bool):
        return [str(value)]
    if isinstance(value, int):
        return [f"{value:,}", str(value)]
    found = [f"{value:.4f}", f"{value:.6f}", f"{value:.3f}", f"{value:.1e}"]
    if float(value).is_integer():
        found += [str(int(value)), f"{int(value):,}"]
    return found


def trace(value, rows: list[dict], context: list[str]) -> dict | None:
    """First printed line that carries `value` as a whole number together with every context token.

    `1.1388` is not found inside `11.1388`, and the line must also contain the candidate or label the
    value belongs to, so a number is tied to its own row instead of to any cell that happens to
    print the same digits.
    """
    wanted = [c for c in context if c]
    for row in rows:
        for line in row["text"].splitlines():
            if not any(re.search(rf"(?<![\d.]){re.escape(t)}(?![\d])", line) for t in tokens(value)):
                continue
            if all(c in line for c in wanted):
                return {"cell_index": row["cell_index"], "cell_id": row["cell_id"], "section": row["section"]}
    return None


def collect_numbers(repo: Path, rows: list[dict]) -> list[dict]:
    lock, decision = read_json(repo / LOCK), read_json(repo / DECISION)
    d = decision["decision"]
    evidence = decision["evaluation_version"]["evidence_kept_apart"]
    checks = decision["operational_version"]["prediction_base"]["checks"]
    out = []

    def add(quantity, subject, value, artifact, context):
        out.append({"quantity": quantity, "subject": subject, "value": value, "artifact": artifact.as_posix(),
                    "printed_by": trace(value, rows, context)})

    add("margin", "decision rule", d["margin"], DECISION, ["Margin"])
    for name, rec in d["challengers"].items():
        add("pooled_mae", name, rec["pooled"], DECISION, [name])
        add("improvement_over_table", name, rec["improvement"], DECISION, [name])
    for key, label in EVIDENCE_LABELS.items():
        field = "exposure_weighted_mae_pooled" if key.startswith("out_of_time") else "exposure_weighted_mae"
        add("exposure_weighted_mae", label, evidence[key][field], DECISION, [label])
    primary = [r for r in lock["results"] if r["metric"] == "exposure_weighted_mae"
               and r["population"] == "all" and r["service"] == "all"]
    for r in primary:
        add(f"mae_{r['month']}", r["candidate"], r["value"], LOCK, [r["candidate"]])
    add("operational_rows", "prediction base", checks["rows"], DECISION, ["rows"])
    add("operational_strata", "prediction base", checks["strata"], DECISION, ["strata"])
    add("operational_conservation_gap", "prediction base", checks["max_stratum_conservation_gap"], DECISION,
        ["conservation gap"])
    add("operational_expected_events", "prediction base", int(checks["total_expected_events"]), DECISION,
        ["expected events"])
    add("operational_observed_claims", "prediction base", int(checks["total_observed_claims"]), DECISION,
        ["observed claims"])
    return out


# --------------------------------------------------------------------------
# 4. inventory, environment, git
# --------------------------------------------------------------------------

def inventory(repo: Path) -> list[dict]:
    """Fingerprint the tracked files under `assets/final_model/`.

    Only tracked files enter the manifest: the git-ignored companions would name files a clean
    checkout does not have and break the release check.
    """
    tracked = subprocess.run(["git", "ls-files", "-z", "--", FINAL.as_posix()], cwd=repo,
                             capture_output=True, text=True, check=True).stdout.split("\0")
    files = []
    for rel in sorted(tracked):
        if not rel or MANIFEST_NAME in Path(rel).name:
            continue
        path = repo / rel
        if not path.is_file():
            raise ReleaseError(f"{rel} is tracked by git but missing from the working tree")
        text = path.suffix in {".md", ".json", ".csv", ".txt"}
        files.append({"path": rel, "sha256": sha256_lf(path) if text else hashlib.sha256(path.read_bytes()).hexdigest()})
    return files


def environment(repo: Path) -> dict:
    packages = {}
    for name in PACKAGES:
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    lock = repo / "pixi.lock"
    return {"python": platform.python_version(), "packages": packages,
            "pixi_lock_sha256": sha256_lf(lock) if lock.exists() else None,
            "pixi_environment": ".pixi" in sys.prefix}


def git_state(repo: Path) -> dict:
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()

    dirty = [line[3:] for line in git("status", "--porcelain", "--untracked-files=no").splitlines()]
    return {"commit": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"), "dirty_files": dirty}


def verify_fresh_run(repo: Path, rel: Path) -> int:
    """Re-run the notebook in a temporary folder; the fresh copy must be clean and print every number."""
    code, fresh, message = nb8.execute_notebook(repo / rel, repo)
    if fresh is None:
        raise ReleaseError(f"the notebook could not be re-run: {message}")
    findings = nb8.check_notebook(fresh, require_executed=True)
    failed = [f"{name}: {detail}" for name, status, detail, _ in findings if status != nb8.PASS]
    if code != 0 or failed:
        raise ReleaseError("the fresh re-run of the notebook is not clean: " + "; ".join(failed or [message]))
    untraced = [f"{n['subject']} {n['quantity']}" for n in collect_numbers(repo, printed_rows(fresh)) if n["printed_by"] is None]
    if untraced:
        raise ReleaseError(f"{len(untraced)} reported number(s) are not printed by a fresh re-run: {untraced[:10]}")
    return len(nb8.code_cells(fresh))


def build(repo: Path, notebook: Path | None = None, verify_execution: bool = False) -> dict:
    """Verify everything and assemble the manifest. Any missing file or field is a ReleaseError, so the
    release gate always fails with a message instead of a stack trace."""
    try:
        return _build(repo, notebook, verify_execution)
    except (KeyError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        raise ReleaseError(f"an input the freeze needs is missing or malformed: {type(exc).__name__}: {exc}") from None


def _build(repo: Path, notebook: Path | None, verify_execution: bool) -> dict:
    chain = verify_chain(repo)
    rel = notebook or NOTEBOOK
    nb = nb8.load_notebook(repo / rel)
    notebook_block = verify_notebook(repo, nb, rel)
    numbers = collect_numbers(repo, printed_rows(nb))
    untraced = [f"{n['subject']} {n['quantity']} {n['value']}" for n in numbers if n["printed_by"] is None]
    if untraced:
        raise ReleaseError(f"{len(untraced)} reported number(s) are not printed by the notebook: {untraced[:10]}")
    fresh_cells = verify_fresh_run(repo, rel) if verify_execution else None
    decision = read_json(repo / DECISION)["decision"]
    return {
        "artifact": "art8_release_manifest",
        "purpose": "every Artifact 8 number, tied to one out-of-time lock, one notebook run and one commit",
        "run": {"frozen_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "fresh_run_verified": verify_execution, "fresh_run_code_cells": fresh_cells},
        "git": git_state(repo),
        "environment": environment(repo),
        "lock_chain": chain,
        "decision": {"selected_estimator": decision["selected_estimator"], "margin": decision["margin"],
                     "required_wins": decision["required_wins"], "months": decision["months"],
                     "reason": decision["reason"]},
        "notebook": notebook_block,
        "numbers": numbers,
        "artifacts": inventory(repo),
    }


def render_markdown(m: dict) -> str:
    chain, env, nb = m["lock_chain"], m["environment"], m["notebook"]
    lines = [
        "# Artifact 8 release manifest",
        "",
        "> Generated by `scripts/freeze_art8_release_package.py` from the committed notebook run and the "
        "out-of-time lock. It fits, predicts and scores nothing; every number below is read from its artifact "
        "and traced to the notebook cell that prints it.",
        "",
        "## Lock chain and run",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Selected estimator | `{m['decision']['selected_estimator']}` ({m['decision']['reason']}) |",
        f"| Decision margin / wins required | {m['decision']['margin']:.6f} / {m['decision']['required_wins']} of {len(m['decision']['months'])} |",
        f"| Out-of-time lock | `{chain['lock']['path']}`, SHA-256 (LF) `{chain['lock']['sha256_lf']}` |",
        f"| Lock written | {chain['lock']['created_utc']} on commit `{chain['lock']['written_on_commit'][:12]}` |",
        f"| Months scored / blocked | {', '.join(chain['months_scored'])} / {', '.join(chain['months_blocked']) or 'none'} |",
        f"| Decision record names this lock | {chain['decision_record']['names_this_lock']} |",
        f"| Notebook | `{nb['path']}`, {nb['code_cells']} code cells, counts {nb['execution_counts']}, SHA-256 (LF) `{nb['sha256_lf'][:16]}…` |",
        f"| Generated from commit | `{m['git']['commit']}` ({m['git']['branch']}) |",
        f"| Frozen at (UTC) | {m['run']['frozen_at_utc']} |",
        f"| Fresh re-run verified at freeze | {'yes' if m['run']['fresh_run_verified'] else 'no, the committed outputs were checked but not re-executed'} |",
        f"| Python / pixi.lock SHA-256 | {env['python']} / `{env['pixi_lock_sha256']}` |",
        "| Packages | " + ", ".join(f"{k} {v}" for k, v in env["packages"].items()) + " |",
        "",
        "## Inputs the lock records",
        "",
        "| Input | File | SHA-256 (LF) |",
        "|---|---|---|",
        *[f"| {k} | `{v['path']}` | `{v['sha256_lf'][:16]}…` |" for k, v in chain["inputs"].items()],
        "",
        "## Reported numbers",
        "",
        "| Quantity | Subject | Value | Artifact | Printed by (notebook section) |",
        "|---|---|---:|---|---|",
    ]
    for n in m["numbers"]:
        where = n["printed_by"]
        value = f"{n['value']:,}" if isinstance(n["value"], int) else f"{n['value']:.6g}"
        lines.append(f"| {n['quantity']} | {n['subject']} | {value} | `{Path(n['artifact']).name}` | "
                     f"{where['section']} (cell {where['cell_index']}) |")
    lines += ["", f"## Evidence package ({len(m['artifacts'])} files)", "", "| File | SHA-256 |", "|---|---|"]
    lines += [f"| `{a['path']}` | `{a['sha256'][:16]}…` |" for a in m["artifacts"]]
    return "\n".join(lines) + "\n"


def comparable(m: dict) -> dict:
    return {k: v for k, v in m.items() if k not in RUN_FIELDS}


# --------------------------------------------------------------------------
# freeze and check
# --------------------------------------------------------------------------

def git_out(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()


def verify_commit_pin(repo: Path, committed: dict) -> None:
    """The commit the manifest was frozen from must be an ancestor of HEAD, and nothing but the manifest
    itself may have changed since. This pins `--check` to the tagged state: without it, any commit that
    happens to hold the same evidence bytes would pass."""
    recorded = committed["git"]["commit"]
    head = git_out(repo, "rev-parse", "HEAD")
    if recorded == head:
        return
    if subprocess.run(["git", "merge-base", "--is-ancestor", recorded, head], cwd=repo).returncode != 0:
        raise ReleaseError(f"the manifest was frozen from {recorded[:12]}, which is not an ancestor of HEAD {head[:12]}")
    changed = [f for f in git_out(repo, "diff", "--name-only", recorded, head).splitlines() if MANIFEST_NAME not in f]
    if changed:
        raise ReleaseError(f"{len(changed)} file(s) changed after the frozen commit {recorded[:12]}: {changed[:5]}")


def check_release(repo: Path, notebook: Path | None, require_commit: bool, verify_execution: bool) -> dict:
    out_json = repo / FINAL / f"{MANIFEST_NAME}.json"
    if not out_json.exists():
        raise ReleaseError(f"no committed manifest at {out_json.relative_to(repo)}; run without --check first")
    committed = read_json(out_json)
    if require_commit:
        verify_commit_pin(repo, committed)
    manifest = build(repo, notebook, verify_execution)
    a, b = comparable(committed), comparable(manifest)
    if a != b:
        changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        raise ReleaseError(f"current evidence differs from the committed release manifest in: {changed}")
    return committed


def freeze_release(repo: Path, notebook: Path | None, allow_dirty: bool, verify_execution: bool) -> dict:
    manifest = build(repo, notebook, verify_execution)
    dirty = [f for f in manifest["git"]["dirty_files"] if MANIFEST_NAME not in f]
    if dirty and not allow_dirty:
        raise ReleaseError(f"{len(dirty)} tracked file(s) have uncommitted changes {dirty[:5]}; commit the release "
                           "run first so the manifest can name the commit that produced it.")
    out_json = repo / FINAL / f"{MANIFEST_NAME}.json"
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_json.with_suffix(".md").write_text(render_markdown(manifest), encoding="utf-8")
    return manifest


# --------------------------------------------------------------------------
# self-test: stdlib only and data-free, so CI can run it on a bare image
# --------------------------------------------------------------------------

def make_fixture(repo: Path) -> None:
    """A small repository that satisfies every check: a lock chain, a decision record, an executed
    notebook that prints each reported number, and one figure. Committed with git so `inventory` works."""
    (repo / FINAL / "figures").mkdir(parents=True)
    (repo / "notebooks").mkdir()
    for rel in LOCK_INPUTS.values():
        (repo / rel).write_text('{"a": 1}\n', encoding="utf-8")
    (repo / FINAL / "figures" / "plot.png").write_bytes(b"\x89PNG-fixture")
    results = [{"candidate": c, "month": m, "population": "all", "service": "all",
                "metric": "exposure_weighted_mae", "value": v}
               for c, m, v in (("stratified_rate_benchmark", "202508", 0.4558), ("stratified_rate_benchmark", "pooled", 0.6652),
                               ("decision_tree", "202508", 0.5012), ("decision_tree", "pooled", 0.7023))]
    lock = {name: {"sha256_lf": sha256_lf(repo / rel)} for name, rel in LOCK_INPUTS.items()}
    lock.update({"created_utc": "2026-10-05T22:31:26+00:00", "git": {"commit": "c" * 40},
                 "decision": {"months": ["202508"]}, "blocked_months": [], "results": results})
    (repo / LOCK).write_text(json.dumps(lock), encoding="utf-8")
    record = {
        "decision": {"selected_estimator": "stratified_rate_benchmark", "margin": 0.040714, "required_wins": 4,
                     "months": ["202508"], "reason": "no challenger qualifies",
                     "lock": {"sha256_lf": sha256_lf(repo / LOCK)},
                     "challengers": {"decision_tree": {"pooled": 0.7023, "improvement": -0.0371}}},
        "evaluation_version": {"evidence_kept_apart": {
            "development_out_of_fold": {"exposure_weighted_mae": 1.1023},
            "sealed_municipality_holdout": {"exposure_weighted_mae": 0.8088},
            "out_of_time_aug_dec_2025": {"exposure_weighted_mae_pooled": 0.6652}}},
        "operational_version": {"prediction_base": {"checks": {
            "rows": 238220, "strata": 360, "max_stratum_conservation_gap": 3.6e-12,
            "total_expected_events": 257329.0, "total_observed_claims": 257329}}},
    }
    (repo / DECISION).write_text(json.dumps(record), encoding="utf-8")
    lines = [
        "Margin             : 0.040714\n",
        "decision_tree 0.7023 -0.0371\n",
        "Development, out of fold 1.1023\nSealed municipality holdout 0.8088\nOut of time, Aug-Dec 2025 0.6652\n",
        "stratified_rate_benchmark 0.4558 0.6652\ndecision_tree 0.5012 0.7023\n",
        "rows 238,220 | strata 360 | largest per-stratum conservation gap 3.6e-12\n"
        "expected events 257,329 = observed claims 257,329\n",
        "preregistration matches the lock: True\nsensitivity_declaration matches the lock: True\n"
        "automl_search matches the lock: True\ndecision record names this lock: True\n",
    ]
    cells = [{"cell_type": "code", "execution_count": i, "source": ["print()"], "id": f"c{i}",
              "outputs": [{"output_type": "stream", "name": "stdout", "text": [t]}]} for i, t in enumerate(lines, 1)]
    (repo / NOTEBOOK).write_text(json.dumps({"cells": cells}), encoding="utf-8")
    git = ["git", "-c", "user.email=qa@example.org", "-c", "user.name=qa", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "fixture"], cwd=repo, check=True)


def selftest() -> int:
    failures = []

    def expect(label, ok):
        print(f"  {'OK  ' if ok else 'MISS'} {label}")
        if not ok:
            failures.append(label)

    def refuses(fn) -> bool:
        try:
            fn()
        except ReleaseError:
            return True
        return False

    print("selftest: tracing")
    rows = [{"cell_index": 4, "cell_id": "a", "section": "S", "text": "decision_tree  0.702346  0.5\nrandom_forest 0.855600"}]
    expect("a value is found next to its own candidate", trace(0.702346, rows, ["decision_tree"]) is not None)
    expect("the same value under another candidate is not found", trace(0.702346, rows, ["random_forest"]) is None)
    expect("a value inside a longer number is not found", trace(0.7023, [{"cell_index": 0, "cell_id": None, "section": "", "text": "x 10.7023"}], ["x"]) is None)
    expect("an integer is found with its thousands separator", trace(238220, [{"cell_index": 0, "cell_id": None, "section": "", "text": "rows 238,220"}], ["rows"]) is not None)
    expect("an integral float printed as an integer is found", trace(2.0, [{"cell_index": 0, "cell_id": None, "section": "", "text": "x 2"}], ["x"]) is not None)
    expect("a missing value is not found", trace(9.9999, rows, []) is None)

    print("selftest: freeze and check, end to end on a synthetic repository")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        make_fixture(repo)
        git = ["git", "-c", "user.email=qa@example.org", "-c", "user.name=qa", "-c", "commit.gpgsign=false"]

        def commit(message):
            subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
            subprocess.run([*git, "commit", "-q", "-m", message], cwd=repo, check=True)

        manifest = freeze_release(repo, None, allow_dirty=False, verify_execution=False)
        expect("a clean fixture freezes, tracing every number", all(n["printed_by"] for n in manifest["numbers"]))
        expect("the manifest names the commit and the notebook hash",
               len(manifest["git"]["commit"]) == 40 and len(manifest["notebook"]["sha256_lf"]) == 64)
        commit("manifest")
        expect("--check passes on the committed manifest", check_release(repo, None, True, False) is not None)

        figure = repo / FINAL / "figures" / "plot.png"
        figure.write_bytes(b"tampered")
        expect("--check fails when an evidence file changes", refuses(lambda: check_release(repo, None, False, False)))
        figure.write_bytes(b"\x89PNG-fixture")

        record = read_json(repo / DECISION)
        record["decision"]["margin"] = 0.05
        (repo / DECISION).write_text(json.dumps(record), encoding="utf-8")
        expect("--check fails when a reported number no longer matches the notebook",
               refuses(lambda: check_release(repo, None, False, False)))
        record["decision"]["margin"] = 0.040714
        (repo / DECISION).write_text(json.dumps(record), encoding="utf-8")
        expect("--check passes again once the number is restored", check_release(repo, None, False, False) is not None)

        (repo / "extra.txt").write_text("later work\n", encoding="utf-8")
        commit("later work")
        expect("--require-commit fails when other files changed after the frozen commit",
               refuses(lambda: check_release(repo, None, True, False)))
        expect("--check without --require-commit still passes", check_release(repo, None, False, False) is not None)

        (repo / LOCK_INPUTS["automl_search"]).write_text('{"a": 2}\n', encoding="utf-8")
        expect("an edited lock input breaks the freeze", refuses(lambda: build(repo)))
        (repo / LOCK_INPUTS["automl_search"]).write_text('{"a": 1}\n', encoding="utf-8")

        (repo / DECISION).unlink()
        expect("a missing decision record is a ReleaseError, not a stack trace", refuses(lambda: build(repo)))

        nb = json.loads((repo / NOTEBOOK).read_text(encoding="utf-8"))
        nb["cells"][0]["execution_count"] = None
        (repo / NOTEBOOK).write_text(json.dumps(nb), encoding="utf-8")
        expect("a notebook that was not run top to bottom cannot be frozen", refuses(lambda: build(repo)))

    print("selftest: comparison")
    a = {"x": 1, "run": {"t": 1}, "git": {"commit": "a"}, "environment": {"python": "3.12"}}
    b = {"x": 1, "run": {"t": 2}, "git": {"commit": "b"}, "environment": {"python": "3.14"}}
    expect("--check ignores the run time, the commit and the environment", comparable(a) == comparable(b))
    expect("--check sees a changed number", comparable({"x": 1}) != comparable({"x": 2}))

    if failures:
        print(f"\nthe freeze script did not behave as expected: {', '.join(failures)}")
        return 1
    print("\nevery seeded defect was caught and no correct input was refused")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--notebook", type=Path, default=None, help="notebook to freeze, relative to the repo (default: notebooks/8_final_model.ipynb)")
    parser.add_argument("--check", action="store_true", help="compare with the committed manifest instead of writing")
    parser.add_argument("--require-commit", action="store_true",
                        help="with --check: the frozen commit must be an ancestor of HEAD and only the manifest may have changed since")
    parser.add_argument("--verify-execution", action="store_true",
                        help="re-run the notebook in a temporary folder and require the fresh run to be clean and to print every number")
    parser.add_argument("--allow-dirty", action="store_true", help="freeze even with uncommitted tracked changes")
    parser.add_argument("--selftest", action="store_true", help="check the script against seeded defects")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    repo = args.repo.resolve()

    try:
        if args.check:
            committed = check_release(repo, args.notebook, args.require_commit, args.verify_execution)
            print(f"[PASS] evidence matches the committed release manifest (frozen from {committed['git']['commit'][:12]})")
            return 0
        manifest = freeze_release(repo, args.notebook, args.allow_dirty, args.verify_execution)
    except ReleaseError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"[FAIL] an input the freeze needs is missing or malformed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    out_json = repo / FINAL / f"{MANIFEST_NAME}.json"
    print(f"[PASS] lock chain holds: {manifest['lock_chain']['lock']['sha256_lf'][:12]} names the same inputs and decision record")
    print(f"[PASS] notebook executed top to bottom ({manifest['notebook']['execution_counts']}), clean outputs")
    if manifest["run"]["fresh_run_verified"]:
        print("[PASS] a fresh re-run of the notebook is clean and prints every reported number")
    print(f"[PASS] {len(manifest['numbers'])} reported numbers traced to printed notebook outputs")
    print(f"[PASS] {len(manifest['artifacts'])} evidence files fingerprinted")
    print(f"wrote {out_json.relative_to(repo)} and {out_json.with_suffix('.md').relative_to(repo)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
