#!/usr/bin/env python3
"""Artifact 7 (Model Comparison) QA harness for group G03.

Runs the same verification the instructor applies when correcting an
artifact, and extends it to every graded criterion of Artifact 7. The
harness only reports: it fixes nothing and it changes no file.

Usage
    pixi run python src/qa/artifact7_qa.py
    pixi run python src/qa/artifact7_qa.py --notebook notebooks/7_model_comparison.ipynb
    pixi run python src/qa/artifact7_qa.py --execute      # re-runs the notebook first

In Colab
    !python src/qa/artifact7_qa.py --repo /content/g03

Every check returns PASS, FAIL or SKIP. SKIP means the input does not exist
yet, which is the expected state early in the sprint. The process exits with
code 1 if any check fails.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_config as cfg  # noqa: E402

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"


@dataclass
class Result:
    name: str
    criterion: str
    status: str
    detail: str = ""
    evidence: list = field(default_factory=list)


class Report:
    def __init__(self) -> None:
        self.results: list[Result] = []

    def add(self, name, criterion, status, detail="", evidence=None) -> None:
        self.results.append(Result(name, criterion, status, detail, evidence or []))

    @property
    def failed(self) -> list:
        return [r for r in self.results if r.status == FAIL]

    def render(self) -> str:
        width = max(len(r.name) for r in self.results) + 2
        lines, current = [], None
        for r in self.results:
            if r.criterion != current:
                current = r.criterion
                lines.append("")
                lines.append(current)
                lines.append("-" * len(current))
            lines.append(f"  {r.status:<4} {r.name:<{width}} {r.detail}")
            for item in r.evidence[:8]:
                lines.append(f"       {item}")
            if len(r.evidence) > 8:
                lines.append(f"       ... and {len(r.evidence) - 8} more")
        counts = {s: sum(1 for r in self.results if r.status == s) for s in (PASS, FAIL, SKIP)}
        lines.append("")
        lines.append(
            f"{counts[PASS]} passed, {counts[FAIL]} failed, {counts[SKIP]} skipped"
        )
        return "\n".join(lines)


# --------------------------------------------------------------------------
# loading helpers
# --------------------------------------------------------------------------

def load_notebook(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def code_cells(nb):
    return [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]


def cell_source(cell) -> str:
    return "".join(cell.get("source", []))


def notebook_text(nb) -> str:
    return "\n".join(cell_source(c) for c in nb.get("cells", []))


def notebook_outputs_text(nb) -> str:
    chunks = []
    for cell in code_cells(nb):
        for out in cell.get("outputs", []):
            if "text" in out:
                chunks.append("".join(out["text"]))
            data = out.get("data", {})
            if "text/plain" in data:
                chunks.append("".join(data["text/plain"]))
    return "\n".join(chunks)


def read_section(doc_text: str, heading: str) -> str | None:
    lines = doc_text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip().startswith(heading):
            start = i
            break
    if start is None:
        return None
    level = len(lines[start]) - len(lines[start].lstrip("#"))
    for j in range(start + 1, len(lines)):
        stripped = lines[j].lstrip("#")
        this_level = len(lines[j]) - len(stripped)
        if lines[j].startswith("#") and 0 < this_level <= level:
            return "\n".join(lines[start:j])
    return "\n".join(lines[start:])


def git(repo: Path, *args) -> list[str]:
    try:
        out = subprocess.run(
            ["git", *args], cwd=repo, capture_output=True, text=True, timeout=60
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if out.returncode != 0:
        return []
    return [line for line in out.stdout.splitlines() if line.strip()]


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def prose_only(text: str) -> str:
    """Analytical prose: no headings, tables, code fences or reference entries.

    The reference list itself names methods on purpose and must not be read as
    an uncited mention, so everything from the References heading on is dropped.
    """
    cut = re.search(r"^#+.*References\s*$", text, flags=re.MULTILINE | re.IGNORECASE)
    if cut:
        text = text[: cut.start()]
    kept, fenced = [], False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            fenced = not fenced
            continue
        if fenced or stripped.startswith(("#", "|", ">")) or line.startswith("    "):
            continue
        if re.match(r"^\s*\d+\.\s+[A-Z]", line):  # numbered reference entry
            continue
        kept.append(line)
    return "\n".join(kept)


# --------------------------------------------------------------------------
# criterion 1: metric selection and justification (3 pts)
# --------------------------------------------------------------------------

def check_metrics(report, nb, section) -> None:
    crit = "Criterion 1 - metric selection and justification (3 pts)"
    if nb is None or section is None:
        report.add("metrics_declared", crit, SKIP, "notebook or section 4.4 not available")
        report.add("primary_metric_agrees", crit, SKIP, "notebook or section 4.4 not available")
        return

    nb_all = notebook_text(nb) + notebook_outputs_text(nb)
    used = [m for m in cfg.METRIC_TOKENS if m.lower() in nb_all.lower()]
    missing = [m for m in used if m.lower() not in section.lower()]
    if missing:
        report.add(
            "metrics_declared", crit, FAIL,
            "metrics used in the notebook but absent from section 4.4", missing,
        )
    else:
        report.add("metrics_declared", crit, PASS, f"{len(used)} metrics present in both")

    in_nb = cfg.PRIMARY_METRIC.lower() in nb_all.lower()
    in_doc = cfg.PRIMARY_METRIC.lower() in section.lower()
    if in_nb and in_doc:
        report.add("primary_metric_agrees", crit, PASS, f"'{cfg.PRIMARY_METRIC}' named in both")
    else:
        where = "notebook" if in_doc else "section 4.4"
        report.add(
            "primary_metric_agrees", crit, FAIL,
            f"'{cfg.PRIMARY_METRIC}' is missing from the {where}",
        )


# --------------------------------------------------------------------------
# criterion 2a: three models, metrics and explainability (3 pts)
# --------------------------------------------------------------------------

def check_models(report, nb, section, results_dir) -> None:
    crit = "Criterion 2a - three models, metrics and explainability (3 pts)"
    if nb is None:
        report.add("three_models_fitted", crit, SKIP, "notebook not available")
        report.add("explainability_present", crit, SKIP, "notebook not available")
        report.add("fold_dispersion_reported", crit, SKIP, "notebook not available")
        return

    nb_all = notebook_text(nb) + notebook_outputs_text(nb)
    found = [name for name, toks in cfg.CANDIDATE_MODELS.items()
             if any(t in nb_all for t in toks)]
    if len(found) >= cfg.MIN_TUNED_MODELS:
        report.add("three_models_fitted", crit, PASS, ", ".join(found))
    else:
        report.add(
            "three_models_fitted", crit, FAIL,
            f"{len(found)} of the required {cfg.MIN_TUNED_MODELS} candidates found", found,
        )

    if section is not None:
        undocumented = [m for m in found if m.lower() not in section.lower()]
        if undocumented:
            report.add(
                "models_documented", crit, FAIL,
                "fitted in the notebook but not named in section 4.4", undocumented,
            )
        else:
            report.add("models_documented", crit, PASS, "every fitted model is named in section 4.4")
    else:
        report.add("models_documented", crit, SKIP, "section 4.4 not available")

    explain = [t for t in cfg.EXPLAINABILITY_TOKENS if t in nb_all]
    if len(explain) >= 2:
        report.add("explainability_present", crit, PASS, ", ".join(explain))
    else:
        report.add(
            "explainability_present", crit, FAIL,
            "impurity and permutation importance are both required", explain,
        )

    dispersion = any(t in nb_all.lower() for t in ("std", "fold_std", "dispersion", "interval"))
    folds = any(t.lower() in nb_all.lower() for t in cfg.VALIDATION_TOKENS)
    if dispersion and folds:
        report.add("fold_dispersion_reported", crit, PASS, "fold variability is reported")
    else:
        report.add(
            "fold_dispersion_reported", crit, FAIL,
            "the instructor asked for an uncertainty measure on small splits",
        )


# --------------------------------------------------------------------------
# criterion 2b: hyperparameter optimization (2 pts)
# --------------------------------------------------------------------------

def check_optimization(report, nb, section) -> None:
    crit = "Criterion 2b - hyperparameter optimization (2 pts)"
    if nb is None:
        report.add("search_method_named", crit, SKIP, "notebook not available")
        report.add("search_space_visible", crit, SKIP, "notebook not available")
        return

    nb_all = notebook_text(nb)
    named_nb = [t for t in cfg.SEARCH_METHOD_TOKENS if t.lower() in nb_all.lower()]
    named_doc = []
    if section is not None:
        named_doc = [t for t in cfg.SEARCH_METHOD_TOKENS if t.lower() in section.lower()]

    if named_nb and named_doc:
        report.add("search_method_named", crit, PASS, f"notebook: {named_nb[0]}, section: {named_doc[0]}")
    elif named_nb and section is not None:
        report.add(
            "search_method_named", crit, FAIL,
            "the search algorithm is in the code but is never named in section 4.4",
        )
    elif section is None:
        report.add("search_method_named", crit, SKIP, "section 4.4 not available")
    else:
        report.add(
            "search_method_named", crit, FAIL,
            "no search algorithm named; the rubric asks for Grid Search, Random Search or equivalent",
        )

    evidence = [t for t in cfg.TUNING_EVIDENCE_TOKENS if t in nb_all]
    if evidence:
        report.add("search_space_visible", crit, PASS, ", ".join(evidence))
    else:
        report.add("search_space_visible", crit, FAIL, "no parameter grid or best configuration found")


# --------------------------------------------------------------------------
# criterion 2c: clarity and text-code integration (2 pts)
# --------------------------------------------------------------------------

def check_integration(report, nb) -> None:
    crit = "Criterion 2c - clarity and text-code integration (2 pts)"
    if nb is None:
        report.add("markdown_around_model_cells", crit, SKIP, "notebook not available")
        return

    cells = nb.get("cells", [])
    offenders = []
    for i, cell in enumerate(cells):
        if cell.get("cell_type") != "code":
            continue
        source = cell_source(cell)
        if not any(t in source for toks in cfg.CANDIDATE_MODELS.values() for t in toks):
            continue
        before = any(c.get("cell_type") == "markdown" for c in cells[max(0, i - 2):i])
        after = any(c.get("cell_type") == "markdown" for c in cells[i + 1:i + 3])
        if not (before and after):
            missing = "no markdown before" if not before else "no markdown after"
            offenders.append(f"cell {i}: {missing}")
    if offenders:
        report.add(
            "markdown_around_model_cells", crit, FAIL,
            "the grader reads intent before the code and interpretation after it", offenders,
        )
    else:
        report.add("markdown_around_model_cells", crit, PASS, "every model cell is framed by markdown")


# --------------------------------------------------------------------------
# deduction: writing quality, AI use and Vancouver citations (up to 3 pts)
# --------------------------------------------------------------------------

def check_writing(report, doc_text, section) -> None:
    crit = "Deduction - writing quality, AI use and Vancouver citations (up to 3.0 pts)"
    target = section if section is not None else doc_text
    if target is None:
        for name in ("citations_resolve", "citation_order", "no_issue_numbers",
                     "named_methods_cited", "no_repeated_bold_openers", "no_em_dashes",
                     "no_ai_phrases"):
            report.add(name, crit, SKIP, "documentation not available")
        return

    # in-text markers against the numbered reference list
    refs = set()
    for line in doc_text.splitlines():
        m = re.match(r"^\s*(\d+)\.\s+\S", line)
        if m:
            refs.add(int(m.group(1)))
    markers = [int(n) for n in re.findall(r"\[(\d+)\]", target)]
    unresolved = sorted({n for n in markers if n not in refs})
    if not markers:
        report.add("citations_resolve", crit, SKIP, "no numeric citations in the graded text yet")
    elif unresolved:
        report.add(
            "citations_resolve", crit, FAIL,
            "citation markers with no matching reference entry",
            [f"[{n}]" for n in unresolved],
        )
    else:
        report.add("citations_resolve", crit, PASS, f"{len(set(markers))} markers all resolve")

    # first-appearance order across the whole document
    doc_markers = [int(n) for n in re.findall(r"\[(\d+)\]", doc_text)]
    first_seen, out_of_order = [], []
    for n in doc_markers:
        if n not in first_seen:
            if first_seen and n < max(first_seen):
                out_of_order.append(n)
            first_seen.append(n)
    if not doc_markers:
        report.add("citation_order", crit, SKIP, "no numeric citations found")
    elif out_of_order:
        report.add(
            "citation_order", crit, FAIL,
            "references first appear out of sequence",
            [f"[{n}]" for n in out_of_order[:10]],
        )
    else:
        report.add("citation_order", crit, PASS, "first appearances are sequential")

    # GitLab issue numbers inside the prose
    hits = []
    for i, line in enumerate(doc_text.splitlines(), start=1):
        if line.lstrip().startswith(("|", "-", "*", ">")) or line.startswith("    "):
            continue
        for m in re.finditer(r"\(#\d+\)", line):
            hits.append(f"line {i}: {m.group(0)}")
    if hits:
        report.add(
            "no_issue_numbers", crit, FAIL,
            "issue tracking belongs in commit messages, not in the document", hits,
        )
    else:
        report.add("no_issue_numbers", crit, PASS, "no issue markers in the prose")

    # a method named in the prose must carry a numbered citation at least once
    prose = prose_only(doc_text)
    sentences = re.split(r"(?<=[.!?])\s+", prose)
    uncited = []
    for method in cfg.METHODS_NEEDING_CITATION:
        mentions = [s for s in sentences if method.lower() in s.lower()]
        if not mentions:
            continue
        if any(re.search(r"\[\d+\]", s) for s in mentions):
            continue
        snippet = " ".join(mentions[0].split())[:80]
        uncited.append(f"{method}: {snippet}")

    if uncited:
        report.add(
            "named_methods_cited", crit, FAIL,
            "methods named in the prose that are never given a numbered reference", uncited,
        )
    else:
        report.add("named_methods_cited", crit, PASS, "named methods carry citations")

    # repetitive bolded paragraph openers
    openers = sum(1 for p in paragraphs(target) if p.startswith("**"))
    if openers > cfg.MAX_REPEATED_BOLD_OPENERS:
        report.add(
            "no_repeated_bold_openers", crit, FAIL,
            f"{openers} paragraphs open with a bolded mini-heading, which reads mechanically",
        )
    else:
        report.add("no_repeated_bold_openers", crit, PASS, f"{openers} bolded openers")

    dashes = [f"line {i}" for i, line in enumerate(target.splitlines(), 1) if "\u2014" in line]
    if dashes:
        report.add("no_em_dashes", crit, FAIL, "em dashes are prohibited in this project", dashes)
    else:
        report.add("no_em_dashes", crit, PASS, "no em dashes")

    phrases = [p for p in cfg.AI_PHRASES if p in target.lower()]
    if phrases:
        report.add("no_ai_phrases", crit, FAIL, "stock phrasing that reads as unedited AI text", phrases)
    else:
        report.add("no_ai_phrases", crit, PASS, "no stock AI phrasing found")


# --------------------------------------------------------------------------
# execution and portability, the way the instructor verifies it
# --------------------------------------------------------------------------

def check_execution(report, nb, nb_path, repo, execute) -> None:
    crit = "Execution and portability (the instructor re-runs the notebooks)"
    if nb is None:
        for name in ("no_error_outputs", "execution_counts_sequential",
                     "outputs_present", "no_absolute_paths", "no_placeholders"):
            report.add(name, crit, SKIP, "notebook not available")
        return

    errors = []
    for i, cell in enumerate(code_cells(nb)):
        for out in cell.get("outputs", []):
            if out.get("output_type") == "error":
                errors.append(f"cell {i}: {out.get('ename', 'error')}")
    if errors:
        report.add("no_error_outputs", crit, FAIL, "stored error outputs in the committed notebook", errors)
    else:
        report.add("no_error_outputs", crit, PASS, "no error cells")

    counts = [c.get("execution_count") for c in code_cells(nb)]
    executed = [c for c in counts if c is not None]
    if not executed:
        report.add("outputs_present", crit, FAIL, "the notebook is committed without outputs")
        report.add("execution_counts_sequential", crit, SKIP, "nothing executed")
    else:
        report.add("outputs_present", crit, PASS, f"{len(executed)} executed cells")
        if executed == sorted(executed) and executed == list(range(1, len(executed) + 1)):
            report.add("execution_counts_sequential", crit, PASS, "counts run 1..N in order")
        else:
            report.add(
                "execution_counts_sequential", crit, FAIL,
                "the notebook was not run top to bottom in one clean session",
            )

    source = notebook_text(nb)
    bad_paths = []
    for pattern in cfg.ABSOLUTE_PATH_PATTERNS:
        for m in re.finditer(pattern, source):
            line = source[: m.start()].count("\n") + 1
            bad_paths.append(f"line {line}: {m.group(0)}")
    if bad_paths:
        report.add("no_absolute_paths", crit, FAIL, "machine-specific paths break the clean run", bad_paths)
    else:
        report.add("no_absolute_paths", crit, PASS, "paths are portable")

    found = [t for t in cfg.PLACEHOLDER_TOKENS if t in source]
    if found:
        report.add("no_placeholders", crit, FAIL, "placeholders left in the notebook", found)
    else:
        report.add("no_placeholders", crit, PASS, "no placeholders")

    if execute:
        out = subprocess.run(
            ["jupyter", "nbconvert", "--to", "notebook", "--execute",
             "--allow-errors", "--ExecutePreprocessor.timeout=7200",
             "--output-dir", str(repo / ".qa_run"), str(nb_path)],
            cwd=repo, capture_output=True, text=True,
        )
        if out.returncode == 0:
            report.add("clean_run", crit, PASS, "notebook re-executed without a process error")
        else:
            report.add("clean_run", crit, FAIL, out.stderr.strip().splitlines()[-1:] and
                       out.stderr.strip().splitlines()[-1] or "nbconvert failed")
    else:
        report.add("clean_run", crit, SKIP, "pass --execute to re-run the notebook")


def check_traceability(report, nb, section) -> None:
    crit = "Traceability (every number in the section comes from a printed output)"
    if nb is None or section is None:
        report.add("numbers_traced_to_outputs", crit, SKIP, "notebook or section 4.4 not available")
        return

    outputs = notebook_outputs_text(nb)
    prose = re.sub(r"\[\d+\]", " ", prose_only(section))
    prose = re.sub(r"`[^`]*`", " ", prose)
    numbers = set(re.findall(r"\d+\.\d+", prose))
    untraced = []
    for value in sorted(numbers):
        if value in outputs:
            continue
        # tolerate a rounded quotation of a longer printed value
        if any(printed.startswith(value) for printed in re.findall(r"\d+\.\d+", outputs)):
            continue
        untraced.append(value)
    if untraced:
        report.add(
            "numbers_traced_to_outputs", crit, FAIL,
            "values in section 4.4 with no matching printed output", untraced,
        )
    elif numbers:
        report.add("numbers_traced_to_outputs", crit, PASS, f"{len(numbers)} values all traced")
    else:
        report.add("numbers_traced_to_outputs", crit, SKIP, "no numeric results in the section yet")


def check_stale_claims(report, nb, section) -> None:
    crit = "Frozen V2 decisions (no Sprint 3 claim survives)"
    targets = []
    if nb is not None:
        targets.append(("notebook", notebook_text(nb)))
    if section is not None:
        targets.append(("section 4.4", section))
    if not targets:
        report.add("no_stale_v1_claims", crit, SKIP, "nothing to inspect")
        return
    hits = [f"{where}: {claim}" for where, text in targets
            for claim in cfg.STALE_CLAIMS if claim.lower() in text.lower()]
    if hits:
        report.add("no_stale_v1_claims", crit, FAIL, "V1 vocabulary still present", hits)
    else:
        report.add("no_stale_v1_claims", crit, PASS, "no stale claims")


def check_repository(report, repo) -> None:
    crit = "Repository hygiene (the instructor inspects git)"
    tracked = git(repo, "ls-files")
    if not tracked:
        for name in ("no_private_urls", "no_tracked_data_archives", "no_ai_session_files"):
            report.add(name, crit, SKIP, "not a git repository or git unavailable")
        return

    url_hits = []
    for rel in tracked:
        path = repo / rel
        if not path.is_file() or path.stat().st_size > 5_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for token in cfg.FORBIDDEN_URL_TOKENS:
            if token in text:
                line = text[: text.index(token)].count("\n") + 1
                url_hits.append(f"{rel}:{line} {token}")
    if url_hits:
        report.add(
            "no_private_urls", crit, FAIL,
            "identifiers must live in a git-ignored .env, never in a tracked file", url_hits,
        )
    else:
        report.add("no_private_urls", crit, PASS, "no Drive or Docs identifiers tracked")

    archives = [f for f in tracked
                if Path(f).suffix.lower() in cfg.FORBIDDEN_TRACKED_SUFFIXES
                and Path(f).name not in cfg.TRACKED_SUFFIX_ALLOWLIST]
    if archives:
        report.add("no_tracked_data_archives", crit, FAIL, "data or archives under version control", archives)
    else:
        report.add("no_tracked_data_archives", crit, PASS, "no tracked data archives")

    ai_files = [f for f in tracked
                if any(name.lower() in f.lower() for name in cfg.AI_ARTIFACT_NAMES)]
    if ai_files:
        report.add("no_ai_session_files", crit, FAIL, "AI session or agent files are committed", ai_files)
    else:
        report.add("no_ai_session_files", crit, PASS, "no AI session files")


def check_results_schema(report, results_dir) -> None:
    crit = "Result schema (one declared shape for every table)"
    if not results_dir.exists():
        report.add("result_tables_schema", crit, SKIP, f"{results_dir} does not exist yet")
        return
    tables = [p for pattern in cfg.RESULT_GLOBS for p in results_dir.rglob(pattern)]
    if not tables:
        report.add("result_tables_schema", crit, SKIP, "no result tables produced yet")
        return
    offenders = []
    for table in tables:
        header = table.read_text(encoding="utf-8", errors="ignore").splitlines()[:1]
        if not header:
            offenders.append(f"{table.name}: empty file")
            continue
        columns = [c.strip().strip('"').lower() for c in header[0].split(",")]
        missing = [c for c in cfg.RESULT_SCHEMA if c not in columns]
        if missing:
            offenders.append(f"{table.name}: missing {', '.join(missing)}")
    if offenders:
        report.add("result_tables_schema", crit, FAIL, "tables do not follow the declared schema", offenders)
    else:
        report.add("result_tables_schema", crit, PASS, f"{len(tables)} tables follow the schema")


# --------------------------------------------------------------------------

def selftest() -> int:
    """Run the harness against a deliberately broken sample.

    Proves the checks fail when they should, so a clean report means the
    artifact is clean rather than the harness being blind.
    """
    import tempfile

    broken_nb = {
        "cells": [
            {"cell_type": "code", "execution_count": 3,
             "source": ["df = pd.read_csv('C:/Users/me/data.csv')  # TODO\n",
                        "model = RandomForestRegressor().fit(X, y)\n"],
             "outputs": [{"output_type": "error", "ename": "ValueError"}]},
        ],
        "metadata": {}, "nbformat": 4, "nbformat_minor": 5,
    }
    broken_doc = (
        "### 4.4. Model Comparison\n\n"
        "The comparison uses MAE (#114) and follows Cochran's rule of thumb.\n"
        "Results are reported in [99].\n\n"
        "## References\n\n1. Some A. A real source. J Test. 2020;1(1):1-2.\n"
    )
    expected = {
        "no_error_outputs", "no_absolute_paths", "no_placeholders",
        "no_issue_numbers", "named_methods_cited", "citations_resolve",
        "search_method_named", "three_models_fitted",
    }
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "notebooks").mkdir()
        (root / "documents").mkdir()
        nb_path = root / "notebooks" / "7_model_comparison.ipynb"
        nb_path.write_text(json.dumps(broken_nb), encoding="utf-8")
        doc_path = root / "documents" / "documentation.md"
        doc_path.write_text(broken_doc, encoding="utf-8")

        nb = load_notebook(nb_path)
        doc_text = doc_path.read_text(encoding="utf-8")
        section = read_section(doc_text, cfg.SECTION_HEADING)
        report = Report()
        check_metrics(report, nb, section)
        check_models(report, nb, section, root / "results")
        check_optimization(report, nb, section)
        check_integration(report, nb)
        check_writing(report, doc_text, section)
        check_execution(report, nb, nb_path, root, False)
        check_traceability(report, nb, section)
        check_stale_claims(report, nb, section)

        failed = {r.name for r in report.failed}
        missed = sorted(expected - failed)
        print("selftest on a deliberately broken sample")
        for name in sorted(expected):
            print(f"  {'OK  ' if name in failed else 'MISS'} {name}")
        if missed:
            print(f"\nthe harness did not catch: {', '.join(missed)}")
            return 1
        print("\nevery seeded defect was caught")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Artifact 7 QA harness")
    parser.add_argument("--selftest", action="store_true",
                        help="check the harness itself against a broken sample")
    parser.add_argument("--repo", default=".", help="repository root")
    parser.add_argument("--notebook", default=cfg.DEFAULT_NOTEBOOK)
    parser.add_argument("--doc", default=cfg.DEFAULT_DOC)
    parser.add_argument("--results", default=cfg.DEFAULT_RESULTS)
    parser.add_argument("--execute", action="store_true",
                        help="re-run the notebook with nbconvert before checking")
    args = parser.parse_args()

    if args.selftest:
        return selftest()

    repo = Path(args.repo).resolve()
    nb_path = repo / args.notebook
    doc_path = repo / args.doc
    results_dir = repo / args.results

    nb = load_notebook(nb_path)
    doc_text = doc_path.read_text(encoding="utf-8") if doc_path.exists() else None
    section = read_section(doc_text, cfg.SECTION_HEADING) if doc_text else None
    if section is not None and any(t in section for t in cfg.PLACEHOLDER_TOKENS):
        section_note = "section 4.4 is still the template placeholder"
    else:
        section_note = None

    report = Report()
    check_metrics(report, nb, section)
    check_models(report, nb, section, results_dir)
    check_optimization(report, nb, section)
    check_integration(report, nb)
    check_writing(report, doc_text, section)
    check_execution(report, nb, nb_path, repo, args.execute)
    check_traceability(report, nb, section)
    check_stale_claims(report, nb, section)
    check_repository(report, repo)
    check_results_schema(report, results_dir)

    print("Artifact 7 QA harness")
    print(f"repository: {repo}")
    print(f"notebook:   {args.notebook} ({'found' if nb else 'not found'})")
    print(f"document:   {args.doc} ({'found' if doc_text else 'not found'})")
    if section_note:
        print(f"note:       {section_note}")
    print(report.render())

    if report.failed:
        print("\nBlocking items:")
        for r in report.failed:
            print(f"  - {r.name}: {r.detail}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
