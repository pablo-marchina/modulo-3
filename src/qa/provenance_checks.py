"""Release-provenance checks for the Artifact 7 QA harness.

Regression gates for the quantitative freeze: the V2 dataset matches its accepted lock, every
stochastic estimator carries a fixed seed, the environment is pinned, the primary metric is the
same everywhere it is declared, the development evidence never used the sealed holdout, and the
committed release manifest still matches the evidence it describes. Kept in its own module so the
harness's documentation and notebook checks can change without touching these.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

CRITERION = "Release provenance (one snapshot, one run, one commit)"
LOCK = Path("assets/modeling/manifests/modeling_dataset_v2_202507.expected.json")
DATASET = Path("data/interim/modeling_dataset_v2_202507.csv")
RESULTS = Path("assets/model_comparison/results")
RELEASE_MANIFEST = RESULTS / "art7_release_manifest_202507.json"
SEALED_SCRIPT = Path("scripts/evaluate_sealed_holdout_once.py")
MODULE = Path("src/evaluation/evaluation_benchmark.py")
# Estimators whose fit draws random numbers; every construction must pass random_state.
BOOTSTRAP_PLOTS = {"barplot", "pointplot", "lineplot"}
SEEDED = {"DecisionTreeRegressor", "RandomForestRegressor", "HistGradientBoostingRegressor",
          "GradientBoostingRegressor", "permutation_importance", "KFold", "ShuffleSplit"}


def _canonical_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")).hexdigest()


def _call_name(node: ast.Call) -> str:
    func = node.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""


def unseeded_calls(source: str, label: str) -> list[str]:
    """Constructions of a random estimator without random_state, and RNGs created without a seed."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node)
        keywords = {kw.arg for kw in node.keywords}
        if name in SEEDED and "random_state" not in keywords and None not in keywords:
            found.append(f"{label}:{node.lineno} {name} without random_state")
        # seaborn draws bootstrap error bars by default; without `seed` the figure changes
        # on every run (errorbar=None switches the bootstrap off).
        if name in BOOTSTRAP_PLOTS and "seed" not in keywords and "errorbar" not in keywords \
                and None not in keywords:
            found.append(f"{label}:{node.lineno} {name} without seed")
        if name == "default_rng" and not node.args and not node.keywords:
            found.append(f"{label}:{node.lineno} default_rng() without a seed")
        if name == "GroupKFold" and "shuffle" in keywords and "random_state" not in keywords:
            found.append(f"{label}:{node.lineno} GroupKFold(shuffle=...) without random_state")
    return found


def _notebook_code(nb) -> list[tuple[str, str]]:
    if nb is None:
        return []
    cells = []
    for i, cell in enumerate(nb.get("cells", [])):
        if cell.get("cell_type") == "code":
            src = cell.get("source", "")
            src = "".join(src) if isinstance(src, list) else src
            # IPython magics are not Python; blank them so the cell still parses.
            src = "\n".join("" if line.lstrip().startswith(("%", "!")) else line for line in src.splitlines())
            cells.append((f"notebook cell {i}", src))
    return cells


def check_dataset_fingerprint(report, repo: Path, PASS, FAIL, SKIP) -> None:
    lock_path, data_path = repo / LOCK, repo / DATASET
    if not lock_path.exists():
        report.add("dataset_matches_lock", CRITERION, FAIL, f"accepted lock missing: {LOCK}")
        return
    if not data_path.exists():
        report.add("dataset_matches_lock", CRITERION, SKIP, "V2 dataset not present here (git-ignored data)")
        return
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    observed = _canonical_sha256(data_path)
    expected = lock["locked_hashes"]["artifact_sha256"]
    if observed == expected:
        report.add("dataset_matches_lock", CRITERION, PASS, f"SHA-256 {observed[:12]} matches the accepted lock")
    else:
        report.add("dataset_matches_lock", CRITERION, FAIL, "V2 dataset differs from the accepted lock",
                   [f"observed {observed}", f"expected {expected}"])


def check_seeds(report, repo: Path, nb, PASS, FAIL, SKIP) -> None:
    sources = _notebook_code(nb)
    for rel in (SEALED_SCRIPT, MODULE):
        if (repo / rel).exists():
            sources.append((rel.as_posix(), (repo / rel).read_text(encoding="utf-8")))
    if not sources:
        report.add("random_seeds_fixed", CRITERION, SKIP, "no code to inspect")
        return
    offenders = [item for label, src in sources for item in unseeded_calls(src, label)]
    if offenders:
        report.add("random_seeds_fixed", CRITERION, FAIL, "randomness without a fixed seed", offenders)
    else:
        report.add("random_seeds_fixed", CRITERION, PASS, "every random estimator and RNG carries a fixed seed")


def check_environment_pinned(report, repo: Path, tracked: list[str], PASS, FAIL, SKIP) -> None:
    if "pixi.lock" in tracked:
        report.add("environment_pinned", CRITERION, PASS, "pixi.lock is tracked")
    else:
        report.add("environment_pinned", CRITERION, FAIL, "pixi.lock is not tracked, so the release environment cannot be rebuilt")


