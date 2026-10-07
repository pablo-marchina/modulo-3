"""Checks on `notebooks/8_final_model.ipynb`, shared by the QA harness and the release freeze.

Standard library only, so the harness self-test and the freeze script's self-test run on a bare
Python image with no project data. Every function takes the notebook as the parsed JSON dict and
returns plain findings; the callers decide how to report them.

A finding is `(name, status, detail, items)` with `status` one of PASS, FAIL or SKIP.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"

NOTEBOOK = Path("notebooks/8_final_model.ipynb")

# Columns that mark a row of the partner's market-share export. They must never appear in anything the
# notebook prints. The names are the ones `dashboard/backend/app/confidentiality.py` refuses.
FORBIDDEN_OUTPUT_TOKENS = ("MARKET_SHARE_PCT", "CD_CNES", "NM_ESTABELECIMENTO_SAUDE")

# `DataFrame.style` has no text/plain table: it prints `<pandas.io.formats.style.Styler at 0x...>`,
# which carries no numbers and a different address on every run.
STYLER_MARK = "pandas.io.formats.style.Styler"

ABSOLUTE_PATH_PATTERNS = (
    r"/Users/[^\s\"'<>]+",
    r"/home/[^\s\"'<>]+",
    r"[A-Za-z]:\\\\?Users\\\\?[^\s\"'<>]+",
)

# What the integrity cell of section 3 prints. Every `matches the lock` line must end in True, and
# the decision record must name the lock.
LOCK_MATCH_RE = re.compile(r"matches the lock:\s*(\w+)")
RECORD_NAMES_LOCK_RE = re.compile(r"names this lock:\s*(\w+)")
EXPECTED_LOCK_MATCHES = 3


def load_notebook(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def code_cells(nb: dict) -> list[dict]:
    return [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]


def join(value) -> str:
    return "".join(value) if isinstance(value, list) else str(value or "")


def source_text(nb: dict) -> str:
    return "\n".join(join(c.get("source")) for c in nb.get("cells", []))


def output_text(cell: dict) -> str:
    """Everything a code cell printed or displayed, as text. Images are left out."""
    parts = []
    for out in cell.get("outputs", []):
        parts.append(join(out.get("text")))
        for mime, value in (out.get("data") or {}).items():
            if not mime.startswith("image/"):
                parts.append(join(value))
        parts.append(join(out.get("traceback")))
    return "\n".join(parts)


def all_output_text(nb: dict) -> str:
    return "\n".join(output_text(c) for c in code_cells(nb))


def is_executed(nb: dict) -> bool:
    return any(c.get("execution_count") is not None or c.get("outputs") for c in code_cells(nb))


def execution_counts(nb: dict) -> list:
    return [c.get("execution_count") for c in code_cells(nb)]


def check_notebook(nb: dict, require_executed: bool) -> list[tuple]:
    """Run every notebook 8 check. Without outputs the output checks are skipped, or failed when
    `require_executed` says the notebook is supposed to carry a full run."""
    findings: list[tuple] = []
    cells = code_cells(nb)
    counts = execution_counts(nb)
    executed = is_executed(nb)

    if not executed:
        status = FAIL if require_executed else SKIP
        detail = ("the notebook has no outputs, but a full run is required here" if require_executed
                  else "committed without outputs (re-run with --execute, or freeze from the evidence tag)")
        for name in ("notebook_executed", "no_error_outputs", "no_stderr_outputs",
                     "no_partner_fields_in_outputs", "no_styler_reprs", "integrity_cell_all_true"):
            findings.append((name, status, detail, []))
    else:
        never_run = [i for i, c in enumerate(counts) if c is None]
        if never_run:
            findings.append(("notebook_executed", FAIL,
                             f"{len(never_run)} code cells were never executed, so it was not run top to bottom",
                             [f"code cell {i}" for i in never_run]))
        elif counts == list(range(1, len(counts) + 1)):
            findings.append(("notebook_executed", PASS, f"counts run 1..{len(counts)} in order", []))
        else:
            findings.append(("notebook_executed", FAIL,
                             f"execution counts are {counts}, not one clean run 1..{len(counts)}", []))

        errors = [f"code cell {i}: {o.get('ename', 'error')}"
                  for i, c in enumerate(cells) for o in c.get("outputs", []) if o.get("output_type") == "error"]
        findings.append(("no_error_outputs", FAIL if errors else PASS,
                         "stored error outputs" if errors else "no error cells", errors))

        stderr = [f"code cell {i}" for i, c in enumerate(cells)
                  for o in c.get("outputs", []) if o.get("output_type") == "stream" and o.get("name") == "stderr"]
        findings.append(("no_stderr_outputs", FAIL if stderr else PASS,
                         "stderr in the saved run" if stderr else "no stderr", stderr))

        text = all_output_text(nb)
        leaked = [t for t in FORBIDDEN_OUTPUT_TOKENS if t in text]
        findings.append(("no_partner_fields_in_outputs", FAIL if leaked else PASS,
                         "a PARTNER_CONFIDENTIAL column name is printed" if leaked
                         else "no partner market-share column in any output", leaked))

        findings.append(("no_styler_reprs", FAIL if STYLER_MARK in text else PASS,
                         "a Styler repr is saved instead of a table" if STYLER_MARK in text
                         else "every table has a plain-text form", []))

        matches = LOCK_MATCH_RE.findall(text)
        named = RECORD_NAMES_LOCK_RE.findall(text)
        problems = []
        if len(matches) != EXPECTED_LOCK_MATCHES or any(m != "True" for m in matches):
            problems.append(f"lock matches printed: {matches} (expected {EXPECTED_LOCK_MATCHES} True)")
        if named != ["True"]:
            problems.append(f"decision record names the lock: {named} (expected ['True'])")
        findings.append(("integrity_cell_all_true", FAIL if problems else PASS,
                         "the integrity cell does not confirm the lock chain" if problems
                         else "all three input files and the decision record match the lock", problems))

    # Portability applies to the source whether or not the notebook was run.
    text = source_text(nb) + "\n" + all_output_text(nb)
    paths = sorted({m.group(0) for p in ABSOLUTE_PATH_PATTERNS for m in re.finditer(p, text)})
    findings.append(("no_absolute_paths", FAIL if paths else PASS,
                     "machine-specific paths break the clean run" if paths else "paths are portable", paths[:8]))
    return findings


def execute_notebook(nb_path: Path, repo: Path, timeout: int = 7200):
    """Re-run the notebook in a temporary folder and read the fresh copy back.

    Returns (returncode, executed_notebook_or_None, message). Nothing is written to the repository.
    `--allow-errors` makes jupyter write the executed copy even when a cell raises, so the error
    cells are read from it instead of being lost.
    """
    out_dir = Path(tempfile.mkdtemp(prefix="art8_qa_"))
    try:
        run = subprocess.run(
            ["jupyter", "nbconvert", "--to", "notebook", "--execute", "--allow-errors",
             f"--ExecutePreprocessor.timeout={timeout}", "--output-dir", str(out_dir), str(nb_path)],
            cwd=repo, capture_output=True, text=True,
        )
    except OSError as exc:
        return 1, None, f"could not start jupyter: {exc}"
    message = (run.stderr.strip().splitlines() or ["nbconvert failed"])[-1]
    produced = out_dir / Path(nb_path).name
    return run.returncode, (load_notebook(produced) if produced.exists() else None), message
