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
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_config as cfg  # noqa: E402
import provenance_checks  # noqa: E402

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


# Tolerates an HTML anchor and a section number before the title, as in
# '## <a name="c6"></a>6. References'.
REFERENCES_HEADING = re.compile(
    r"^(#+)\s*(?:<[^>]*>\s*)*(?:[\d.]+\s*)?References\s*$",
    flags=re.MULTILINE | re.IGNORECASE,
)

# One Vancouver marker: [3], [2,3], [2-4], [2\u20134] or [1, 4-6].
CITATION_RE = re.compile(r"\[(\d+(?:\s*[,\u2013-]\s*\d+)*)\]")


def split_references(doc_text: str):
    """Return (body, references_block). The block runs from the References
    heading to the next heading of the same or a higher level."""
    m = REFERENCES_HEADING.search(doc_text)
    if not m:
        return doc_text, None
    level = len(m.group(1))
    rest = doc_text[m.end():]
    end = re.search(rf"^#{{1,{level}}}\s", rest, flags=re.MULTILINE)
    block = rest[: end.start()] if end else rest
    after = rest[end.start():] if end else ""
    # the body keeps the appendices that follow the reference list, and the
    # removed lines are replaced by blank ones so line numbers stay correct
    removed = doc_text[m.start(): m.end()] + block
    return doc_text[: m.start()] + "\n" * removed.count("\n") + after, block


def reference_numbers(block: str) -> set[int]:
    """Entry numbers of the reference list: lines like '12. Author' or '[12] Author'."""
    numbers = set()
    for line in block.splitlines():
        m = re.match(r"^\s*(?:<[^>]*>\s*)*(?:\*\*)?(?:\[(\d+)\]|(\d+)\.)(?:\*\*)?\s+\S", line)
        if m:
            numbers.add(int(m.group(1) or m.group(2)))
    return numbers


def expand_marker(inner: str) -> list[int]:
    """'2,3' -> [2, 3]; '2-4' -> [2, 3, 4]."""
    numbers = []
    for part in re.split(r"\s*,\s*", inner):
        bounds = re.split(r"\s*[\u2013-]\s*", part)
        if len(bounds) == 2:
            lo, hi = int(bounds[0]), int(bounds[1])
            numbers.extend(range(lo, hi + 1) if lo <= hi else [lo, hi])
        else:
            numbers.append(int(bounds[0]))
    return numbers


def citation_numbers(text: str, refs: set[int] | None = None) -> list[int]:
    """Cited numbers in appearance order, excluding ordinary numeric arrays.

    When a bibliography is available, a multi-value bracket is treated as a
    citation only when at least one value resolves. This keeps unresolved
    citation members visible while excluding parameter arrays such as
    ``[100, 200, 300]``. Single-value brackets remain citation candidates.
    """
    numbers: list[int] = []
    for marker in CITATION_RE.finditer(text):
        expanded = expand_marker(marker.group(1))
        if refs is not None and len(expanded) > 1 and not any(n in refs for n in expanded):
            continue
        numbers.extend(expanded)
    return numbers