def check_primary_metric(report, repo: Path, PASS, FAIL, SKIP) -> None:
    declared = {}
    module = repo / MODULE
    if module.exists():
        tree = ast.parse(module.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "METRIC_HIERARCHY" for t in node.targets):
                declared["evaluation_benchmark.METRIC_HIERARCHY"] = ast.literal_eval(node.value)["primary"][0]
    unified = repo / RESULTS / "unified_development_model_comparison_202507.json"
    if unified.exists():
        records = json.loads(unified.read_text(encoding="utf-8"))["records"]
        for metric in {r["selection_metric"] for r in records}:
            declared[f"unified comparison ({metric})"] = metric
    for name in ("decision_rule_preholdout_202507.json", "sealed_holdout_comparison_202507.json"):
        path = repo / RESULTS / name
        if path.exists():
            declared[name] = json.loads(path.read_text(encoding="utf-8"))["primary_metric"]
    if len(declared) < 2:
        report.add("primary_metric_consistent", CRITERION, SKIP, "fewer than two declarations to compare")
    elif len(set(declared.values())) == 1:
        report.add("primary_metric_consistent", CRITERION, PASS,
                   f"{next(iter(declared.values()))} everywhere ({len(declared)} declarations)")
    else:
        report.add("primary_metric_consistent", CRITERION, FAIL, "the primary metric differs between declarations",
                   [f"{k}: {v}" for k, v in declared.items()])


def check_development_scope(report, repo: Path, PASS, FAIL, SKIP) -> None:
    path = repo / RESULTS / "unified_development_model_comparison_202507.json"
    if not path.exists():
        report.add("development_evidence_scope", CRITERION, SKIP, "unified comparison not produced yet")
        return
    payload = json.loads(path.read_text(encoding="utf-8"))
    bad = [r["model"] for r in payload["records"]
           if r.get("data_scope") != "development_only" or r.get("sealed_holdout_used") is not False]
    if payload.get("sealed_holdout_used") is not False or bad:
        report.add("development_evidence_scope", CRITERION, FAIL, "development evidence touches the sealed holdout", bad)
    else:
        report.add("development_evidence_scope", CRITERION, PASS,
                   f"{len(payload['records'])} rows, all development_only, sealed_holdout_used=False")


def check_release_manifest(report, repo: Path, PASS, FAIL, SKIP) -> None:
    path = repo / RELEASE_MANIFEST
    if not path.exists():
        report.add("release_manifest_current", CRITERION, SKIP,
                   "no release manifest yet; run `pixi run freeze-art7-release` on the release commit")
        return
    manifest = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    lock = json.loads((repo / LOCK).read_text(encoding="utf-8"))
    if manifest["dataset"]["artifact_sha256"] != lock["locked_hashes"]["artifact_sha256"]:
        problems.append("dataset hash differs from the accepted lock")
    for item in manifest.get("artifacts", []):
        file = repo / item["path"]
        if not file.exists():
            problems.append(f"{item['path']} is listed but missing")
            continue
        text_like = file.suffix in {".md", ".json", ".csv"}
        digest = _canonical_sha256(file) if text_like else hashlib.sha256(file.read_bytes()).hexdigest()
        if digest != item["sha256"]:
            problems.append(f"{item['path']} changed after the release was frozen")
    untraced = [f"{n['model']} {n['quantity']}" for n in manifest.get("numbers", []) if not n.get("printed_by")]
    problems += [f"not traced to a notebook output: {u}" for u in untraced]
    if problems:
        report.add("release_manifest_current", CRITERION, FAIL,
                   "the release manifest no longer describes the committed evidence; freeze again", problems)
    else:
        report.add("release_manifest_current", CRITERION, PASS,
                   f"{len(manifest['numbers'])} numbers and {len(manifest['artifacts'])} files match, "
                   f"frozen from {manifest['git']['commit'][:12]}")


def check_provenance(report, repo: Path, nb, tracked: list[str], PASS, FAIL, SKIP) -> None:
    check_dataset_fingerprint(report, repo, PASS, FAIL, SKIP)
    check_seeds(report, repo, nb, PASS, FAIL, SKIP)
    check_environment_pinned(report, repo, tracked, PASS, FAIL, SKIP)
    check_primary_metric(report, repo, PASS, FAIL, SKIP)
    check_development_scope(report, repo, PASS, FAIL, SKIP)
    check_release_manifest(report, repo, PASS, FAIL, SKIP)


def selftest() -> list[str]:
    """Seeded defects the seed check must catch, and correct code it must not flag."""
    bad = (
        "m = RandomForestRegressor(n_estimators=10)\n"
        "rng = np.random.default_rng()\n"
        "g = GradientBoostingRegressor(max_depth=3)\n"
        "sns.barplot(data=d, x='a', y='b')\n"
    )
    good = (
        "m = RandomForestRegressor(n_estimators=10, random_state=42)\n"
        "rng = np.random.default_rng(42)\n"
        "p = PoissonRegressor(alpha=1.0)\n"
        "f = GroupKFold(n_splits=5)\n"
        "sns.barplot(data=d, x='a', y='b', seed=42)\n"
    )
    failures = []
    found = unseeded_calls(bad, "bad")
    for needle in ("RandomForestRegressor", "default_rng", "GradientBoostingRegressor", "barplot"):
        if not any(needle in f for f in found):
            failures.append(f"seed check missed {needle}")
    if unseeded_calls(good, "good"):
        failures.append(f"seed check flagged correct code: {unseeded_calls(good, 'good')}")
    return failures