def strip_code(text: str) -> str:
    """Drop fenced blocks and inline code spans, keeping line numbering."""
    kept, fenced = [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            fenced = not fenced
            kept.append("")
            continue
        kept.append("" if fenced else re.sub(r"`[^`]*`", " ", line))
    return "\n".join(kept)


def prose_only(text: str) -> str:
    """Analytical prose: no headings, tables, code or reference entries.

    The reference list itself names methods on purpose and must not be read as
    an uncited mention, so the References block is dropped. Numbered lists in
    the prose are kept: they are analysis, not reference entries.
    """
    body, _ = split_references(text)
    kept = []
    for line in strip_code(body).splitlines():
        stripped = line.strip()
        if stripped.startswith(("#", "|")) or line.startswith("    "):
            continue
        kept.append(line)
    return "\n".join(kept)



def parse_markdown_table_header(path: Path) -> set[str]:
    """Return the first Markdown-table header as normalized column names."""
    if not path.exists():
        return set()
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.strip().startswith("|") and "---" not in line:
            return {c.strip() for c in line.strip().strip("|").split("|")}
    return set()

def model_token_re(token: str):
    return re.compile(rf"\b{re.escape(token)}\b")


def code_without_imports(source: str) -> str:
    return "\n".join(
        line for line in source.splitlines()
        if not re.match(r"^\s*(?:from\s+\S+\s+)?import\s", line)
    )


def models_in_code(source: str) -> list[str]:
    """Candidate models used in code beyond their import line.

    Word boundaries keep GradientBoostingRegressor from matching inside
    HistGradientBoostingRegressor, and import lines are ignored, so importing
    a class is not counted as using it.
    """
    code = code_without_imports(source)
    return [name for name, toks in cfg.CANDIDATE_MODELS.items()
            if any(model_token_re(t).search(code) for t in toks)]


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
    aliases = getattr(cfg, "METRIC_ALIASES", {})

    def named(metric, text):
        return any(a.lower() in text.lower() for a in aliases.get(metric, [metric]))

    used = [m for m in cfg.METRIC_TOKENS if named(m, nb_all)]
    missing = [m for m in used if not named(m, section)]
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
    code = "\n".join(cell_source(c) for c in code_cells(nb))
    found = models_in_code(code)
    if len(found) >= cfg.MIN_TUNED_MODELS:
        report.add("three_models_fitted", crit, PASS, ", ".join(found))
    else:
        report.add(
            "three_models_fitted", crit, FAIL,
            f"{len(found)} of the required {cfg.MIN_TUNED_MODELS} candidates used beyond an import",
            found,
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
        if not models_in_code(source):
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

    # in-text markers against the entries under the References heading only
    body, ref_block = split_references(doc_text)
    refs = reference_numbers(ref_block) if ref_block is not None else set()
    markers = citation_numbers(split_references(target)[0], refs)
    unresolved = sorted({n for n in markers if n not in refs})
    if not markers:
        report.add("citations_resolve", crit, SKIP, "no numeric citations in the graded text yet")
    elif ref_block is None:
        report.add("citations_resolve", crit, FAIL, "no References heading found")
    elif unresolved:
        report.add(
            "citations_resolve", crit, FAIL,
            "citation markers with no matching reference entry",
            [f"[{n}]" for n in unresolved],
        )
    else:
        report.add("citations_resolve", crit, PASS, f"{len(set(markers))} markers all resolve")

    # first-appearance order across the whole document body
    doc_markers = citation_numbers(body, refs)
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

    # reference entries that are never cited in the text
    if ref_block is not None and refs:
        cited = set(doc_markers)
        never = sorted(refs - cited)
        if never:
            report.add(
                "references_cited", crit, FAIL,
                "reference entries never cited in the text", [f"[{n}]" for n in never],
            )
        else:
            report.add("references_cited", crit, PASS, f"all {len(refs)} entries are cited")
    else:
        report.add("references_cited", crit, SKIP, "no reference list found")

    # GitLab issue numbers anywhere in the document body, bullets, bold
    # openers, tables and quotes included. Only code is skipped.
    issue_re = re.compile(
        r"\(#\d+\)|\bissue\s+#?\d+\b|(?<![\w&/#])#\d+(?![\w-])", flags=re.IGNORECASE
    )
    hits = []
    for i, line in enumerate(strip_code(body).splitlines(), start=1):
        for m in issue_re.finditer(line):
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
        if any(CITATION_RE.search(s) for s in mentions):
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

def check_execution(report, nb) -> None:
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
        never_run = [i for i, c in enumerate(counts) if c is None]
        if never_run:
            report.add(
                "execution_counts_sequential", crit, FAIL,
                f"{len(never_run)} code cells were never executed, so the notebook was not run top to bottom",
                [f"code cell {i}" for i in never_run],
            )
        elif executed == list(range(1, len(executed) + 1)):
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



def execute_notebook(nb_path: Path, repo: Path):
    """Re-run the notebook the way the instructor does and return the result.

    Returns (returncode, executed_notebook_or_None, message). The executed copy
    is written to EXECUTION_DIR and read back, so every later check inspects the
    fresh run, not the committed file.
    """
    out_dir = repo / cfg.EXECUTION_DIR
    try:
        out = subprocess.run(
            ["jupyter", "nbconvert", "--to", "notebook", "--execute",
             "--allow-errors", "--ExecutePreprocessor.timeout=7200",
             "--output-dir", str(out_dir), str(nb_path)],
            cwd=repo, capture_output=True, text=True,
        )
    except OSError as exc:
        return 1, None, f"could not start jupyter: {exc}"
    message = (out.stderr.strip().splitlines() or ["nbconvert failed"])[-1]
    executed = load_notebook(out_dir / nb_path.name)
    return out.returncode, executed, message


def evaluate_clean_run(returncode: int, executed, message: str):
    """A clean run means the process succeeded AND no cell raised.

    nbconvert runs with --allow-errors so the executed notebook is always
    written; the error cells are then read from that copy, which is what makes
    a crashing notebook fail this check.
    """
    if executed is None:
        return FAIL, f"no executed notebook produced: {message}", []
    errors = []
    for i, cell in enumerate(code_cells(executed)):
        for out in cell.get("outputs", []):
            if out.get("output_type") == "error":
                errors.append(f"cell {i}: {out.get('ename', 'error')}")
    if errors:
        return FAIL, "cells raised during the fresh run", errors
    if returncode != 0:
        return FAIL, message, []
    return PASS, "notebook re-executed top to bottom with no error cell", []


# A decimal number that is not part of a dotted section number like 4.4.1.
NUMBER_RE = re.compile(r"(?<![\w.\u00a7])-?\d+\.\d+(?!\d|\.\d)")


def section_numbers(section: str) -> set[str]:
    """Decimal values in the section's prose AND tables.

    Headings, code, citation markers, the reference list and section
    cross-references (Section 4.4, \u00a74.3) are removed first.
    """
    body, _ = split_references(section)
    kept = [line for line in strip_code(body).splitlines()
            if not line.strip().startswith("#")]
    text = "\n".join(kept).replace("\u2212", "-")
    text = CITATION_RE.sub(" ", text)
    text = re.sub(r"\b[Ss]ections?\s+\d+(?:\.\d+)+", " ", text)
    return set(NUMBER_RE.findall(text))


def is_traced(value: str, printed: list) -> bool:
    """True when some printed number rounds to the quoted value.

    0.85 is traced by a printed 0.8479; 0.8 is not traced by 0.8999; 0.1 is
    not traced by 10.12. Both half-up and half-even rounding are accepted.
    """
    quoted = Decimal(value)
    places = Decimal(1).scaleb(-max(0, -quoted.as_tuple().exponent))
    for p in printed:
        if p.quantize(places, rounding=ROUND_HALF_UP) == quoted:
            return True
        if p.quantize(places, rounding=ROUND_HALF_EVEN) == quoted:
            return True
    return False


def check_traceability(report, nb, section) -> None:
    crit = "Traceability (every number in the section comes from a printed output)"
    if nb is None or section is None:
        report.add("numbers_traced_to_outputs", crit, SKIP, "notebook or section 4.4 not available")
        return

    outputs = notebook_outputs_text(nb).replace("\u2212", "-")
    printed = []
    for token in NUMBER_RE.findall(outputs):
        try:
            printed.append(Decimal(token))
        except InvalidOperation:
            continue

    numbers = section_numbers(section)
    untraced = []
    for value in sorted(numbers):
        if not is_traced(value, printed):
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
    hits = [
        f"{where}: {label}"
        for where, text in targets
        for label, pattern in cfg.STALE_CLAIM_PATTERNS.items()
        if not (where == "notebook" and label in cfg.SECTION_ONLY_STALE_CLAIMS)
        and re.search(pattern, text, flags=re.IGNORECASE)
    ]
    if hits:
        report.add("no_stale_v1_claims", crit, FAIL, "V1 vocabulary still present", hits)
    else:
        report.add("no_stale_v1_claims", crit, PASS, "no stale claims")


def find_private_urls(text: str) -> list[str]:
    """'line N' for every Drive or Docs URL that carries a path."""
    hits = []
    for pattern in cfg.PRIVATE_URL_PATTERNS:
        for m in re.finditer(pattern, text):
            hits.append(f"{text[: m.start()].count(chr(10)) + 1}")
    return sorted(set(hits), key=int)


def is_forbidden_tracked(rel: str) -> bool:
    """Data or archive files under version control, outside the results folder."""
    if Path(rel).suffix.lower() not in cfg.FORBIDDEN_TRACKED_SUFFIXES:
        return False
    if Path(rel).name in cfg.TRACKED_SUFFIX_ALLOWLIST:
        return False
    return not any(rel.startswith(d) for d in cfg.TRACKED_DIR_ALLOWLIST)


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
        url_hits.extend(f"{rel}:{hit}" for hit in find_private_urls(text))
    if url_hits:
        report.add(
            "no_private_urls", crit, FAIL,
            "identifiers must live in a git-ignored .env, never in a tracked file", url_hits,
        )
    else:
        report.add("no_private_urls", crit, PASS, "no Drive or Docs identifiers tracked")

    archives = [f for f in tracked if is_forbidden_tracked(f)]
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

    editorial_hits = []
    first_person = re.compile(r"\b(?:we|We|our|Our)\b")
    issue_pattern = re.compile(
        r"(?:\(#\d+\)|(?<![A-Za-z0-9_])#\d{2,4}\b|\bissue\s+#?\d+\b)",
        re.IGNORECASE,
    )
    for rel in cfg.DELIVERABLE_TEXT_PATHS:
        path = repo / rel
        if not path.exists():
            editorial_hits.append(f"{rel}: missing deliverable")
            continue
        if path.suffix == ".ipynb":
            try:
                text = notebook_text(json.loads(path.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, OSError):
                text = path.read_text(encoding="utf-8", errors="ignore")
        else:
            text = path.read_text(encoding="utf-8", errors="ignore")
        for token in cfg.PLACEHOLDER_TOKENS:
            if token.lower() in text.lower():
                editorial_hits.append(f"{rel}: placeholder {token}")
        if "—" in text:
            editorial_hits.append(f"{rel}: em dash")
        if first_person.search(text):
            editorial_hits.append(f"{rel}: first-person prose")
        if issue_pattern.search(text):
            editorial_hits.append(f"{rel}: issue-tracking residue")
    if editorial_hits:
        report.add(
            "deliverable_editorial_hygiene", crit, FAIL,
            "submission-facing files still contain editorial residue", editorial_hits,
        )
    else:
        report.add(
            "deliverable_editorial_hygiene", crit, PASS,
            "submission-facing files are free of placeholders, first-person prose, issue markers and em dashes",
        )


def check_results_schema(report, results_dir) -> None:
    crit = "Result schema (canonical committed evidence contracts)"
    if not results_dir.exists():
        report.add("result_tables_schema", crit, FAIL, f"{results_dir} does not exist")
        return

    offenders = []
    checked = 0
    for filename, contract in cfg.RESULT_CONTRACTS.items():
        path = results_dir / filename
        if not path.exists():
            offenders.append(f"{filename}: missing")
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            offenders.append(f"{filename}: invalid JSON ({exc})")
            continue
        checked += 1
        missing_top = [k for k in contract["top_level"] if k not in payload]
        if missing_top:
            offenders.append(f"{filename}: missing top-level {', '.join(missing_top)}")
        record_keys = contract.get("record", [])
        if record_keys:
            records = payload.get("records")
            if not isinstance(records, list) or not records:
                offenders.append(f"{filename}: records is empty or not a list")
            else:
                for i, record in enumerate(records):
                    missing = [k for k in record_keys if k not in record]
                    if missing:
                        offenders.append(f"{filename}: record {i} missing {', '.join(missing)}")
                        break

    # Canonical tracked Markdown tables: parse the pipe header and check the columns.
    for name, expected_columns in cfg.CANONICAL_MARKDOWN.items():
        path = results_dir / name
        checked += 1
        if not path.exists():
            offenders.append(f"{name}: canonical table missing")
            continue
        header = next(
            (line for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip().startswith("|")), ""
        )
        columns = [c.strip() for c in header.strip().strip("|").split("|")]
        missing = [c for c in expected_columns if c not in columns]
        if missing:
            offenders.append(f"{name}: missing {', '.join(missing)}")

    if offenders:
        report.add("result_tables_schema", crit, FAIL, "canonical result contracts are incomplete", offenders)
    else:
        report.add("result_tables_schema", crit, PASS, f"{checked} canonical JSON contracts and Markdown tables validated")



def check_explainability_artifacts(report, results_dir) -> None:
    crit = "Explainability evidence consistency"
    missing = [name for name in cfg.EXPLAINABILITY_FILES if not (results_dir / name).exists()]
    if missing:
        report.add("explainability_artifacts", crit, FAIL, "required explainability artifacts missing", missing)
        return

    review = results_dir / "explainability_feature_review.md"
    header = parse_markdown_table_header(review)
    required = {"attribute", "impurity_rank", "permutation_rank", "ablation_rank_min", "ablation_rank_max"}
    if not required <= header:
        report.add("explainability_artifacts", crit, FAIL, "review table schema drifted", sorted(required - header))
        return

    text = review.read_text(encoding="utf-8")
    expected = ["category", "SEXO", "age_bucket", "SG_UF_BENEFICIARIO"]
    absent = [name for name in expected if name not in text]
    if absent:
        report.add("explainability_artifacts", crit, FAIL, "feature groups missing from review", absent)
    else:
        report.add("explainability_artifacts", crit, PASS, "impurity/permutation/ablation review is present for all four feature groups")


TEXT_HASH_SUFFIXES = {".md", ".json", ".csv", ".txt"}


def content_sha256(path: Path) -> str:
    """SHA-256 used by the visual lock: text files are hashed with line endings normalized to LF,
    the same contract as the dataset lock, so a Windows (CRLF) checkout and a Mac, Linux or Colab
    checkout agree; binary files (figures) are hashed as they are."""
    data = path.read_bytes()
    if path.suffix.lower() in TEXT_HASH_SUFFIXES:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(data).hexdigest()


def check_visual_package(report, repo, doc_text) -> None:
    crit = "Visual evidence package (frozen, cited, and source-traceable)"
    manifest_path = repo / "assets" / "model_comparison" / "visual_manifest_202507.json"
    if not manifest_path.exists():
        report.add("visual_package_frozen", crit, FAIL, "visual manifest is missing")
        return
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("visual_package_frozen", crit, FAIL, f"invalid visual manifest: {exc}")
        return

    failures = []
    records = payload.get("records", [])
    if not records:
        failures.append("manifest has no figure records")
    for record in records:
        figure = repo / record.get("figure", "")
        if not figure.exists():
            failures.append(f"missing figure: {record.get('figure')}")
            continue
        actual = content_sha256(figure)
        if actual != record.get("sha256"):
            failures.append(f"figure hash drift: {record.get('figure')}")
        if doc_text is not None and figure.name not in doc_text:
            failures.append(f"figure is not cited in documentation: {figure.name}")
        for source in record.get("sources", []):
            source_path = repo / source.get("path", "")
            if not source_path.exists():
                failures.append(f"missing source: {source.get('path')}")
                continue
            source_hash = content_sha256(source_path)
            if source_hash != source.get("sha256"):
                failures.append(f"source hash drift: {source.get('path')}")

    if failures:
        report.add("visual_package_frozen", crit, FAIL, "visual package drift detected", failures)
    else:
        report.add("visual_package_frozen", crit, PASS, f"{len(records)} figures are cited and hash-locked to their source evidence")


def check_holdout_freeze(report, results_dir) -> None:
    crit = "Sealed holdout protocol (one-shot, predeclared, no retuning)"
    names = {
        "rule": "decision_rule_preholdout_202507.json",
        "sealed": "sealed_holdout_comparison_202507.json",
        "lock": "sealed_holdout_lock_202507.json",
    }
    paths = {k: results_dir / v for k, v in names.items()}
    missing = [v.name for v in paths.values() if not v.exists()]
    if missing:
        report.add("sealed_holdout_frozen", crit, FAIL, "holdout evidence package incomplete", missing)
        return
    try:
        rule = json.loads(paths["rule"].read_text(encoding="utf-8"))
        sealed = json.loads(paths["sealed"].read_text(encoding="utf-8"))
        lock = json.loads(paths["lock"].read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report.add("sealed_holdout_frozen", crit, FAIL, f"invalid holdout JSON: {exc}")
        return

    failures = []
    if rule.get("declared_before_holdout") is not True or rule.get("sealed_holdout_used") is not False:
        failures.append("pre-holdout rule is not explicitly development-only and predeclared")
    if sealed.get("sealed_holdout_used") is not True or sealed.get("data_scope") != "sealed_holdout":
        failures.append("sealed comparison is not explicitly sealed-only")
    decision = sealed.get("holdout_decision", {})
    if decision.get("status") != "final" or decision.get("frozen") is not True:
        failures.append("sealed decision is not final/frozen")
    if decision.get("rule_predeclared") is not True:
        failures.append("sealed decision does not assert a predeclared rule")
    lock_decision = lock.get("holdout_decision", {})
    for key in ("selected_candidate", "recommended_estimator", "status"):
        if lock_decision.get(key) != decision.get(key):
            failures.append(f"sealed lock decision differs on {key}")
    if decision.get("recommended_estimator") != "stratified_rate_benchmark":
        failures.append("committed final recommendation drifted from the locked outcome")

    frozen = rule.get("frozen_configs", {})
    sealed_records = {r.get("model"): r for r in sealed.get("records", []) if r.get("role") == "candidate"}
    for model, params in frozen.items():
        record = sealed_records.get(model)
        if record is None:
            failures.append(f"{model}: missing from sealed candidate records")
        elif record.get("params") != params:
            failures.append(f"{model}: sealed params differ from pre-holdout frozen params")

    if failures:
        report.add("sealed_holdout_frozen", crit, FAIL, "holdout contract drift detected", failures)
    else:
        report.add("sealed_holdout_frozen", crit, PASS, "pre-holdout rule, frozen configs, final sealed decision and lock agree")

# --------------------------------------------------------------------------

def selftest() -> int:
    """Run the harness against a deliberately broken sample.

    Proves the checks fail when they should, and that correct content is not
    flagged, so a clean report means the artifact is clean rather than the
    harness being blind or noisy.
    """
    import tempfile

    broken_nb = {
        "cells": [
            {"cell_type": "code", "execution_count": 3,
             "source": ["from sklearn.tree import DecisionTreeRegressor\n",
                        "df = pd.read_csv('C:/Users/me/data.csv')  # TODO\n",
                        "m1 = PoissonRegressor(alpha=1.0).fit(X, y)\n",
                        "m2 = HistGradientBoostingRegressor().fit(X, y)\n"],
             "outputs": [{"output_type": "error", "ename": "ValueError"},
                         {"output_type": "stream", "name": "stdout",
                          "text": ["mae 0.8479\n", "gap 0.7999\n", "score 10.12\n"]}]},
        ],
        "metadata": {}, "nbformat": 4, "nbformat_minor": 5,
    }
    broken_doc = (
        "### 4.4. Model Comparison\n\n"
        "The comparison uses MAE (#114) and follows Cochran's rule of thumb.\n"
        "Results are reported in [99], and the split follows [1,7].\n\n"
        "- **Validation.** The folds come from #152, see issue 160.\n\n"
        "1. Load the data before fitting, as Section 4.3 explains.\n\n"
        "| model | MAE |\n| --- | --- |\n| Poisson | 0.85 |\n| HGB | 0.7 |\n"
        "| Tree | 0.1 |\n\n"
        "## References\n\n1. Some A. A real source. J Test. 2020;1(1):1-2.\n"
        "2. Other B. Never cited. J Test. 2021;2(1):3-4.\n"
    )
    expected = {
        "no_error_outputs", "no_absolute_paths", "no_placeholders",
        "no_issue_numbers", "named_methods_cited", "citations_resolve",
        "search_method_named", "three_models_fitted", "numbers_traced_to_outputs",
        "references_cited",
    }
    # evidence each check must list, proving the specific review points
    must_list = {
        "three_models_fitted": ([], ["Gradient Boosting", "Decision Tree"]),
        "no_issue_numbers": (["(#114)", "#152", "issue 160"], []),
        "citations_resolve": (["[7]", "[99]"], []),
        "numbers_traced_to_outputs": (["0.7", "0.1"], ["0.85", "4.3"]),
        "references_cited": (["[2]"], []),
    }
    failures = []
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
        check_execution(report, nb)
        check_traceability(report, nb, section)
        check_stale_claims(report, nb, section)

    by_name = {r.name: r for r in report.results}
    failed = {r.name for r in report.failed}
    print("selftest on a deliberately broken sample")
    for name in sorted(expected):
        ok = name in failed
        print(f"  {'OK  ' if ok else 'MISS'} {name}")
        if not ok:
            failures.append(name)
    for name, (present, absent) in must_list.items():
        shown = " ".join(str(e) for e in by_name[name].evidence) if name in by_name else ""
        tokens = shown.replace(",", " ").split()
        for item in present:
            ok = item in shown
            print(f"  {'OK  ' if ok else 'MISS'} {name} lists {item}")
            if not ok:
                failures.append(f"{name} lists {item}")
        for item in absent:
            ok = item not in tokens and item not in shown.split(", ")
            print(f"  {'OK  ' if ok else 'MISS'} {name} does not list {item}")
            if not ok:
                failures.append(f"{name} does not list {item}")

    # a notebook with a never-run code cell must not pass as run top to bottom
    partial = {"cells": [
        {"cell_type": "code", "execution_count": 1, "source": ["a = 1"], "outputs": []},
        {"cell_type": "code", "execution_count": None, "source": ["b = 2"], "outputs": []},
        {"cell_type": "code", "execution_count": 2, "source": ["c = 3"], "outputs": []},
    ]}
    partial_report = Report()
    check_execution(partial_report, partial)
    seq = {r.name: r.status for r in partial_report.results}.get("execution_counts_sequential")
    print(f"  {'OK  ' if seq == FAIL else 'MISS'} a never-run code cell fails execution_counts_sequential")
    if seq != FAIL:
        failures.append("never-run cell passes execution_counts_sequential")

    # a crashing notebook must not pass the clean run
    crashed = {"cells": [{"cell_type": "code", "execution_count": 1, "source": ["1/0"],
                          "outputs": [{"output_type": "error", "ename": "ZeroDivisionError"}]}]}
    status = evaluate_clean_run(0, crashed, "")[0]
    print(f"  {'OK  ' if status == FAIL else 'MISS'} clean_run fails on a notebook that raised")
    if status != FAIL:
        failures.append("clean_run on a crashing notebook")

    # private identifiers: a real URL is caught, a mention of the domain is not
    url = "https://docs." + "google.com/document/d/abc123/edit"
    mention = "the `docs." + "google.com` link at line 318"
    checks = [
        ("a Docs URL is flagged", bool(find_private_urls(f"notes: {url}"))),
        ("a bare domain mention is not flagged", not find_private_urls(mention)),
        ("the harness config does not flag itself",
         not find_private_urls((Path(__file__).parent / "qa_config.py").read_text(encoding="utf-8"))),
        ("result tables in the results folder are allowed",
         not is_forbidden_tracked(cfg.RESULTS_DIR + "/comparison.csv")),
        ("a CSV elsewhere is still flagged", is_forbidden_tracked("data/raw/claims.csv")),
    ]
    for label, ok in checks:
        print(f"  {'OK  ' if ok else 'MISS'} {label}")
        if not ok:
            failures.append(label)

    stale_samples = {
        "demand_rate": "legacy demand_rate target",
        "70/15/15": "legacy 70/15/15 split",
        "LinearRegression": "legacy LinearRegression model",
        "SG_UF": "legacy SG_UF feature",
    }
    for label, sample in stale_samples.items():
        matched = bool(re.search(cfg.STALE_CLAIM_PATTERNS[label], sample, flags=re.IGNORECASE))
        print(f"  {'OK  ' if matched else 'MISS'} stale regex catches {label}")
        if not matched:
            failures.append(f"stale regex {label}")
    beneficiary_ok = not re.search(
        cfg.STALE_CLAIM_PATTERNS["SG_UF"], "SG_UF_BENEFICIARIO", flags=re.IGNORECASE
    )
    print(f"  {'OK  ' if beneficiary_ok else 'MISS'} SG_UF regex does not flag SG_UF_BENEFICIARIO")
    if not beneficiary_ok:
        failures.append("SG_UF regex false-positive")

    for label in provenance_checks.selftest():
        print(f"  MISS {label}")
        failures.append(label)
    if not provenance_checks.selftest():
        print("  OK   seed check catches unseeded estimators and RNGs, and passes seeded ones")

    if failures:
        print(f"\nthe harness did not behave as expected: {', '.join(failures)}")
        return 1
    print("\nevery seeded defect was caught and no correct value was flagged")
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
    run_note = ""
    clean_run = (SKIP, "pass --execute to re-run the notebook", [])
    if args.execute and nb is not None:
        returncode, executed, message = execute_notebook(nb_path, repo)
        clean_run = evaluate_clean_run(returncode, executed, message)
        if executed is not None:
            nb = executed  # every later check reads the fresh run
            run_note = f", re-executed into {cfg.EXECUTION_DIR}/"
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
    check_execution(report, nb)
    report.add("clean_run", "Execution and portability (the instructor re-runs the notebooks)",
               clean_run[0], clean_run[1], clean_run[2])
    check_traceability(report, nb, section)
    check_stale_claims(report, nb, section)
    check_repository(report, repo)
    check_results_schema(report, results_dir)
    check_explainability_artifacts(report, results_dir)
    check_visual_package(report, repo, doc_text)
    check_holdout_freeze(report, results_dir)
    provenance_checks.check_provenance(report, repo, nb, git(repo, "ls-files"), PASS, FAIL, SKIP)

    print("Artifact 7 QA harness")
    print(f"repository: {repo}")
    print(f"notebook:   {args.notebook} ({'found' if nb else 'not found'}{run_note})")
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
